// Every project is in the HTML, so the page is complete without JavaScript; this only adds the filter.
const filters = document.querySelector('.filters');
const buttons = [...filters.querySelectorAll('button')];
const items = [...document.querySelectorAll('#work [data-cat]')];
const subs = [...document.querySelectorAll('#work .sub')];
const status = document.getElementById('filter-status');

function show(button) {
  const key = button.dataset.filter;
  buttons.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
  items.forEach(el => { el.hidden = key !== 'all' && el.dataset.cat !== key; });
  subs.forEach(s => { s.hidden = !s.querySelector('[data-cat]:not([hidden])'); });
  const n = items.filter(el => !el.hidden).length;
  status.textContent = `Showing ${n} ${key === 'all' ? '' : button.textContent + ' '}projects`;
}

filters.hidden = false;
buttons.forEach(b => b.addEventListener('click', () => show(b)));

// Old links like #superstore must not land on a filtered-out project.
const reveal = () => { const t = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); if (t && t.closest('[hidden]')) show(buttons[0]); };
window.addEventListener('hashchange', reveal);
