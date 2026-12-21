#!/usr/bin/env node
import { escape, indexed, json, list, text } from './lib/build-shape.mjs';
import { interactive, raster } from './lib/interactive.mjs';

function review(deckId, slides) {
  const picker = [...document.querySelectorAll('[data-slide]')];
  const choices = [...document.querySelectorAll('[data-verdict]')];
  const note = byId('note'), preview = byId('preview'), saved = byId('saved');
  const key = 'render-as-html.deck-review.feedback.v1.' + deckId;
  let storage = true;
  const records = new Map();
  try {
    const raw = localStorage.getItem(key);
    if (raw !== null) {
      const entries = JSON.parse(raw);
      if (!Array.isArray(entries)) throw Error();
      for (const {id, verdict, note} of entries) {
        if (typeof id !== 'string' || records.has(id) || typeof note !== 'string' ||
            !['approve','revise','flag',null].includes(verdict)) throw Error();
        records.set(id, {id,verdict,note});
      }
    }
  } catch { storage = false; }
  for (const {id} of slides) if (!records.has(id)) records.set(id,{id,verdict:null,note:''});
  const feedback = slides.map(s => records.get(s.id));
  const invalidate = promptFor('apply the slide decisions and notes. Preserve the order and all approved slides.',
    () => ({deckId, slides:feedback.map((entry,i) => ({...entry,title:slides[i].title}))}));
  function status() {
    const approved = feedback.filter(f => f.verdict === 'approve').length;
    byId('counter').textContent = approved + ' / ' + slides.length + ' approved';
    picker.forEach((b,i) => {
      const {verdict,note} = feedback[i];
      b.setAttribute('aria-pressed', i === view-1);
      b.textContent = (i+1) + ' · ' + slides[i].title + (verdict ? ' · ' + verdict : '') + (note ? ' · noted' : '');
    });
    choices.forEach(b => b.setAttribute('aria-pressed', b.dataset.verdict === feedback[view-1].verdict));
    saved.textContent = storage ? 'Saved in this browser' : 'Storage unavailable. Copy before closing.';
  }
  function save() {
    invalidate();
    if (storage) {
      try { localStorage.setItem(key,JSON.stringify([...records.values()])); }
      catch { storage = false; }
    }
    status();
  }
  function show(i) {
    invalidate();
    view = i+1;
    const slide = slides[i];
    byId('slide-title').textContent = slide.title;
    byId('slide-kicker').textContent = 'Slide ' + view + ' of ' + slides.length;
    if (slide.image) {
      const img = new Image();
      img.alt = slide.alt;
      img.src = slide.image;
      preview.replaceChildren(img);
    } else {
      preview.innerHTML = slideSVG(slide);
      // Keep the full headline within the text column at every viewport.
      const [,headline] = preview.querySelectorAll('text');
      if (headline.getComputedTextLength() > 740) {
        headline.setAttribute('lengthAdjust','spacingAndGlyphs');
        headline.setAttribute('textLength',740);
      }
    }
    byId('track').textContent = slide.script;
    note.value = feedback[i].note;
    note.setAttribute('aria-label','Note for ' + slide.title);
    byId('prev').disabled = i === 0;
    byId('next').disabled = i === slides.length-1;
    status();
  }
  note.oninput = () => { feedback[view-1].note = note.value; save(); };
  choices.forEach(b => b.onclick = () => {
    const entry = feedback[view-1];
    entry.verdict = entry.verdict === b.dataset.verdict ? null : b.dataset.verdict;
    save();
  });
  picker.forEach((b,i) => b.onclick = () => show(i));
  byId('prev').onclick = () => show(view-2);
  byId('next').onclick = () => show(view);
  document.addEventListener('keydown', e => {
    if (e.target.matches('input, textarea') || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'ArrowLeft') byId('prev').click();
    if (e.key === 'ArrowRight') byId('next').click();
  });
  show(0);
}

interactive('deck-review', (spec, {title,subtitle,image,theme,copy,fallback,parts}) => {
  const deckId = text(spec.deckId);
  if (!/^[\w-]+$/.test(deckId)) throw Error('Invalid deck id');
  const slides = list(spec.slides,'slides').map(s => {
    const slide = {id:s.id, title:text(s.title), script:(s.lines ?? []).map(text).join(' ')};
    if (s.image != null) return {...slide,image:raster(s.image),alt:text(s.alt)};
    return {...slide,kicker:text(s.kicker ?? s.title),headline:text(s.headline ?? s.title),body:text(s.body)};
  });
  indexed(slides,'slide id');
  return {
    body:`<header class="topbar"><div class="brand">Deck review</div>
      <div class="tabs">${copy}</div><span class="counter" id="counter" aria-live="polite"></span>${theme}</header>
      <main class="wrap" id="main">${fallback}
        <section class="status"><h1>${title}</h1><p>${subtitle}</p>${image}</section>
        <nav class="actions" aria-label="Slide list">${slides.map(s =>
          `<button class="tab" data-slide="${s.id}">${escape(s.title)}</button>`).join('')}</nav>
        <div class="review-grid"><div class="slide-card">
          <div class="preview" id="preview"></div>
          <div class="slide-meta"><div><p class="kicker" id="slide-kicker"></p><h2 id="slide-title"></h2></div>
            <div class="actions"><button id="prev">Previous</button><button id="next">Next</button></div>
          </div><div class="track"><p id="track"></p></div>
        </div><section class="notes"><h2 class="section-label">Review this slide</h2>
          <div class="actions">${['Approve','Revise','Flag'].map(v =>
            `<button class="tab" data-verdict="${v.toLowerCase()}">${v}</button>`).join('')}</div>
          <label for="note">Slide notes</label><textarea id="note"></textarea><div class="saved" id="saved" role="status"></div>
        </section></div></main>`,
    script:`let view;
${parts.slide}
(${review})(${json(deckId)}, ${json(slides)});`,
  };
});
