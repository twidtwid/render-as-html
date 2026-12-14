// Theme toggle: light by default, dark opt-in, persists in localStorage.
// Guarded against file:// / sandboxed contexts where storage access throws.
(function() {
  const KEY = 'render-as-html.theme';
  let saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  if (saved === 'dark') document.body.classList.add('dark');
  const btn = document.getElementById('theme-toggle');
  if (!btn) return;
  btn.addEventListener('click', () => {
    const dark = document.body.classList.toggle('dark');
    try { localStorage.setItem(KEY, dark ? 'dark' : 'light'); } catch (e) {}
  });
})();
