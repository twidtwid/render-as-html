// Shared report shell. Keep the data in the markup, including the initial state.
import { bindPrompt, escape as esc, json, link, scaffold, shared, text } from './build-shape.mjs';

export function sourceLink(url, label) {
  if (!/^https?:\/\/[^/\s?#]+/i.test(text(url)) || /[\s\\\x00-\x1f]/.test(url))
    throw Error('Expected a plain HTTP(S) URL');
  const parsed = new URL(url);
  if (parsed.username || parsed.password) throw Error('Unexpected URL credentials');
  return link(url, label);
}

export const search = label => `<div class="report-tools">
  <input id="query" type="search" aria-label="${esc(label)}" placeholder="${esc(label)}">
  <button id="clear">Clear</button><output id="matches"></output>
</div>`;

export function filters(values) {
  return `<div class="report-tools" role="group" aria-label="Filter">
    ${['all', ...values].map(v => `<button data-filter="${esc(v)}" aria-pressed="${v === 'all'}">${esc(v === 'all' ? 'All' : v)}</button>`).join('')}
  </div>`;
}

// Serialized into the page. Use text nodes for user text including search hits.
function mount(start, instruction) {
  const one = selector => document.querySelector(selector);
  const all = selector => [...document.querySelectorAll(selector)];
  let snapshot;
  const invalidate = bindPrompt(one('#copy-prompt'), one('#fallback'), one('#copy-status'),
    instruction, () => snapshot());
  function jump(target) {
    invalidate();
    all('[data-hit]').forEach(el => el.removeAttribute('data-hit'));
    target.setAttribute('data-hit', '');
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: 'center', behavior: 'instant' });
  }
  function filterRows(rows, after = () => {}) {
    const input = one('#query');
    const controls = all('[data-filter]');
    let filter = 'all';
    function apply() {
      invalidate();
      const query = input?.value.trim() || '';
      const pattern = query && new RegExp('(' + escapeRx(query) + ')', 'iu');
      let count = 0;
      for (const row of rows) {
        let hit = !query;
        for (const cell of row.querySelectorAll('[data-search]')) {
          const content = cell.textContent;
          const parts = pattern ? content.split(pattern) : [content];
          if (parts.length > 1) hit = true;
          cell.replaceChildren(...parts.map((part, i) => {
            if (i % 2 === 0) return part;
            const mark = document.createElement('mark');
            mark.textContent = part;
            return mark;
          }));
        }
        row.hidden = !hit || (filter !== 'all' && row.dataset.kind !== filter);
        if (!row.hidden) count++;
      }
      for (const button of controls) button.setAttribute('aria-pressed', button.dataset.filter === filter);
      one('#matches').textContent = count + ' of ' + rows.length + ' shown';
      after(filter);
    }
    if (input) bindSearch(input, one('#clear'), apply);
    for (const button of controls) button.onclick = () => { filter = button.dataset.filter; apply(); };
    apply();
    return () => ({ filter, query: input?.value ?? '' });
  }
  snapshot = start({ one, all, invalidate, jump, filterRows });
}

export function report(spec, { title, name, image, parts }, { layout, instruction, start, extraScript = '' }) {
  const source = spec.source || spec.publication || spec.sourceUrl;
  if (spec.sourceUrl !== undefined) text(spec.sourceUrl);
  const meta = [spec.date, spec.author, spec.context].filter(Boolean).map(esc);
  if (source) meta.push(spec.sourceUrl ? sourceLink(spec.sourceUrl, source) : esc(source));
  const subtitle = spec.subtitle ?? spec.description;
  const head = `<header class="report-head">
    <div class="report-meta">${meta.join(' · ')}</div>
    <h1 class="page-title pr-title">${title}</h1>
    ${subtitle ? `<p class="page-subtitle lede">${esc(subtitle)}</p>` : ''}
    ${image}
    <div class="report-tools">
      <button id="theme-toggle">Theme</button><button id="copy-prompt">Copy as prompt</button>
      <span id="copy-status" role="status"></span>
    </div>
    <textarea id="fallback" aria-label="Prompt to copy" rows="4" readonly hidden></textarea>
  </header>`;
  const foot = `<footer class="report-meta">${esc(name)}</footer>`;
  // The execution log owns the marked controls inside its CSS region.
  const css = parts['report-controls'] ? '' : scaffold('execution-log')['report-controls'];
  if (css == null || !parts.css) throw Error('Missing report scaffold region');
  return {
    css,
    body: `<a class="skip-link" href="#main">Skip to content</a>\n${layout(head, foot)}`,
    script: `${shared('escape-rx')}\n${shared('search')}\n${bindPrompt}\n${mount}\nmount(${start}, ${json(instruction)});${extraScript ? '\n' + extraScript : ''}`,
  };
}
