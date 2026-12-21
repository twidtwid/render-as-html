#!/usr/bin/env node
import { build, escape, indexed, json, link, list, text } from './lib/build-shape.mjs';

function filters() {
  const entity = document.getElementById('entity-filter');
  const source = document.getElementById('source-filter');
  const clear = document.getElementById('clear-filters');
  const articles = [...document.querySelectorAll('article')];
  function apply() {
    const hidden = new Set();
    let count = 0;
    for (const article of articles) {
      article.hidden = (entity.value && !article.dataset.entities.split(' ').includes(entity.value)) ||
        (source.value && !article.dataset.sources.split(' ').includes(source.value));
      if (article.hidden) hidden.add('#' + article.querySelector('.section-heading').id);
      else count++;
    }
    for (const a of document.querySelectorAll('nav a'))
      a.style.display = hidden.has(a.hash) ? 'none' : '';
    clear.hidden = !entity.value && !source.value;
    document.getElementById('section-count').textContent = count + ' of ' + articles.length + ' sections';
    currentEntityKey = '';
    clearEntityActive();
    applySearch(searchInput.value.trim());
    recompute();
    onScroll();
  }
  entity.addEventListener('change', apply);
  source.addEventListener('change', apply);
  clear.addEventListener('click', () => {
    source.value = entity.value = '';
    apply();
  });
}

function references(items, label) {
  return indexed((items ?? []).map(item => ({
    ...item, label: text(item.label ?? item.name),
  })), label);
}

function select(id, title, options) {
  return `<select class="copy-section-btn" id="${id}-filter" aria-label="Filter by ${id}"${options.size ? '' : ' hidden'}>
    <option value="">All ${title}</option>
    ${[...options.values()].map(o => `<option value="${o.id}">${escape(o.label)}</option>`).join('\n')}
  </select>`;
}

