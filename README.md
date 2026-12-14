# Shreyas Adyanthaya — portfolio

A static portfolio site for GitHub Pages: a homepage plus a `projects/` folder with five case studies. There are no packages to install and no build step; open `index.html` or serve this folder with any static web server.

## What is here

- `index.html`, `style.css`, `script.js`: the homepage (projects with a category filter, skills, experience, contact).
- `assets/`: favicon, three local project previews and the self-hosted Libre Caslon Text font with its license.
- `projects/<slug>/`: one folder per case study, each with an `index.html` page, a `README.md`, `data/`, `images/` and `src/`.

| Project | Category |
|---|---|
| `powerbi-airline-safety` | Power BI |
| `powerbi-energy-emissions` | Power BI |
| `power-automate-report-workflow` | Power Automate |
| `python-demand-forecasting` | Data Analysis |
| `sql-hr-attrition` | Data Analysis |

The older projects (Superstore, Stocks, Zomato, elections, online store, fraud detection, stroke prediction) link to their write-ups on datascienceportfol.io.

## Editing

- Projects sit in three category groups in `index.html`: Power BI, Power Automate and Data Analysis. To add one, copy an existing `<li class="card">` into the right group.
- Card thumbnails are shown at 16:9. Case-study covers are 1200 × 675; older previews are 800 × 239 and are letterboxed. Remote previews that fail to load show a "Preview unavailable" panel.
- Colors and typography are CSS variables at the top of `style.css`.
- `script.js` adds the category filter and the image fallback. With JavaScript disabled the filter is hidden and every project stays visible.

## GitHub Pages

Publish from the `main` branch root of `shreyas7019/shreyas7019.github.io`. Keep `.nojekyll`, `assets/` and `projects/` alongside the homepage files.
