#!/usr/bin/env python3
"""Build index.html (Turkish, /insights/) and en/index.html (English, /insights/en/) from src/template.html and the Turkish + English data files:
data/ozet.json, data/ozet.en.json, data/risk.json, data/risk.en.json and data/tahmin2027.json (bilingual, frozen
end-2027 forecasts plus the latest values).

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
OUT_EN = ROOT / "en" / "index.html"
BASE_URL = "https://aydogmus.org/insights/"

# Per-language page settings. Each language has its own URL, so search engines index both.
PAGES = {
    "tr": {"out": OUT, "url": BASE_URL, "locale": "tr_TR", "title": "Piyasa Notları · aydogmus.org",
           "desc": "ABD piyasaları için günlük araştırma özeti ve piyasa riski ölçümü. Yatırım tavsiyesi değildir.",
           "ogdesc": "ABD piyasaları için günlük araştırma özeti ve piyasa riski ölçümü."},
    "en": {"out": OUT_EN, "url": BASE_URL + "en/", "locale": "en_US", "title": "Market Notes · aydogmus.org",
           "desc": "A daily research summary and market risk gauge for US markets. Not investment advice.",
           "ogdesc": "A daily research summary and market risk gauge for US markets."},
}
STATIC_LABELS = {
    "tr": {"sum": "Kısa özet", "cands": "Araştırma adayları", "head": ["Sembol", "Ad", "Tür", "Öne çıkan"],
           "macro": "Makro görünüm", "sectors": "Sektörler", "bull": "Olumlu görüş", "bear": "Olumsuz görüş", "risk": "Piyasa riski"},
    "en": {"sum": "Short summary", "cands": "Research candidates", "head": ["Symbol", "Name", "Type", "Highlights"],
           "macro": "Macro view", "sectors": "Sectors", "bull": "Bull case", "bear": "Bear case", "risk": "Market risk"},
}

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
FC_DOC_KEYS = {"id", "title", "frozenAt", "frozenLabel", "intro", "method", "assets"}
FC_ASSET_KEYS = {"key", "name", "unit", "dec", "kind", "base", "note", "forecasts"}
FC_ROW_KEYS = {"inst", "region", "value", "h", "date", "source", "note", "ref", "excl"}


def clean_tahmin(t):
    """Frozen forecasts: only allow-listed fields; numbers must be numbers."""
    t = t or {}
    doc = pick(t.get("doc") or {}, FC_DOC_KEYS)
    assets = []
    for a in doc.get("assets") or []:
        a = pick(a, FC_ASSET_KEYS)
        b = a.get("base") or {}
        a["base"] = {"value": b.get("value"), "date": b.get("date"), "source": src(b.get("source"))}
        a["forecasts"] = [{**pick(f, FC_ROW_KEYS), "source": src(f.get("source"))} for f in a.get("forecasts") or [] if isinstance(f, dict)]
        assets.append(a)
    doc["assets"] = assets
    def vals(x):
        x = x or {}
        return {"asOf": x.get("asOf"), "values": {k: {"value": v.get("value"), "date": v.get("date"), "source": src(v.get("source"))}
                                                   for k, v in (x.get("values") or {}).items() if isinstance(v, dict)}} if x else None
    return {"doc": doc, "current": vals(t.get("current")), "final": vals(t.get("final"))}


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


def static_html(o, r, lg="tr"):
    """Plain-HTML copy of the content in the page's language, so search engines that do not run
    JavaScript can read it. The page script replaces it as soon as it runs."""
    from html import escape as e
    lb = STATIC_LABELS[lg]
    out = [f'<div class="card"><h2>{lb["sum"]}</h2>', f'<p class="summary">{e(o.get("summary", ""))}</p></div>']
    rows = "".join(f'<tr><td class="sym">{e(c.get("symbol", ""))}</td><td>{e(c.get("name") or "")}</td>'
                   f'<td>{e(c.get("kind") or "")}</td><td>{e(c.get("why") or "")}</td></tr>' for c in o.get("candidates", []))
    heads = "".join(f"<th>{h}</th>" for h in lb["head"])
    out.append(f'<h2>{lb["cands"]}</h2><div class="tablewrap"><table><thead><tr>{heads}'
               f'</tr></thead><tbody>{rows}</tbody></table></div>')
    if o.get("macro"):
        out.append(f'<h2>{lb["macro"]}</h2>')
        out += [f'<div class="card"><h3>{e(m.get("topic", ""))}</h3><p>{e(m.get("reading", ""))}</p>'
                f'<p>{e(m.get("impact", ""))}</p></div>' for m in o["macro"]]
    if o.get("sectors"):
        out.append(f'<h2>{lb["sectors"]}</h2>')
        out += [f'<div class="card"><h3>{e(x.get("sector", ""))}</h3><p>{lb["bull"]}: {e(x.get("bull", ""))}</p>'
                f'<p>{lb["bear"]}: {e(x.get("bear", ""))}</p></div>' for x in o["sectors"]]
    if r and r[0].get("summary"):
        out.append(f'<div class="card"><h2>{lb["risk"]} · {e(str(r[0].get("asOf", "")))}</h2><p>{e(r[0]["summary"])}</p></div>')
    if o.get("disclaimer"):
        out.append(f'<p class="foot">{e(o["disclaimer"])}</p>')
    return "".join(out)


def localize_static(html, lg):
    """Put the template's fixed texts (marked data-i18n) into the page's language, using the
    label table T in the template's script, so the raw HTML already matches the page language."""
    if lg == "tr":
        return html
    m = re.search(r"\n " + lg + r": \{(.*?)\n \}", html, re.S)
    if not m:
        raise SystemExit(f"Şablonda '{lg}' etiket tablosu bulunamadı")
    labels = dict(re.findall(r'(\w+):"((?:[^"\\]|\\.)*)"', m.group(1)))
    head, sep, rest = html.partition("<script")
    head = re.sub(r'(<[^>]*data-i18n(?:-html)?="(\w+)"[^>]*>)(.*?)(?=</)', lambda mt: mt.group(1) + labels.get(mt.group(2), mt.group(3)), head, flags=re.S)
    return head + sep + rest


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def load_opt(name):
    f = ROOT / "data" / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def risk_list(x):
    x = x if isinstance(x, list) else [x]
    x.sort(key=lambda r: str(r.get("createdAt", "")), reverse=True)
    return clean_risk(x)