build('editorial', (spec, { name, title, image, parts }) => {
  const entities = references(spec.entities, 'entity');
  const sources = references(spec.sources, 'source');
  const sections = list(spec.sections, 'sections');
  indexed(sections, 'section id');
  const links = mobile => sections.map(s =>
    `<a href="#section-${s.id}"${mobile ? '' : ` id="nav-${s.id}"`}>${escape(text(s.title))}</a>`).join('\n');

  // Link names only in the original plain text. Never rewrite existing tags.
  const named = [...entities.values()].filter(e => e.url).sort((a, b) => b.label.length - a.label.length);
  const pattern = named.map(e => e.label.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
  const rx = pattern && new RegExp('(?<![\\p{L}\\p{N}])(' + pattern + ')(?![\\p{L}\\p{N}])', 'gu');
  const prose = value => rx ? text(value).split(rx).map((part, i) => i % 2
    ? link(named.find(e => e.label === part).url, part) : escape(part)).join('') : escape(text(value));

  const articles = sections.map(s => {
    const paragraphs = list(s.paragraphs ?? [s.body], 'paragraphs');
    const tags = s.entities ?? [];
    const refs = s.sources ?? [];
    for (const id of tags) if (!entities.has(id)) throw Error('Unknown entity');
    const evidence = refs.map(id => {
      const item = sources.get(id);
      if (!item) throw Error('Unknown source');
      return item.url ? link(item.url, item.label) : escape(item.label) + ' (no link supplied)';
    });
    return `<article data-entities="${tags.join(' ')}" data-sources="${refs.join(' ')}">
      <div class="section-heading" id="section-${s.id}">
        <h2>${escape(s.title)}</h2>
        <button class="copy-section-btn" data-section="section-${s.id}" aria-label="Copy as prompt for ${escape(s.title)}">copy as prompt</button>
      </div>
      <div class="claim-card" data-claim-id="${s.id}">
        <h3>${prose(s.claim ?? s.title)}</h3>
        ${paragraphs.map(p => `<p>${prose(p)}</p>`).join('\n')}
        <div class="evidence"><strong>Evidence</strong> ${escape(s.evidence ?? '')} ${evidence.join(' · ') || 'No source link supplied.'}</div>
      </div>
    </article>`;
  });
  const groups = Map.groupBy(entities.values(), e => e.category ?? 'Entities');
  const inspector = [...groups].map(([category, entries]) =>
    `<div class="inspector-section"><h3>${escape(category)}</h3>
      ${entries.map(e => `<div class="entity-row" data-entity-key="${e.id}" tabindex="0" role="button" title="Highlight mentions">
        <span class="cat-dot concepts" aria-hidden="true"></span>
        <div class="entity-body"><div class="entity-name">${escape(e.label)}</div>
        <div class="entity-note">${escape(e.note ?? '')}</div></div>
      </div>${e.url ? link(e.url, 'Visit ' + e.label + ' ↗') : ''}`).join('\n')}
    </div>`).join('\n');
  const terms = [...entities].map(([key, e]) => [key, [e.label]]);
  const anchors = sections.map(s => ({ id: 'section-' + s.id, navId: 'nav-' + s.id }));
  return {
    body: `<a class="skip-link" href="#top">Skip to main content</a>
<header class="topbar">
  <details class="mobile-toc" id="mobile-toc"><summary>Contents</summary>
    <nav class="toc-pop" aria-label="Contents">${links(true)}</nav></details>
  <button id="theme-toggle" aria-label="Theme">Theme</button>
  <button id="inspector-toggle" aria-pressed="false">
    <span class="il-hide">hide sidebar</span><span class="il-show">show sidebar</span>
  </button>
</header>
<div id="search-bar" role="search">
  <label for="search-input">Find</label>
  <input id="search-input" type="search" placeholder="Search in text" aria-label="Search text">
  <button id="search-prev" class="search-step" aria-label="Previous match">↑</button>
  <button id="search-next" class="search-step" aria-label="Next match">↓</button>
  <span id="search-count" aria-live="polite"></span><button id="search-clear">× clear</button>
</div>
<div class="studio">
  <aside class="rail-left" aria-label="Article navigation">
    <p class="kicker">${spec.date}</p>
    <h1 class="rail-title"><a href="#top">${title}</a></h1>
    <div class="about-card"><p>${escape(text(spec.dek))}</p></div>
    <nav class="section-nav" aria-label="Sections"><h3>Sections</h3>${links(false)}</nav>
  </aside>
  <main class="center" id="top"><div class="prose-wrap">
    ${image}
    <p class="thesis">${prose(spec.thesis)}</p>
    <div class="takeaways"><h2>Takeaways</h2>
      ${list(spec.takeaways, 'takeaways').map((t, i) => `<div class="takeaway-item">
        <span class="takeaway-num">${i + 1}</span><div class="takeaway-text">${prose(t)}</div></div>`).join('\n')}
    </div>
    <div class="composer-strip">
      ${select('entity', 'entities', entities)} ${select('source', 'sources', sources)}
      <button class="poke-clear" id="clear-filters" hidden>× clear</button>
      <span role="status" id="section-count"></span>
    </div>
    <div id="poke-tally" role="status"><strong id="poke-tally-text"></strong></div>
    <textarea id="global-prompt-fallback" class="prompt-fallback" readonly aria-label="Section prompt"></textarea>
    ${articles.join('\n')}
    <section id="composer-panel" aria-label="Review prompt"><h2>Your feedback</h2>
      <textarea id="composer-out" readonly aria-label="Full review prompt"></textarea>
      <div class="composer-strip"><button id="composer-copy">Copy as prompt</button>
        <span class="composer-hint" id="composer-hint" role="status">Includes all sections and notes.</span>
      </div>
    </section>
  </div></main>
  <aside class="rail-right" aria-label="Entities and sources">
    ${inspector}
    ${sources.size ? `<div class="read-next"><h3>Read next</h3><ul class="read-next-list">
      ${[...sources.values()].map(s => `<li>${s.url ? link(s.url, s.label) : escape(s.label)}</li>`).join('\n')}
    </ul></div>` : ''}
  </aside>
</div>
<footer><span class="ft-path">${name}</span><span class="ft-ts">${spec.date}</span></footer>`,
    script: `${parts['js-prompt']}
const ENTITY_TERMS = Object.fromEntries(${json(terms)});
const sections = ${json(anchors)};
${parts['js-search']}
${parts['js-controls']}
${parts['js-init']}
(${filters})();`,
  };
});
