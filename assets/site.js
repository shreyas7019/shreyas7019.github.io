// Progressive enhancement only: every section and project is in the HTML, so the page is complete without this file.
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// Hairline under the sticky header once the page has scrolled (a sentinel, no scroll listener).
const mast = document.querySelector('.mast');
if (mast && 'IntersectionObserver' in window) {
  const s = document.createElement('div');
  s.style.cssText = 'position:absolute;top:0;height:1px;width:1px';
  document.body.prepend(s);
  new IntersectionObserver(([e]) => mast.classList.toggle('scrolled', !e.isIntersecting)).observe(s);
}

// Active section in the main nav and in the case-study contents rail.
const spyLinks = $$('.mast nav a[href^="#"], .toc a[href^="#"]');
if (spyLinks.length && 'IntersectionObserver' in window) {
  const spy = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    spyLinks.forEach(a => a.toggleAttribute('aria-current', a.hash === '#' + e.target.id));
  }), { rootMargin: '-40% 0px -55% 0px' });
  // #intro has no link, so reaching it clears the indicator.
  new Set([...spyLinks.map(a => a.hash), '#intro']).forEach(h => { const t = document.getElementById(h.slice(1)); t && spy.observe(t); });
}

// Entrance reveals (CSS hides them only under .js and no-preference motion).
const rev = $$('[data-reveal]');
if (rev.length && 'IntersectionObserver' in window) {
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' });
  rev.forEach(el => io.observe(el));
} else rev.forEach(el => el.classList.add('in'));

// Project filter (home only).
const filters = document.querySelector('.filters');
if (filters) {
  const buttons = $$('button', filters);
  const items = $$('.cases [data-cat]');
  const status = document.getElementById('filter-status');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const show = btn => {
    const key = btn.dataset.filter;
    buttons.forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
    items.forEach(el => { el.hidden = key !== 'all' && el.dataset.cat !== key; el.classList.add('in'); });
    const n = items.filter(el => !el.hidden).length;
    status.textContent = `Showing ${n} of ${items.length} case studies`;
  };
  const go = btn => (document.startViewTransition && !reduce) ? document.startViewTransition(() => show(btn)) : show(btn);
  filters.hidden = false;
  buttons.forEach(b => b.addEventListener('click', () => go(b)));
  // Deep links such as #sql-hr-attrition must not land on a filtered-out project.
  window.addEventListener('hashchange', () => { const t = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); if (t && t.closest('[hidden]')) show(buttons[0]); });
}