def main():
    errors = []
    oz = {"tr": clean_ozet(load("ozet.json")), "en": clean_ozet(load("ozet.en.json"))}
    rk = {"tr": risk_list(load("risk.json")), "en": risk_list(load("risk.en.json"))}
    th = clean_tahmin(load_opt("tahmin2027.json"))
    num_ok = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    for a in th["doc"].get("assets", []):
        if not num_ok((a.get("base") or {}).get("value")):
            errors.append(f"tahmin: {a.get('key')} başlangıç değeri sayı değil")
        for f in a.get("forecasts", []):
            if not num_ok(f.get("value")):
                errors.append(f"tahmin: {a.get('key')} / {f.get('inst')} tahmini sayı değil")
    for blk in ("current", "final"):
        for k, v in ((th.get(blk) or {}).get("values") or {}).items():
            if v.get("value") is not None and not num_ok(v.get("value")):
                errors.append(f"tahmin {blk}: {k} değeri sayı değil")
    for path, s in strings(th, "tahmin"):
        m = PRIVATE_RE.search(s)
        if m:
            errors.append(f"Gizli içerik şüphesi ({m.group(0)!r}) → {path}: {s[:120]}")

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
    template = TEMPLATE.read_text(encoding="utf-8")
    pages = {}
    for lg, pg in PAGES.items():
        tokens = {"__OZET_JSON__": embed(oz["tr"]), "__OZET_EN_JSON__": embed(oz["en"]),
                  "__RISK_JSON__": embed(rk["tr"]), "__RISK_EN_JSON__": embed(rk["en"]), "__TAHMIN_JSON__": embed(th), "__BUILT_AT__": built,
                  "__STATIC_HTML__": static_html(oz[lg], rk[lg], lg)}
        page_tokens = {"__PAGE_LANG__": lg, "__PAGE_TITLE__": pg["title"], "__PAGE_DESC__": pg["desc"],
                       "__PAGE_OGDESC__": pg["ogdesc"], "__PAGE_URL__": pg["url"], "__PAGE_LOCALE__": pg["locale"],
                       "__TR_CURRENT__": "page" if lg == "tr" else "false", "__EN_CURRENT__": "page" if lg == "en" else "false"}
        html = template
        for token in tokens:
            if html.count(token) != 1:
                print(f"Şablonda {token} tam bir kez bulunmalı", file=sys.stderr)
                sys.exit(1)
        for token in page_tokens:
            if token not in html:
                print(f"Şablonda {token} bulunmalı", file=sys.stderr)
                sys.exit(1)
        for token, val in page_tokens.items():
            html = html.replace(token, val)
        html = localize_static(html, lg)
        for token, val in tokens.items():
            html = html.replace(token, val)
        pages[lg] = html
    for lg, html in pages.items():
        PAGES[lg]["out"].parent.mkdir(parents=True, exist_ok=True)
        PAGES[lg]["out"].write_text(html, encoding="utf-8")
    html = pages["tr"]
    print(f"index.html ve en/index.html yazıldı ({len(html):,} bayt): özet {oz['tr'].get('researchDate')}, risk {rk['tr'][0].get('asOf')}, {len(oz['tr']['candidates'])} aday, {len(oz['tr']['macro'])} makro, {len(oz['tr']['sectors'])} sektör, {len(th['doc'].get('assets', []))} tahmin varlığı (güncel: {(th.get('current') or {}).get('asOf')}), TR+EN")


if __name__ == "__main__":
    main()
