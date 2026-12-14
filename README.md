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

- `index.html`, `style.css`, `script.js`: the homepage.
- `assets/`: favicon, images and the self-hosted Libre Caslon Text font with its license.

## GitHub Pages

Publish from the `main` branch root of `shreyas7019/shreyas7019.github.io`. Keep `.nojekyll`, `assets/` and `projects/` next to the homepage files.
