#!/usr/bin/env python3
"""Build index.html from src/template.html and the Turkish + English data files:
data/ozet.json, data/ozet.en.json, data/risk.json, data/risk.en.json.

Checks the data before publishing:
  * both files parse and have the fields the page needs;
  * no private portfolio content slipped into public text (see PRIVATE_PATTERNS);
  * only the allow-listed fields are embedded (anything else is dropped).
Exit code is non-zero if a check fails; index.html is then left untouched.
"""
import json, re, sys, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
TEMPLATE = ROOT / "src" / "template.html"
OUT = ROOT / "index.html"

# Words that only appear when personal holdings leak into public text.
PRIVATE_PATTERNS = [
    r"portf[oö]y", r"stop seviye", r"\bstop\b", r"alış(ın|ı|lar)", r"ortalama maliyet(iniz)?\b(?!i)",
    r"pozisyon(unuz|larınız|lar)", r"holdings", r"kullanıcının",
    # English
    r"portfolio", r"stop[- ]loss", r"your (position|holding|cost)", r"purchase price", r"average cost", r"the user",
]
PRIVATE_RE = re.compile("|".join(PRIVATE_PATTERNS), re.IGNORECASE)

OZET_KEYS = {"id", "createdAt", "researchDate", "dataCutoff", "summary", "disclaimer", "candidates", "agenda", "macro", "sectors"}
MACRO_KEYS = {"topic", "dataDate", "direction", "reading", "impact", "uncertainty"}
SECTOR_KEYS = {"sector", "confidence", "bull", "bear", "indicators"}
CAND_KEYS = {"kind", "symbol", "name", "scores", "why"}
SCORE_KEYS = {"temel", "buyume", "kalite", "degerleme", "analist", "risk", "veri"}
AGENDA_KEYS = {"asOf", "todayISO", "tzNote", "expectations", "today", "week", "horizon", "notes", "sources"}
ITEM_KEYS = {"time", "event", "short", "detail", "why", "imp"}
RISK_KEYS = {"id", "createdAt", "asOf", "summary", "context", "indicators"}
IND_KEYS = {"value", "date", "prev", "prevDate", "note", "calc", "source"}
SRC_KEYS = {"title", "url", "date"}


def pick(d, keys):
    return {k: d[k] for k in keys if isinstance(d, dict) and k in d}


def src(s):
    return pick(s, SRC_KEYS) if isinstance(s, dict) else None


def items(lst):
    return [pick(i, ITEM_KEYS) for i in (lst or []) if isinstance(i, dict)]


def clean_ozet(o):
    o = pick(o, OZET_KEYS)
    o["candidates"] = [
        {**pick(c, CAND_KEYS), "scores": pick(c.get("scores") or {}, SCORE_KEYS)}
        for c in o.get("candidates") or []
    ]
    ag = pick(o.get("agenda") or {}, AGENDA_KEYS)
    if ag:
        ag["expectations"] = [pick(e, {"title", "text"}) for e in ag.get("expectations") or []]
        if "today" in ag:
            ag["today"] = {"label": (ag["today"] or {}).get("label", ""), "items": items((ag["today"] or {}).get("items"))}
        if "week" in ag:
            w = ag["week"] or {}
            ag["week"] = {"label": w.get("label", ""), "days": [
                {"iso": d.get("iso"), "label": d.get("label"), "items": items(d.get("items"))} for d in w.get("days") or []]}
        ag["horizon"] = items(ag.get("horizon"))
        ag["sources"] = [src(s) for s in ag.get("sources") or [] if src(s)]
        o["agenda"] = ag
    o["macro"] = [{**pick(m, MACRO_KEYS), "source": src(m.get("source"))} for m in o.get("macro") or [] if isinstance(m, dict)]
    o["sectors"] = [pick(x, SECTOR_KEYS) for x in o.get("sectors") or [] if isinstance(x, dict)]
    return o


def clean_risk(docs):
    out = []
    for r in docs[:12]:
        r = pick(r, RISK_KEYS)
        r["indicators"] = {k: {**pick(v, IND_KEYS), "source": src(v.get("source"))}
                           for k, v in (r.get("indicators") or {}).items() if isinstance(v, dict)}
        r["context"] = [{"text": c.get("text", ""), "source": src(c.get("source"))} if isinstance(c, dict) else {"text": str(c)}
                        for c in r.get("context") or []]
        out.append(r)
    return out


