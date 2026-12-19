// Runs inside the same-origin browser harness; keep dependencies inside the function.
export async function roundTripTasks(open, check) {
  const equal = (action, actual, expected) =>
    check(JSON.stringify(actual) === JSON.stringify(expected), action, actual, expected);
  const begin = 'BEGIN ARTIFACT STATE DATA';
  const end = 'END ARTIFACT STATE DATA';
  const tricky = `  line "one"\n${begin}\n\\n\n${end}\nlast  `;
  let frame;
  const get = selector => frame.document.querySelector(selector);
  const click = selector => get(selector).click();
  function input(field, value, event = 'input') {
    field.value = value;
    field.dispatchEvent(new frame.Event(event, { bubbles: true }));
  }

  for (const [name, fn] of [['timeline', 'highlightText'], ['execution-log', 'mark']]) {
    frame = await open('examples/' + name + '.html', 375, 812);
    if (name === 'timeline') {
      const storage = frame.Storage.prototype;
      const getItem = storage.getItem;
      storage.getItem = () => { throw Error('denied'); };
      try {
        equal('storage denied preserves timeline', frame.safeSessionJson('collapseState', {}), {});
      } finally {
        storage.getItem = getItem;
      }
    }
    const box = frame.document.createElement('div');
    const sample = 'R&D <draft> [東京]';
    for (const term of ['&', '<', '[東京]', 'amp']) {
      box.innerHTML = frame[fn](sample, term);
      equal(name + ' literal text', box.textContent, sample);
      equal(name + ' literal mark', box.querySelector('mark')?.textContent || '', term === 'amp' ? '' : term);
    }
  }

  async function denied(button, selector) {
    const out = get(selector);
    let attempted;
    Object.defineProperty(frame.navigator, 'clipboard', {
      configurable: true,
      value: { writeText(text) {
        attempted = text;
        equal('output populated before copy', out.value, text);
        return Promise.reject(new frame.Error('denied'));
      } }
    });
    click(button);
    await new Promise(resolve => setTimeout(resolve, 0));
    equal(selector + ' clipboard text', attempted, out.value);
    equal(selector + ' visible and focused',
      out.getClientRects().length > 0 && frame.document.activeElement === out, true);
    equal(selector + ' selection', [out.selectionStart, out.selectionEnd], [0, out.value.length]);
    return out.value;
  }

  function state(text, filename) {
    equal('prompt filename', text.startsWith('In ' + filename + ','), true);
    for (const marker of [begin, end]) equal('single ' + marker, text.split(marker).length, 2);
    const lines = text.split('\n');
    const start = lines.indexOf(begin);
    equal('standalone delimiters around one data line', start > 0 && lines.indexOf(end) === start + 2, true);
    const data = lines[start + 1];
    equal('escaped data lines', data.includes('\n'), false);
    return JSON.parse(data);
  }

  for (const width of [375, 1180]) {
    for (const file of ['alternatives.html', 'config.html']) {
      frame = await open('references/' + file, width, 800);
      const original = frame.document.documentElement.cloneNode(true);
      const submit = 'button[type=submit]';
      const pick = file === 'alternatives.html';
      const expected = pick ? {choice:'change', reason:tricky.trim()} : {email:true,digest:true};
      const tap = selector => {
        const el = get(selector);
        if (width === 375) el.dispatchEvent(new frame.PointerEvent('pointerdown', {pointerType:'touch'}));
        el.click();
      };
      if (pick) {
        tap('[value=change]');
        input(get('[name=reason]'), tricky);
      } else {
        tap('[name=digest]');
        equal('reject dependency conflict', get(submit).disabled && get('output').textContent.includes('requires'), true);
        tap('[name=email]');
      }
      const delta = state(await denied(submit, '#fallback'), file);
      equal('resolved delta', delta, expected);
      const source = original.querySelector('#source');
      source.textContent = JSON.stringify({...JSON.parse(source.textContent), ...delta}).replace(/</g, '\\u003c');
      const reopened = document.createElement('iframe');
      reopened.width = width;
      reopened.height = 800;
      const loaded = new Promise(resolve => { reopened.onload = resolve; });
      reopened.srcdoc = '<!doctype html>' + original.outerHTML;
      document.body.append(reopened);
      await loaded;
      frame = reopened.contentWindow;
      const fields = get('form').elements;
      if (pick) equal('restored decision', [fields.choice.value, fields.reason.value], ['change', tricky.trim()]);
      else equal('restored config', [fields.email.checked, fields.digest.checked, fields.charts.checked], [true,true,false]);
      equal('no outstanding edits', get(submit).disabled && get('output').textContent === 'No changes', true);
      tap(pick ? '[value=benefit]' : '[name=charts]');
      equal('new edit after reopen', get(submit).disabled, false);
      click('[type=reset]');
      equal('reset to revised source', get(submit).disabled, true);
      reopened.remove();
    }
  }

  // Exercise the shipped ciphertext once, then reuse the decoded slides with
  // disposable identities. No browser profile notes are edited by the test.
  const passKey = 'render-as-html.deck-review.review-demo-7f43.pass';
  const priorPass = sessionStorage.getItem(passKey);
  const testId = 'round-trip-' + crypto.randomUUID();
  const key = 'render-as-html.deck-review.notes.v2.' + testId;
  let payload;
  async function deck(id, reverse = false) {
    sessionStorage.removeItem(passKey);
    frame = await open('examples/deck-review.html', 1100, 850);
    payload ??= await frame.decrypt('demo');
    const slides = [...payload.slides];
    if (reverse) slides.reverse();
    frame.decrypt = async () => ({ ...payload, deck: { ...payload.deck, id }, slides });
    await frame.unlock('demo');
    click('#start');
  }
  try {
    await deck(testId);
    const [first, second] = payload.slides;
    const box = frame.document.createElement('div');
    box.innerHTML = frame.slideSVG({...first, headline: 'A <draft> & B', title: '" quoted'});
    equal('slide data stays text', box.querySelector('draft') === null && box.textContent.includes('A <draft> & B'), true);
    box.replaceChildren(frame.statusContent('<p id="extra"><strong>label</strong><button>plain</button></p>'));
    equal('status formatting only', box.innerHTML, '<p><strong>label</strong>plain</p>');
    const storage = frame.Storage.prototype;
    const write = storage.setItem;
    storage.setItem = function(k, v) {
      if (k === key) throw new frame.Error('write denied');
      return write.call(this, k, v);
    };
    input(get('#note'), 'alpha note');
    click('#next');
    input(get('#note'), 'beta note');
    click('#prev');
    equal('blocked previous note', get('#note').value, 'alpha note');
    equal('failed save warning', get('#saved').textContent.startsWith('Session only'), true);
    equal('note badge', get('#badge').textContent, '2 slides noted');
    equal('note dots', frame.document.querySelectorAll('.dot.has').length, 2);
    click('#tab-send');
    const expected = `${payload.deck.title}\n${payload.deck.subtitle}\nNotes on 2 of ${payload.slides.length} slides\n\nSlide 01 — ${first.title}\nalpha note\n\nSlide 02 — ${second.title}\nbeta note`;
    equal('mailto body', new URL(get('#mail').href).searchParams.get('body'), expected);
    equal('manual deck copy', await denied('#copyall', '#exportbox'), expected);
    frame.confirm = () => true;
    click('#clearall');
    equal('session clear', get('#badge').textContent, 'no notes yet');
    equal('cleared export', get('#exportbox').value.includes('alpha note'), false);
    click('#tab-slides');
    equal('cleared note', get('#note').value, '');
    equal('no failed writes persisted', localStorage.getItem(key), null);
    storage.setItem = write;
    input(get('#note'), 'persistent');
    equal('successful write', get('#saved').textContent, 'Saved in this browser');
    await deck(testId);
    equal('reopened note', get('#note').value, 'persistent');
    await deck(testId, true);
    equal('ordinal not reused', get('#note').value, '');
    click('#dots button:last-child');
    equal('original slide identity', get('#note').dataset.slideId, first.id);
    equal('note follows slide', get('#note').value, 'persistent');
    await deck(testId + '-other');
    equal('same title independent deck', get('#badge').textContent, 'no notes yet');
  } finally {
    localStorage.removeItem(key);
    if (priorPass === null) sessionStorage.removeItem(passKey);
    else sessionStorage.setItem(passKey, priorPass);
  }

  frame = await open('examples/document.html', 900, 800);
  for (const section of ['the-claim', 'flatten-test']) {
    get('#' + section + ' h2').textContent = 'Shared heading';
    const prompt = await denied('#' + section + ' .copy-section-btn', '#fallback-' + section);
    const context = state(prompt, 'document.html');
    equal('document identity ' + section, context.sectionId, section);
    equal('duplicate heading', context.heading, 'Shared heading');
  }

  frame = await open('examples/checklist.html', 900, 800);
  const items = [...frame.document.querySelectorAll('.checklist-item')];
  const note = i => items[i].querySelector('.note-textarea');
  items[1].querySelector('.item-title').textContent = items[0].querySelector('.item-title').textContent;
  input(note(0), '');
  items[1].querySelector('.star-btn').click();
  input(note(1), tricky);
  items[2].querySelector('.star-btn').click();
  input(note(2), 'starred');
  const checklist = state(await denied('#copy-btn', '#prompt-output'), 'checklist.html');
  equal('checklist ids, duplicate titles, unstar, clears and notes', checklist.items,
    items.map((item, index) => ({
      id: item.dataset.id, title: item.querySelector('.item-title').textContent.trim(),
      starred: index === 0 || index === 2, note: ['', tricky, 'starred'][index] ?? ''
    })));

  frame = await open('index.html', 900, 800);
  const tuning = get('#cap-output');
  for (const text of [tuning.defaultValue, tuning.value]) {
    equal('design prompt target', text.startsWith('In index.html,'), true);
  }
  const embedded = [...frame.document.querySelectorAll('#cl-list .cl-item')];
  const ids = ['quiet-table', 'tasting-menu', 'recalled-rating', 'sound-level'];
  equal('embedded stable ids', embedded.map(li => li.dataset.id), ids);
  embedded[1].querySelector('.cl-title').textContent = embedded[0].querySelector('.cl-title').textContent;
  const cleared = embedded.map((li, i) => ({
    id: ids[i], title: li.querySelector('.cl-title').textContent.trim(), starred: false, note: ''
  }));
  const preview = get('#cl-export');
  input(embedded[0].querySelector('.cl-note'), tricky);
  const unmarked = cleared.map((row, i) => i === 0 ? { ...row, note: tricky } : row);
  equal('all unmarked live notes', state(preview.value, 'index.html').items, unmarked);
  let copied;
  Object.defineProperty(frame.navigator, 'clipboard', {
    configurable: true, value: { async writeText(text) { copied = text; } }
  });
  click('#cl-copy');
  equal('synchronous clipboard snapshot', copied, preview.value);
  await Promise.resolve();
  embedded[1].querySelector('.cl-star').click();
  input(embedded[1].querySelector('.cl-note'), 'marked');
  const mixed = state(await denied('#cl-copy', '#cl-export'), 'index.html');
  equal('embedded duplicate titles and mixed stars', mixed.items,
    unmarked.map((row, i) => i === 1 ? { ...row, starred: true, note: 'marked' } : row));
  click('#cl-clear');
  equal('live clear', state(preview.value, 'index.html').items, cleared);
  equal('copied clear', state(await denied('#cl-copy', '#cl-export'), 'index.html').items, cleared);

  frame = await open('examples/last30days.html', 382, 580);
  const watch = get('#watch-list li');
  input(watch.querySelector('textarea'), tricky);
  const research = state(await denied('#watch-copy', '#watch-out'), 'last30days.html');
  equal('unmarked watch note', research.items[0], {
    id: watch.dataset.id, item: watch.querySelector('label span').textContent, checked: false, note: tricky
  });
  const followup = state(await denied('.ask button', '#ask-out'), 'last30days.html');
  equal('question as data', followup.question, get('.ask span').textContent.trim());

  frame = await open('examples/execution-log.html', 375, 800);
  input(get('#search'), end);
  const snapshot = state(await denied('#copy', '#fallback'), 'execution-log.html');
  equal('log filter is literal data', snapshot.search, end);

  frame = await open('examples/editorial.html', 375, 800);
  const claim = get('.claim-card');
  const field = claim.querySelector('.poke-note');
  input(field, tricky);
  const feedback = state(await denied('#composer-copy', '#composer-out'), 'editorial.html');
  equal('unvoted editorial note', feedback.claims[0], {
    id: claim.dataset.claimId, title: claim.querySelector('h3').textContent.trim(), stance: '', note: tricky
  });
  input(field, '');
  click('.poke-opt[data-v="reject"] input');
  const revised = state(get('#composer-out').value, 'editorial.html').claims[0];
  equal('cleared note, stable vote', revised, {...feedback.claims[0], stance: 'reject', note: ''});

  frame = await open('examples/triage-board.html', 375, 800);
  const cols = ['now', 'next', 'later', 'cut'];
  const cards = col => [...get('#col-' + col).querySelectorAll('.card')];
  const order = () => cols.map(col => cards(col).map(card => card.dataset.id));
  const initial = order();
  const card = cards('now')[1];
  const select = card.querySelector('.card-move-select');
  input(card.querySelector('.card-rationale'), tricky);
  input(cards('now')[0].querySelector('.card-rationale'), '');
  input(select, 'next', 'change');
  equal('touch moved to end', cards('next').at(-1).dataset.id, card.dataset.id);
  const board = state(await denied('.export-btn:not(.secondary)', '#prompt-out'), 'triage-board.html');
  for (const col of cols) {
    equal(col + ' exported order and rationale', board[col], cards(col).map((c, position) => ({
      id: c.dataset.id, title: c.querySelector('.card-title').textContent, position,
      rationale: c.querySelector('.card-rationale').value
    })));
  }
  click('#undo-btn');
  equal('touch undo order', order(), initial);
  equal('touch undo select', select.value, 'now');

  const transfer = new frame.DataTransfer();
  const drag = (target, type, clientY) => target.dispatchEvent(new frame.DragEvent(type, {
    bubbles: true, cancelable: true, dataTransfer: transfer, clientY
  }));
  const bottom = get('#col-now').getBoundingClientRect().bottom;
  drag(card, 'dragstart', 0);
  drag(get('#col-now'), 'dragover', bottom);
  drag(get('#col-now'), 'drop', bottom);
  drag(card, 'dragend', bottom);
  equal('same-column reorder', order()[0], [initial[0][0], ...initial[0].slice(2), initial[0][1]]);
  click('#undo-btn');
  equal('same-column undo order', order(), initial);
  equal('undo preserves edits', card.querySelector('.card-rationale').value, tricky);
}
