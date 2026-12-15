# aydogmus.org/insights — Piyasa Notları

Public page with two sections taken from the private **SE Finder Radar** research tool:

- **Özet**: daily market summary, this week's calendar and the research candidates with their scores
- **Makro**: the main macro themes (rates, inflation, oil, gold, Bitcoin, Japan…) with direction, reading, impact and what to watch
- **Sektörler**: bull and bear case, confidence and indicators to watch for the sectors in focus
- **Piyasa riski**: US equity market risk gauge (stress and fragility)

The page has a TR / EN switch (remembered in the browser; `?lang=en` opens the English version). Personal portfolio data is never published. `build.py` only embeds fields on an allow-list and refuses to build if public text looks like it mentions personal holdings, or if the Turkish and English files disagree on candidates, scores or indicator values.

## Files

| Path | What it is |
|---|---|
| `index.html` | The built page. This is the only file the web server needs. |
| `src/template.html` | Page layout and rendering code. Data is injected at build time. |
| `data/ozet.json`, `data/ozet.en.json` | Public summary data in Turkish and English (latest analysis, cleaned): summary, agenda, candidates, macro and sectors. |
| `data/risk.json`, `data/risk.en.json` | Risk measurements in Turkish and English, newest first, at most 12. |
| `build.py` | Validates the data and writes `index.html`. |

## Updating

```
python3 build.py      # exits non-zero and leaves index.html alone if a check fails
git commit -am "Güncelleme" && git push
```

A scheduled task does this every Tuesday–Saturday morning after the radar's overnight research.

## Getting it onto the site (cPanel)

The server fetches the built page from GitHub. In cPanel → **Cron Jobs**, add:

```
15 * * * * curl -fsS -o /home2/aydogmus/public_html/insights/index.html.tmp https://raw.githubusercontent.com/speedozi/aydogmus-insights/main/index.html && mv /home2/aydogmus/public_html/insights/index.html.tmp /home2/aydogmus/public_html/insights/index.html
```

It runs at minute 15 of every hour, so the page is at most an hour behind GitHub. The download goes to a temporary file first, so a failed download never replaces the live page.