def strings(x, path=""):
    if isinstance(x, str):
        yield path, x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k in ("url", "source", "sources"):
                continue  # titles/urls of sources are not our prose
            yield from strings(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from strings(v, f"{path}[{i}]")


def static_html(o, r):
    """Plain-HTML copy of the Turkish content, so search engines that do not run
    JavaScript can read it. The page script replaces it as soon as it runs."""
    from html import escape as e
    out = ['<div class="card"><h2>Kısa özet</h2>', f'<p class="summary">{e(o.get("summary", ""))}</p></div>']
    rows = "".join(f'<tr><td class="sym">{e(c.get("symbol", ""))}</td><td>{e(c.get("name") or "")}</td>'
                   f'<td>{e(c.get("kind") or "")}</td><td>{e(c.get("why") or "")}</td></tr>' for c in o.get("candidates", []))
    out.append(f'<h2>Araştırma adayları</h2><div class="tablewrap"><table><thead><tr><th>Sembol</th><th>Ad</th>'
               f'<th>Tür</th><th>Öne çıkan</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if o.get("macro"):
        out.append('<h2>Makro görünüm</h2>')
        out += [f'<div class="card"><h3>{e(m.get("topic", ""))}</h3><p>{e(m.get("reading", ""))}</p>'
                f'<p>{e(m.get("impact", ""))}</p></div>' for m in o["macro"]]
    if o.get("sectors"):
        out.append('<h2>Sektörler</h2>')
        out += [f'<div class="card"><h3>{e(x.get("sector", ""))}</h3><p>Olumlu görüş: {e(x.get("bull", ""))}</p>'
                f'<p>Olumsuz görüş: {e(x.get("bear", ""))}</p></div>' for x in o["sectors"]]
    if r and r[0].get("summary"):
        out.append(f'<div class="card"><h2>Piyasa riski · {e(str(r[0].get("asOf", "")))}</h2><p>{e(r[0]["summary"])}</p></div>')
    if o.get("disclaimer"):
        out.append(f'<p class="foot">{e(o["disclaimer"])}</p>')
    return "".join(out)


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def risk_list(x):
    x = x if isinstance(x, list) else [x]
    x.sort(key=lambda r: str(r.get("createdAt", "")), reverse=True)
    return clean_risk(x)


def main():
    errors = []
    oz = {"tr": clean_ozet(load("ozet.json")), "en": clean_ozet(load("ozet.en.json"))}
    rk = {"tr": risk_list(load("risk.json")), "en": risk_list(load("risk.en.json"))}

    for lg in ("tr", "en"):
        o, r = oz[lg], rk[lg]
        for k in ("summary", "candidates", "researchDate"):
            if not o.get(k):
                errors.append(f"ozet ({lg}): '{k}' eksik")
        if not r or not r[0].get("indicators"):
            errors.append(f"risk ({lg}): en az bir ölçüm ve 'indicators' gerekli")
        for c in o.get("candidates", []):
            if not c.get("symbol") or not isinstance(c.get("scores"), dict):
                errors.append(f"aday eksik ({lg}): {c}")
        for path, s in list(strings(o, f"ozet.{lg}")) + list(strings(r, f"risk.{lg}")):
            m = PRIVATE_RE.search(s)
            if m:
                errors.append(f"Gizli içerik şüphesi ({m.group(0)!r}) → {path}: {s[:120]}")

    # The two languages must describe the same data.
    if oz["tr"].get("id") != oz["en"].get("id"):
        errors.append(f"ozet id farklı: tr {oz['tr'].get('id')} / en {oz['en'].get('id')}")
    sc = lambda o: [(c.get("symbol"), json.dumps(c.get("scores"), sort_keys=True)) for c in o.get("candidates", [])]
    if sc(oz["tr"]) != sc(oz["en"]):
        errors.append("TR ve EN aday listeleri veya puanları farklı")
    for key, fld in (("macro", "direction"), ("sectors", "confidence")):
        if [x.get(fld) for x in oz["tr"].get(key, [])] != [x.get(fld) for x in oz["en"].get(key, [])]:
            errors.append(f"TR ve EN '{key}' listeleri farklı (sayı veya '{fld}' değerleri)")
    if [r.get("id") for r in rk["tr"]] != [r.get("id") for r in rk["en"]]:
        errors.append("TR ve EN risk ölçüm listeleri farklı")
    else:
        for a, b in zip(rk["tr"], rk["en"]):
            va = {k: (v.get("value"), v.get("prev")) for k, v in a["indicators"].items()}
            vb = {k: (v.get("value"), v.get("prev")) for k, v in b["indicators"].items()}
            if va != vb:
                errors.append(f"Risk {a.get('id')}: TR ve EN gösterge değerleri farklı")

    if errors:
        print("YAYIN DURDURULDU:\n - " + "\n - ".join(errors), file=sys.stderr)
        sys.exit(1)

    def embed(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    built = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    html = TEMPLATE.read_text(encoding="utf-8")
    tokens = {"__OZET_JSON__": embed(oz["tr"]), "__OZET_EN_JSON__": embed(oz["en"]),
              "__RISK_JSON__": embed(rk["tr"]), "__RISK_EN_JSON__": embed(rk["en"]), "__BUILT_AT__": built,
              "__STATIC_HTML__": static_html(oz["tr"], rk["tr"])}
    for token in tokens:
        if html.count(token) != 1:
            print(f"Şablonda {token} tam bir kez bulunmalı", file=sys.stderr)
            sys.exit(1)
    for token, val in tokens.items():
        html = html.replace(token, val)
    OUT.write_text(html, encoding="utf-8")
    print(f"index.html yazıldı ({len(html):,} bayt): özet {oz['tr'].get('researchDate')}, risk {rk['tr'][0].get('asOf')}, {len(oz['tr']['candidates'])} aday, {len(oz['tr']['macro'])} makro, {len(oz['tr']['sectors'])} sektör, TR+EN")


if __name__ == "__main__":
    main()
