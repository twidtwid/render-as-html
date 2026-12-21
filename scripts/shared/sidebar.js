// Sidebar toggle: #inspector-toggle collapses/restores the sidebar via body.inspector-hidden
// and persists per page in localStorage (guarded for file:// and sandboxed pages).
(function () {
  const btn = document.getElementById('inspector-toggle');
  if (!btn) return;
  const shape = document.documentElement.dataset.shape || 'page';
  const key = 'render-as-html.sidebar.' + (btn.dataset.sidebarKey || shape) + '.' + (location.pathname || '');
  function read() {
    try { return localStorage.getItem(key) === 'hidden'; } catch (e) { return false; }
  }
  function apply(hidden) {
    document.body.classList.toggle('inspector-hidden', hidden);
    btn.setAttribute('aria-pressed', String(hidden));
    btn.setAttribute('aria-expanded', String(!hidden));
    btn.title = hidden ? 'Show sidebar' : 'Hide sidebar';
    if (!btn.querySelector('.il-hide') && !btn.querySelector('.il-show')) {
      btn.textContent = hidden ? 'Show sidebar' : 'Hide sidebar';
    }
    window.dispatchEvent(new Event('resize'));
  }
  let hidden = read();
  apply(hidden);
  btn.addEventListener('click', () => {
    hidden = !hidden;
    try { localStorage.setItem(key, hidden ? 'hidden' : 'shown'); } catch (e) {}
    apply(hidden);
  });
  window.addEventListener('storage', e => {
    if (e.key === key || e.key === null) { hidden = read(); apply(hidden); }
  });
})();
