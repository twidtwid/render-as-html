#!/usr/bin/env node
import { escape, indexed, json, list, text } from './lib/build-shape.mjs';
import { interactive, raster } from './lib/interactive.mjs';

function compare(pairs) {
  const buttons = [...document.querySelectorAll('[data-pair]')];
  const choices = [...document.querySelectorAll('[data-action]')];
  const art = [...document.querySelectorAll('[data-inspect]')];
  const stage = byId('wipe-stage'), range = byId('wipe-range');
  const dialog = byId('lightbox'), zoom = byId('zoom'), image = byId('lb-image');
  const note = byId('pair-note');
  const filters = [...document.querySelectorAll('[data-filter]')];
  let active = 0, side = 0, filter = '';
  const matches = item => !filter || (item.verdict || 'open') === filter;
  const invalidate = promptFor('apply the verdicts to the proposed images. Retain the original images and all notes.',
    () => pairs.map(({id,title,verdict,note}) => ({id,title,verdict,note})));
  function status() {
    filters.forEach(b => {
      b.setAttribute('aria-pressed', b.dataset.filter === filter);
      b.disabled = !!b.dataset.filter && !pairs.some(p => (p.verdict || 'open') === b.dataset.filter);
    });
    buttons.forEach((b,i) => {
      const item = pairs[i];
      b.hidden = !matches(item);
      b.setAttribute('aria-pressed', i === active);
      b.textContent = item.title + (item.verdict ? ' · ' + item.verdict : '') + (item.note ? ' · noted' : '');
    });
    choices.forEach(b => b.setAttribute('aria-pressed', b.dataset.action === pairs[active].verdict));
    const kept = pairs.filter(p => p.verdict === 'keep').length;
    const rejected = pairs.filter(p => p.verdict === 'reject').length;
    byId('summary').textContent = kept + ' kept · ' + rejected + ' rejected · ' + (pairs.length-kept-rejected) + ' open';
  }
  function show(index) {
    invalidate();
    active = index;
    const item = pairs[active];
    byId('pair-title').textContent = item.title;
    note.value = item.note;
    art.forEach((b,i) => {
      const side = i === 0 ? item.before : item.after;
      b.setAttribute('aria-label', 'Inspect ' + b.dataset.inspect + ' · ' + side.alt);
      b.querySelector('image').setAttribute('href',side.image);
      byId('wipe-' + b.dataset.inspect).querySelector('image').setAttribute('href',side.image);
    });
    setWipePosition(50);
    status();
  }
  filters.forEach(b => b.onclick = () => {
    filter = b.dataset.filter;
    show(matches(pairs[active]) ? active : pairs.findIndex(matches));
  });
  buttons.forEach((button,i) => button.onclick = () => show(i));
  choices.forEach(b => b.onclick = () => {
    invalidate();
    const item = pairs[active];
    item.verdict = item.verdict === b.dataset.action ? null : b.dataset.action;
    // Keep the edited pair in view when its new verdict leaves the filter.
    if (!matches(item)) filter = '';
    status();
  });
  note.oninput = () => { invalidate(); pairs[active].note = note.value; status(); };
  range.oninput = () => { invalidate(); setWipePosition(range.valueAsNumber); };
  function move(e) {
    const rect = stage.getBoundingClientRect();
    invalidate();
    setWipePosition((e.clientX - rect.left) * 100 / rect.width);
  }
  stage.onpointerdown = e => {
    if (e.button !== 0) return;
    stage.setPointerCapture(e.pointerId);
    move(e);
  };
  stage.onpointermove = e => { if (stage.hasPointerCapture(e.pointerId)) move(e); };
  function magnify(on) {
    zoom.setAttribute('aria-pressed', on);
    zoom.textContent = on ? 'Fit' : '2×';
    image.dataset.zoom = String(on);
    const box = image.parentNode;
    box.scrollLeft = (box.scrollWidth - box.clientWidth)/2;
  }
  function inspect(index) {
    side = index;
    const key = art[index].dataset.inspect;
    const item = pairs[active][key];
    image.src = item.image;
    image.alt = item.alt;
    byId('lb-title').textContent = (side ? 'After' : 'Before') + ' · ' + pairs[active].title;
    if (!dialog.open) dialog.showModal();
    magnify(false);
  }
  art.forEach((b,i) => b.onclick = () => inspect(i));
  zoom.onclick = () => magnify(image.dataset.zoom !== 'true');
  byId('lb-switch').onclick = () => inspect(1-side);
  byId('lb-close').onclick = () => dialog.close();
  dialog.onkeydown = e => {
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); inspect(1-side); }
  };
  show(0);
}

interactive('visual-compare', (spec, {header,bar,parts}) => {
  function side(s) { return {image:raster(s.image), alt:text(s.alt)}; }
  const pairs = list(spec.pairs,'pairs').map(p => ({
    id:p.id,title:text(p.title),before:side(p.before),after:side(p.after),verdict:null,note:p.note == null ? '' : text(p.note),
  }));
  indexed(pairs,'pair id');
  const frame = `<svg viewBox="0 0 800 450" aria-hidden="true"><image width="800" height="450"/></svg>`;
  return {
    body:`${header('Visual comparison')}
      <div class="gallery-controls"><div class="filter-chips" role="group" aria-label="Filter by verdict">
        <button class="chip" data-filter="">All</button><button class="chip" data-filter="open">Open</button>
        <button class="chip" data-filter="keep">Kept</button><button class="chip" data-filter="reject">Rejected</button>
      </div><div class="filter-chips" role="group" aria-label="Choose a pair">
        ${pairs.map(p => `<button class="chip" data-pair="${p.id}">${escape(p.title)}</button>`).join('')}
      </div></div>
      <section class="wipe-panel"><div class="wipe-head"><h2 class="wipe-title" id="pair-title"></h2>
        <div class="cand-actions" role="group" aria-label="Verdict on proposed image">
          <button class="act-btn" data-action="keep">✓ Keep</button>
          <button class="act-btn" data-action="reject">✕ Reject</button>
        </div></div>
        <input class="cand-note" type="text" id="pair-note" placeholder="What should change?" aria-label="Pair notes">
        <div class="gallery-grid pair-grid">
          ${['before','after'].map(key => `<button class="cand-art-btn" data-inspect="${key}">
            ${frame}<span class="zoom-pill">${key === 'before' ? 'Before' : 'After'} · Inspect</span></button>`).join('')}
        </div>
        <div class="wipe-stage-wrap"><div class="wipe-stage" id="wipe-stage" aria-label="Drag the divider" role="group">
          <div class="wipe-layer wipe-before" id="wipe-before">${frame}</div>
          <div class="wipe-layer wipe-after" id="wipe-after">${frame}</div>
          <div class="wipe-divider"></div><div class="wipe-knob" aria-hidden="true">⇄</div>
        </div></div>
        <div class="wipe-slider-row"><label for="wipe-range">Before / after</label>
          <input id="wipe-range" type="range" min="0" max="100" value="50"><span class="wipe-pct" id="wipe-pct"></span></div>
      </section>${bar}
      <dialog class="lightbox" id="lightbox" aria-labelledby="lb-title">
        <div class="lb-head"><h2 class="lb-title" id="lb-title"></h2><div class="lb-nav">
          <button class="btn-secondary" id="lb-switch">Switch</button>
          <button class="btn-secondary" id="zoom">2×</button>
          <button class="btn-secondary" id="lb-close">Close</button></div></div>
        <div class="lb-art"><img id="lb-image" alt=""></div>
      </dialog>`,
    script:`let wipePercent;
${parts.wipe}
(${compare})(${json(pairs)});`,
  };
});
