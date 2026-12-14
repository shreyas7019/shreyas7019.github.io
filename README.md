# Shreyas Adyanthaya — portfolio

A static portfolio for GitHub Pages. Open `index.html` or serve this folder with any static web server. There are no packages to install and no build step.

## What ships

`index.html`, `style.css`, `script.js`, `.nojekyll` and `assets/` (favicon, the three local project previews, and the self-hosted Libre Caslon Text font with its license).

## Updating content

- Everything is plain HTML in `index.html`: projects, experience, dates and contact details.
- Projects sit in three category groups: Power BI, Power Automate and Data Analysis. To add one, copy an existing `<li class="card">` into the right group.
- The Power Automate group holds a "Coming soon" placeholder marked `TODO(owner)`. Replace that card with a real project when one exists.
- Three previews are local (`assets/superstore.png`, `assets/stocks.png`, `assets/zomato.png`, 800 × 239). The other projects load their preview from `datascienceportfol.io`; if that fails the card shows a "Preview unavailable" panel.
- Colors and typography are CSS variables at the top of `style.css`.
- `script.js` adds the category filter and the image fallback. With JavaScript disabled, the filter is hidden and all projects stay visible.

## GitHub Pages

Place the folder contents at the root of `shreyas7019/shreyas7019.github.io`. Keep `assets/`, `.nojekyll`, `index.html`, `style.css` and `script.js` together.
