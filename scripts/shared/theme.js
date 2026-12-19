// Theme, part 1 (in <head>, before the stylesheet): set <html data-theme> before first paint.
// Saved mode: 'auto' (follow the system), 'light' or 'dark', in 'render-as-html.theme'.
(function () {
  var mode = null;
  try {
    mode = localStorage.getItem('render-as-html.theme');
    if (mode === null) mode = localStorage.getItem('l30-theme');
  } catch (e) {}
  if (mode !== 'light' && mode !== 'dark') {
    mode = window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  document.documentElement.setAttribute('data-theme', mode);
})();
// theme:toggle
// Theme, part 2 (end of <body>): #theme-toggle cycles Auto -> Light -> Dark.
// Icons are inline SVG: the Unicode sun, moon and half-circle glyphs fall back to a wrong glyph on iOS.
// Storage is guarded: file:// and sandboxed pages can throw on access.
(function () {
  const KEY = 'render-as-html.theme', OLD = 'l30-theme';
  const MODES = ['auto', 'light', 'dark'];
  const NAMES = { auto: 'Auto', light: 'Light', dark: 'Dark' };
  const root = document.documentElement;
  const btn = document.getElementById('theme-toggle');
  const media = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : null;
  const svg = shape => '<svg class="theme-icon" viewBox="0 0 16 16" width="14" height="14" fill="none" ' +
    'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" ' +
    'aria-hidden="true" focusable="false">' + shape + '</svg>';
  const ICONS = {
    auto: svg('<circle cx="8" cy="8" r="6"/><path d="M8 2a6 6 0 0 1 0 12Z" fill="currentColor"/>'),
    light: svg('<circle cx="8" cy="8" r="3"/><path d="M8 1v2M8 13v2M1 8h2M13 8h2M3.05 3.05l1.4 1.4' +
      'M11.55 11.55l1.4 1.4M3.05 12.95l1.4-1.4M11.55 4.45l1.4-1.4"/>'),
    dark: svg('<path d="M13.5 9.5A6 6 0 0 1 6.5 2.5a6 6 0 1 0 7 7Z"/>'),
  };
  function read() {
    let saved = null;
    try {
      saved = localStorage.getItem(KEY);
      if (saved === null) saved = localStorage.getItem(OLD);  // briefs built before the shared key
    } catch (e) {}
    return MODES.includes(saved) ? saved : 'auto';
  }
  let mode = read();
  function apply() {
    const theme = mode === 'auto' ? (media && media.matches ? 'dark' : 'light') : mode;
    root.setAttribute('data-theme', theme);
    root.setAttribute('data-theme-mode', mode);
    if (btn) {
      const next = NAMES[MODES[(MODES.indexOf(mode) + 1) % MODES.length]];
      btn.innerHTML = ICONS[mode] + '<span class="theme-label">' + NAMES[mode] + '</span>';
      btn.setAttribute('aria-label', 'Theme: ' + NAMES[mode] + '. Switch to ' + next + '.');
      btn.title = 'Theme: ' + NAMES[mode];
    }
    document.dispatchEvent(new CustomEvent('themechange', { detail: { mode, theme } }));
  }
  if (btn) btn.addEventListener('click', () => {
    mode = MODES[(MODES.indexOf(mode) + 1) % MODES.length];
    try { localStorage.setItem(KEY, mode); localStorage.removeItem(OLD); } catch (e) {}
    apply();
  });
  if (media && media.addEventListener) media.addEventListener('change', apply);
  window.addEventListener('storage', event => {
    if (event.key === KEY || event.key === OLD || event.key === null) { mode = read(); apply(); }
  });
  apply();
})();
