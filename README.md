# aydogmus.org/insights — Piyasa Notları

Public page with these sections taken from the private **SE Finder Radar** research tool:

- **Özet**: daily market summary, this week's calendar and the research candidates with their scores
- **Makro**: the main macro themes (rates, inflation, oil, gold, Bitcoin, Japan…) with direction, reading, impact and what to watch
- **Sektörler**: bull and bear case, confidence and indicators to watch for the sectors in focus
- **Piyasa riski**: US equity market risk gauge (stress and fragility)
- **2027 Tahminleri**: big banks' end-2027 forecasts for the S&P 500, Nasdaq 100, US 10-year yield, gold, Bitcoin, USD/JPY, EUR/USD, USD/TRY, EUR/TRY, Brent and Euro Stoxx 50, frozen on 31 December 2026, with the average, the latest value and the distance to the average

Each language has its own URL: Turkish at `/insights/` and English at `/insights/en/`, with canonical and hreflang tags pointing at each other and a TR / EN switch made of plain links. Old `?lang=en` links move to `/insights/en/`, and a remembered English choice moves visitors from `/insights/` to the English page. Personal portfolio data is never published. `build.py` only embeds fields on an allow-list and refuses to build if public text looks like it mentions personal holdings, or if the Turkish and English files disagree on candidates, scores or indicator values.

## Files

| Path | What it is |
|---|---|
| `index.html` | The built Turkish page (`/insights/`). |
| `en/index.html` | The built English page (`/insights/en/`). |
| `src/template.html` | Page layout and rendering code. Data is injected at build time. |
| `data/ozet.json`, `data/ozet.en.json` | Public summary data in Turkish and English (latest analysis, cleaned): summary, agenda, candidates, macro and sectors. |
| `data/risk.json`, `data/risk.en.json` | Risk measurements in Turkish and English, newest first, at most 12. |
| `data/tahmin2027.json` | Bilingual end-2027 forecasts: `doc` is frozen on 31 December 2026 and never edited; `current` holds the latest values (refreshed each weekday); `final` gets the end-2027 actuals in January 2028. |
| `build.py` | Validates the data and writes `index.html` and `en/index.html`. |

## Updating

```
python3 build.py      # exits non-zero and leaves both pages alone if a check fails
git add data index.html en && git commit -m "Güncelleme" && git push
```

A scheduled task does this every Tuesday–Saturday morning after the radar's overnight research.

## Getting it onto the site (cPanel)

The server fetches the built pages from GitHub. In cPanel → **Cron Jobs**, add both lines:

```
15 * * * * curl -fsS -o /home2/aydogmus/public_html/insights/index.html.tmp https://raw.githubusercontent.com/speedozi/aydogmus-insights/main/index.html && mv /home2/aydogmus/public_html/insights/index.html.tmp /home2/aydogmus/public_html/insights/index.html
16 * * * * mkdir -p /home2/aydogmus/public_html/insights/en && curl -fsS -o /home2/aydogmus/public_html/insights/en/index.html.tmp https://raw.githubusercontent.com/speedozi/aydogmus-insights/main/en/index.html && mv /home2/aydogmus/public_html/insights/en/index.html.tmp /home2/aydogmus/public_html/insights/en/index.html
```

They run at minutes 15 and 16 of every hour, so the pages are at most an hour behind GitHub. Each download goes to a temporary file first, so a failed download never replaces a live page.

### Redirects (`public_html/.htaccess`)

One address per page: http and www go to `https://aydogmus.org`, and the old `?lang=en` address goes to `/insights/en/`.

```
RewriteEngine On
RewriteCond %{HTTPS} off [OR]
RewriteCond %{HTTP_HOST} ^www\. [NC]
RewriteRule ^ https://aydogmus.org%{REQUEST_URI} [L,R=301]
RewriteCond %{QUERY_STRING} (^|&)lang=en(&|$)
RewriteRule ^insights/?$ https://aydogmus.org/insights/en/? [L,R=301]
```
