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

function dotClass(category) {
  const c = String(category ?? '').toLowerCase();
  if (/people|person|author|figure|leader|official|exec/.test(c)) return 'people';
  if (/tool|product|chip|hardware|system|tech|model|platform/.test(c)) return 'tools';
  return 'concepts';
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
  const leadIn = value => {
    const raw = text(value);
    const m = raw.match(/^([^:—]{2,70}?)(:\s+|\s+—\s+)(.+)$/s);
    if (!m || /^https?$/i.test(m[1].trim())) return prose(raw);
    return `<strong>${prose(m[1])}</strong>${escape(m[2])}${prose(m[3])}`;
  };

  const entitySections = new Map();
  const sourceSections = new Map();
  const articles = sections.map(s => {
    const paragraphs = s.paragraphs ? list(s.paragraphs, 'paragraphs') : s.body ? [text(s.body)] : [];
    const bullets = s.bullets ? list(s.bullets, 'bullets') : [];
    if (!paragraphs.length && !bullets.length) throw Error('Missing paragraphs or bullets');
    const tags = s.entities ?? [];
    const refs = s.sources ?? [];
    for (const id of tags) {
      if (!entities.has(id)) throw Error('Unknown entity');
      if (!entitySections.has(id)) entitySections.set(id, []);
      entitySections.get(id).push(s);
    }
    const evidence = refs.map(id => {
      const item = sources.get(id);
      if (!item) throw Error('Unknown source');
      if (!sourceSections.has(id)) sourceSections.set(id, []);
      sourceSections.get(id).push(s);
      return item.url ? link(item.url, item.label) : escape(item.label);
    });
    let quoteHtml = '';
    if (s.quote) {
      const qText = typeof s.quote === 'string' ? text(s.quote) : text(s.quote.text);
      const qAttr = typeof s.quote === 'object' && s.quote.attribution
        ? `<cite>${escape(text(s.quote.attribution))}</cite>` : '';
      quoteHtml = `<blockquote class="pull-quote"><p>${prose(qText)}</p>${qAttr}</blockquote>`;
    }
    const evidenceParts = [s.evidence ? escape(s.evidence) : '', evidence.join(' · ')].filter(Boolean);
    return `<article data-entities="${tags.join(' ')}" data-sources="${refs.join(' ')}">
      <div class="section-heading" id="section-${s.id}">
        <h2>${escape(s.title)}</h2>
        <button class="copy-section-btn" data-section="section-${s.id}" aria-label="Copy as prompt for ${escape(s.title)}">copy as prompt</button>
      </div>
      <div class="claim-card" data-claim-id="${s.id}">
        <h3>${prose(s.claim ?? s.title)}</h3>
        ${paragraphs.map(p => `<p>${prose(p)}</p>`).join('\n')}
        ${bullets.length ? `<ul class="claim-bullets">${bullets.map(b => `<li>${leadIn(b)}</li>`).join('\n')}</ul>` : ''}
        ${quoteHtml}
        ${evidenceParts.length ? `<div class="evidence"><strong>Evidence</strong> ${evidenceParts.join(' · ')}</div>` : ''}
      </div>
    </article>`;
  });

  const linkedSources = [...sources.values()].filter(s => s.url);
  const citedSources = [...sources.values()].filter(s => !s.url);
  const publication = spec.publication ?? spec.sourceName;
  const author = spec.author;
  const sourceUrl = spec.sourceUrl ?? linkedSources[0]?.url;
  const kickerHtml = publication
    ? `${sourceUrl ? link(sourceUrl, text(publication)) : escape(text(publication))} · ${spec.date}`
    : spec.date;
  const bylineParts = [];
  if (author) bylineParts.push(`By ${escape(text(author))}`);
  if (sourceUrl) bylineParts.push(link(sourceUrl, 'Read original ↗'));
  const bylineHtml = bylineParts.length ? `<p class="source-byline">${bylineParts.join(' · ')}</p>` : '';

  const groups = Map.groupBy(entities.values(), e => e.category ?? 'Entities');
  const inspector = [...groups].map(([category, entries]) =>
    `<div class="inspector-section"><h3>${escape(category)}</h3>
      ${entries.map(e => {
        const refs = entitySections.get(e.id) ?? [];
        const jumps = refs.length ? `<div class="entity-jumps">${refs.map(
          s => `<a href="#section-${s.id}">${escape(text(s.title))}</a>`).join('')}</div>` : '';
        return `<div class="entity-row" data-entity-key="${e.id}" tabindex="0" role="button" title="Highlight mentions">
        <span class="cat-dot ${dotClass(category)}" aria-hidden="true"></span>
        <div class="entity-body"><div class="entity-name">${e.url ? link(e.url, e.label + ' ↗') : escape(e.label)}</div>
        ${e.note ? `<div class="entity-note">${escape(e.note)}</div>` : ''}${jumps}</div>
      </div>`;
      }).join('\n')}
    </div>`).join('\n');
  const readNextHtml = linkedSources.length ? `<div class="read-next"><h3>Read next</h3><ul class="read-next-list">
      ${linkedSources.map(s => `<li>${link(s.url, s.label + ' ↗')}${s.note ? `<span class="rn-label">${escape(text(s.note))}</span>` : ''}</li>`).join('\n')}
    </ul></div>` : '';
  const citedHtml = citedSources.length ? `<div class="inspector-section"><h3>Cited in piece</h3><ul class="cited-list">
      ${citedSources.map(s => {
        const first = sourceSections.get(s.id)?.[0];
        const titleHtml = first ? `<a href="#section-${first.id}">${escape(s.label)}</a>` : escape(s.label);
        const noteText = s.note ? text(s.note) : (first ? `In: ${text(first.title)}` : '');
        return `<li>${titleHtml}${noteText ? `<span class="rn-label">${escape(noteText)}</span>` : ''}</li>`;
      }).join('\n')}
    </ul></div>` : '';

  const surnameCounts = new Map();
  for (const e of entities.values()) {
    if (dotClass(e.category) !== 'people') continue;
    const words = e.label.trim().split(/\s+/);
    if (words.length >= 2 && words[words.length - 1].length >= 4) {
      const k = words[words.length - 1].toLowerCase();
      surnameCounts.set(k, (surnameCounts.get(k) ?? 0) + 1);
    }
  }
  const terms = [...entities].map(([key, e]) => {
    const listTerms = [e.label];
    if (Array.isArray(e.aliases)) {
      for (const alias of e.aliases) listTerms.push(text(alias));
    }
    if (dotClass(e.category) === 'people') {
      const words = e.label.trim().split(/\s+/);
      const last = words.length >= 2 ? words[words.length - 1] : '';
      if (last.length >= 4 && surnameCounts.get(last.toLowerCase()) === 1) listTerms.push(last);
    }
    return [key, [...new Set(listTerms)]];
  });
  const anchors = sections.map(s => ({ id: 'section-' + s.id, navId: 'nav-' + s.id }));
  return {
    body: `<a class="skip-link" href="#top">Skip to main content</a>
<header class="topbar">
  <details class="mobile-toc" id="mobile-toc"><summary>Contents</summary>
    <nav class="toc-pop" aria-label="Contents">${links(true)}</nav></details>
  <button id="theme-toggle" aria-label="Theme">Theme</button>
  <button id="inspector-toggle" type="button" aria-controls="entity-inspector" aria-expanded="true" aria-pressed="false">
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
    <p class="kicker">${kickerHtml}</p>
    <h1 class="rail-title"><a href="#top">${title}</a></h1>
    ${bylineHtml}
    <div class="about-card"><p>${escape(text(spec.dek ?? spec.subtitle ?? spec.description ?? spec.title))}</p></div>
    <nav class="section-nav" aria-label="Sections"><h3>Sections</h3>${links(false)}</nav>
  </aside>
  <main class="center" id="top"><div class="prose-wrap">
    ${image}
    <p class="thesis">${prose(spec.thesis)}</p>
    <div class="takeaways"><h2>Takeaways</h2>
      ${list(spec.takeaways, 'takeaways').map((t, i) => `<div class="takeaway-item">
        <span class="takeaway-num">${i + 1}</span><div class="takeaway-text">${leadIn(t)}</div></div>`).join('\n')}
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
  <aside class="rail-right" id="entity-inspector" aria-label="Entities and sources">
    ${readNextHtml}
    ${inspector}
    ${citedHtml}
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
