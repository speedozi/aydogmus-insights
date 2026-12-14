#!/usr/bin/env python3
"""Build index.html from src/template.html + data/ozet.json + data/risk.json.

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
]
PRIVATE_RE = re.compile("|".join(PRIVATE_PATTERNS), re.IGNORECASE)

OZET_KEYS = {"id", "createdAt", "researchDate", "dataCutoff", "summary", "disclaimer", "candidates", "agenda"}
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


def main():
    errors = []
    ozet = json.loads((ROOT / "data" / "ozet.json").read_text(encoding="utf-8"))
    risk = json.loads((ROOT / "data" / "risk.json").read_text(encoding="utf-8"))
    if not isinstance(risk, list):
        risk = [risk]
    risk.sort(key=lambda r: str(r.get("createdAt", "")), reverse=True)

    ozet, risk = clean_ozet(ozet), clean_risk(risk)

    for k in ("summary", "candidates", "researchDate"):
        if not ozet.get(k):
            errors.append(f"ozet.json: '{k}' eksik")
    if not risk or not risk[0].get("indicators"):
        errors.append("risk.json: en az bir ölçüm ve 'indicators' gerekli")
    for c in ozet.get("candidates", []):
        if not c.get("symbol") or not isinstance(c.get("scores"), dict):
            errors.append(f"aday eksik: {c}")

    for path, s in list(strings(ozet, "ozet")) + list(strings(risk, "risk")):
        m = PRIVATE_RE.search(s)
        if m:
            errors.append(f"Gizli içerik şüphesi ({m.group(0)!r}) → {path}: {s[:120]}")

    if errors:
        print("YAYIN DURDURULDU:\n - " + "\n - ".join(errors), file=sys.stderr)
        sys.exit(1)

    def embed(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    built = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    html = TEMPLATE.read_text(encoding="utf-8")
    for token in ("__OZET_JSON__", "__RISK_JSON__", "__BUILT_AT__"):
        if html.count(token) != 1:
            print(f"Şablonda {token} tam bir kez bulunmalı", file=sys.stderr)
            sys.exit(1)
    html = html.replace("__OZET_JSON__", embed(ozet)).replace("__RISK_JSON__", embed(risk)).replace("__BUILT_AT__", built)
    OUT.write_text(html, encoding="utf-8")
    print(f"index.html yazıldı ({len(html):,} bayt): özet {ozet.get('researchDate')}, risk {risk[0].get('asOf')}, {len(ozet['candidates'])} aday")


if __name__ == "__main__":
    main()
