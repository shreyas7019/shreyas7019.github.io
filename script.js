// All content lives in index.html, so every project stays visible without JavaScript.
const filters = document.querySelector('.filters');
const buttons = [...filters.querySelectorAll('button')];
const groups = [...document.querySelectorAll('.group')];
const status = document.getElementById('filter-status');

filters.hidden = false; // the buttons only make sense when JS can run them
buttons.forEach(button => button.addEventListener('click', () => {
  const key = button.dataset.filter;
  buttons.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
  groups.forEach(g => { g.hidden = key !== 'all' && g.dataset.cat !== key; });
  status.textContent = `Showing ${key === 'all' ? 'all categories' : button.textContent}`;
}));

// Remote previews may be blocked or missing: show a labelled placeholder instead of a broken image.
document.querySelectorAll('.thumb img').forEach(img => {
  const fail = () => img.closest('.thumb').classList.add('failed');
  img.addEventListener('error', fail);
  if (img.complete && img.naturalWidth === 0 && img.currentSrc) fail();
});

// Old #superstore / #stocks / #zomato links: show everything first so the target is not hidden.
const reveal = () => { const t = document.querySelector(location.hash || 'x'); if (t && t.closest('[hidden]')) buttons[0].click(); };
window.addEventListener('hashchange', reveal); reveal();
