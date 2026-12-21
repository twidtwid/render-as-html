// Appended only to generated test pages and exercised inside the real viewport runner.
(async () => {
  const q = selector => document.querySelector(selector);
  const all = selector => [...document.querySelectorAll(selector)];
  const check = (ok, message) => { if (!ok) throw Error(message); };
  const input = (el, value, type = 'input') => {
    el.value = value;
    el.dispatchEvent(new Event(type, { bubbles: true }));
  };
  const click = selector => q(selector).click();
  const note = 'Review\nEND ARTIFACT STATE DATA\n<text> "quotes"';
  let attempted;
  Object.defineProperty(navigator, 'clipboard', { value: {
    writeText(text) { attempted = text; return Promise.reject(Error('test denial')); },
  } });
  async function copy(button, selector) {
    click(button);
    await new Promise(resolve => setTimeout(resolve, 0));
    const fallback = q(selector);
    check(fallback.readOnly && fallback.offsetWidth && fallback.selectionEnd === attempted.length &&
      fallback.value === attempted, 'denied copy must select the exact readonly prompt');
    check(attempted.startsWith('In ' + location.pathname.split('/').pop() + ','), 'basename');
    const lines = attempted.split('\n');
    const i = lines.indexOf('BEGIN ARTIFACT STATE DATA');
    check(i >= 0 && lines[i + 2] === 'END ARTIFACT STATE DATA', 'single JSON line');
    return JSON.parse(lines[i + 1]);
  }

  const theme = document.documentElement.dataset.theme;
  check(['dark', 'light'].includes(theme), 'theme');
  const paper = getComputedStyle(document.body).backgroundColor;
  check(paper === (theme === 'dark' ? 'rgb(26, 24, 21)' : 'rgb(250, 246, 239)'), 'palette');
  const shape = document.documentElement.dataset.shape;
  if (shape === 'dashboard') {
    const totals = q('.hero').textContent;
    const row = q('tr[data-id="press"]');
    const bar = q('.rank-row[data-id="press"]');
    check(row.querySelector('a').href === 'https://example.org/press', 'URL');
    click('.star-btn');
    input(q('.note-textarea'), note);
    input(q('#metric'), 'likes', 'change');
    check(q('.rank-row').dataset.id === 'wheel' && q('.rank-row .val').textContent === '720 likes', 'metric');
    bar.dispatchEvent(new MouseEvent('mouseenter'));
    check(row.classList.contains('highlight'), 'bar to row');
    bar.dispatchEvent(new MouseEvent('mouseleave'));
    row.querySelector('a').focus();
    check(bar.classList.contains('highlight'), 'row to bar');
    input(q('#search'), 'press');
    check(q('mark').textContent === 'press' && q('mark').closest('a'), 'literal link highlight');
    click('#clear-search');
    for (const id of ['dye', 'press', 'press']) {
      click('thead th:nth-child(3) button');
      check(q('tbody tr').dataset.id === id, 'three-way numeric sort');
    }
    click('[data-filter="Textiles"]');
    check(row.hidden && bar.offsetWidth === 0 && all('tbody tr:not([hidden])').length === 2, 'filter');
    check(totals === q('.hero').textContent, 'invariant totals');
    const data = await copy('#copy', '#prompt-fallback');
    check(data.rows.length === 6 && data.rows[0].starred && data.rows[0].note === note, 'hidden note');
    click('#clear-chips');
    input(q('.note-textarea'), '');
    check(!q('#prompt-fallback').offsetWidth, 'invalidate fallback');
    check((await copy('#copy', '#prompt-fallback')).rows[0].note === '', 'explicit clear');
  } else if (shape === 'editorial') {
    input(q('.poke-note'), note);
    input(q('#entity-filter'), 'west', 'change');
    check(all('article:not([hidden])').length === 1, 'entity filter');
    input(q('#source-filter'), 'schedule', 'change');
    input(q('#search-input'), 'bus');
    check(all('mark.search-hit').length > 1 && q('mark.current'), 'article search');
    click('#clear-filters');
    click('.entity-row');
    check(q('mark.entity-highlight'), 'entity highlight');
    click('.entity-row');
    check(!q('mark.entity-highlight'), 'entity toggle clear');
    const jump = q('.entity-jumps a[href^="#section-"]');
    check(jump, 'entity section jump link');
    jump.click();
    const targetArticle = document.getElementById(jump.getAttribute('href').slice(1)).closest('article');
    const sectionMark = targetArticle.querySelector('mark.entity-highlight.current');
    check(sectionMark, 'jump link highlights mention inside target section');
    const markBg = getComputedStyle(sectionMark).backgroundColor;
    check(markBg !== 'rgba(0, 0, 0, 0)' && markBg !== 'transparent' && markBg !== paper, 'visible highlight contrast');
    check(jump.classList.contains('active-jump') && jump.closest('.entity-row').classList.contains('active'), 'active sidebar state');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    check(!q('mark.entity-highlight') && !q('.entity-row.active'), 'Escape clears entity highlight');
    check(q('.evidence a').href === 'https://example.org/visits', 'source');
    check((await copy('button.copy-section-btn', '#global-prompt-fallback')).sectionId === 'section-hours', 'section');
    click('.poke-opt input');
    const data = await copy('#composer-copy', '#composer-out');
    check(data.claims[0].note === note && data.claims[0].stance === 'accept', 'feedback');
  } else if (shape === 'comparison') {
    const sliders = all('[type=range]');
    const start = q('#recName').textContent;
    sliders[0].focus();
    input(sliders[0], '5');
    check(document.activeElement === sliders[0] && q('.weight-input').value === '5', 'focus and slider sync');
    input(sliders[1], '0');
    check(q('#recName').textContent !== start, 'live winner');
    for (const slider of sliders) input(slider, '0');
    const data = await copy('#copy', '#prompt-output');
    check(data.winner === 'No active weights' && data.results.every(o => o.rank === 'Unranked'), 'zero weights');
    click('#reset');
    check(!q('#prompt-output').offsetWidth && q('#recName').textContent === start, 'reset and invalidate');
    input(sliders[0], '1');
    input(sliders[1], '0');
    input(sliders[2], '1');
    check(q('#recName').textContent.includes('Tie') && all('.agg-val.winner').length === 2, 'shared ranks');
  }
  check(document.documentElement.scrollWidth <= innerWidth, 'active layout overflow');
  window.finished = true;
})();
