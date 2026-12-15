# Shreyas Adyanthaya: portfolio

Static portfolio site for GitHub Pages. A homepage lists the projects, and each case study has its own page under `projects/`. There is no build step: open `index.html` or serve the folder with any static web server.

## Projects

| Folder | Category | What it is |
|---|---|---|
| `projects/powerbi-airline-safety` | Power BI | Airline incident and fatal-accident rates, 1985-1999 vs 2000-2014 |
| `projects/powerbi-energy-emissions` | Power BI | Global CO2 emissions and energy mix, 2000-2025 |
| `projects/power-automate-report-workflow` | Power Automate | Weekly KPI email, exception approvals and a Forms intake flow |
| `projects/python-demand-forecasting` | Data Analysis | Hourly bike-rental demand forecast |
| `projects/sql-hr-attrition` | Data Analysis | SQL analysis of employee attrition |

Each project folder has an `index.html` case study, a `README.md`, `data/`, `images/` and `src/`. Older projects (Superstore, Stocks, Zomato, elections, online store, fraud detection, stroke prediction) link to their write-ups on datascienceportfol.io.

## Layout

- `index.html`: the homepage. `404.html`: the not-found page (root-absolute paths, so it works at any depth).
- `projects/<slug>/index.html`: the five case studies, one shared template (context to files, prev/next links).
- `assets/site.css`, `assets/site.js`: the one stylesheet and one script every page uses. The script is progressive enhancement only (sticky-header hairline, active section, reveals, project filter); every page is complete without it.
- `assets/fonts/`: self-hosted Libre Caslon Text and Public Sans (woff2) with their OFL licences (`assets/LibreCaslon-LICENSE.txt`, `assets/fonts/OFL-PublicSans.txt`). `assets/libre-caslon-text.ttf` is only used by `tools/make_og.py` and `tools/make_cards.py`.
- `assets/og.png` (1200x630 social card for the homepage), `assets/og-<slug>.png` (one per case study), `assets/apple-touch-icon.png`, `assets/favicon.svg`.
- `robots.txt`, `sitemap.xml`, `.nojekyll`.

## Tools (author time only, need Pillow)

- `python3 tools/optimize_images.py`: writes `<name>.webp` and `<name>-800.webp` next to every chart PNG in `projects/*/images/`. Pages serve them through `<picture>` with the PNG as fallback. Re-run after changing a chart.
- `python3 tools/make_og.py`: redraws `assets/og.png`, the five `assets/og-<slug>.png` cards and `assets/apple-touch-icon.png`.
- `python3 tools/make_cards.py`: redraws the homepage card for each case study (`projects/<slug>/images/card.png`, 1200x750) from its `data/processed` files; run `tools/optimize_images.py` after it.

When `site.css` or `site.js` change, bump the `?v=` query in the pages.

## GitHub Pages

Publish from the `main` branch root of `shreyas7019/shreyas7019.github.io`. Keep `.nojekyll`, `assets/` and `projects/` next to the homepage files.
