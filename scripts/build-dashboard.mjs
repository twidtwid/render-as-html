#!/usr/bin/env node
import { bindPrompt, build, escape, indexed, link, list, scaffold, shared, text } from './lib/build-shape.mjs';

function dashboard() {
  const byId = id => document.getElementById(id);
  const rows = [...document.querySelectorAll('tbody tr')];
  const bars = [...document.querySelectorAll('.rank-row')];
  const chips = [...document.querySelectorAll('[data-filter]')];
  const search = byId('search');
  const selected = new Set();
  const rowById = new Map(rows.map(row => [row.dataset.id, row]));
  const barById = new Map(bars.map(bar => [bar.dataset.id, bar]));
  const invalidate = bindPrompt(byId('copy'), byId('prompt-fallback'), byId('status'),
    'apply the complete bookmark and note state by ID, including clears. Leave the data unchanged.',
    () => ({ rows: rows.map(row => ({
      id: row.dataset.id, starred: row.querySelector('.star-btn').ariaPressed === 'true',
      note: row.querySelector('textarea').value,
    })) }));

  for (const row of rows) {
    const button = row.querySelector('.star-btn');
    button.addEventListener('click', () => {
      button.ariaPressed = String(button.ariaPressed !== 'true');
      invalidate();
    });
    row.querySelector('textarea').addEventListener('input', invalidate);
  }

  function filter() {
    invalidate();
    const query = search.value.trim();
    const rx = query && new RegExp(escapeRx(query), 'gi');
    let count = 0;
    for (const row of rows) {
      let matches = !rx;
      for (const field of row.querySelectorAll('[data-field]')) {
        const value = field.textContent;
        field.replaceChildren();
        let from = 0;
        if (rx) for (const hit of value.matchAll(rx)) {
          const mark = document.createElement('mark');
          mark.textContent = hit[0];
          field.append(value.slice(from, hit.index), mark);
          from = hit.index + hit[0].length;
          matches = true;
        }
        field.append(value.slice(from));
      }
      row.hidden = !matches || (selected.size > 0 && !selected.has(row.dataset.category));
      if (!row.hidden) count++;
      const bar = barById.get(row.dataset.id);
      if (bar) bar.style.display = row.hidden ? 'none' : '';
    }
    byId('clear-search').style.display = search.value ? 'block' : 'none';
    byId('clear-chips').style.display = selected.size ? 'block' : 'none';
    byId('row-count').textContent = count + ' of ' + rows.length + ' records';
    byId('no-results').style.display = count ? 'none' : 'block';
    for (const chip of chips) {
      const active = selected.has(chip.dataset.filter);
      chip.classList.toggle('active', active);
      chip.ariaPressed = String(active);
    }
  }
  bindSearch(search, byId('clear-search'), filter);
  for (const chip of chips) chip.addEventListener('click', () => {
    const key = chip.dataset.filter;
    if (selected.has(key)) selected.delete(key);
    else selected.add(key);
    filter();
  });
  byId('clear-chips').addEventListener('click', () => { selected.clear(); filter(); });
  filter();

  const collator = new Intl.Collator('en', { numeric: true, sensitivity: 'base' });
  const headers = document.querySelectorAll('th[aria-sort]');
  for (const th of headers) th.querySelector('button').addEventListener('click', () => {
    invalidate();
    const dir = { none: 1, ascending: -1, descending: 0 }[th.ariaSort];
    for (const other of headers) {
      other.ariaSort = 'none';
      other.classList.remove('sort-asc', 'sort-desc');
    }
    const sorted = rows.slice();
    if (dir) {
      th.ariaSort = dir === 1 ? 'ascending' : 'descending';
      th.classList.add(dir === 1 ? 'sort-asc' : 'sort-desc');
      sorted.sort((a, b) => {
        const x = a.cells[th.cellIndex].textContent;
        const y = b.cells[th.cellIndex].textContent;
        return dir * (x.trim() && y.trim() && Number.isFinite(+x) && Number.isFinite(+y)
          ? +x - +y : collator.compare(x, y));
      });
    }
    document.querySelector('tbody').append(...sorted);
  });

  for (const bar of bars) {
    const row = rowById.get(bar.dataset.id);
    for (const el of [bar, row]) {
      const peer = el === bar ? row : bar;
      for (const event of ['mouseenter', 'mouseleave', 'focusin', 'focusout'])
        el.addEventListener(event, () => peer.classList.toggle('highlight', event === 'mouseenter' || event === 'focusin'));
    }
    bar.addEventListener('click', () => {
      row.scrollIntoView({ block: 'center' });
      row.querySelector('.star-btn').focus({ preventScroll: true });
    });
  }
  const series = new Map(bars.map(bar => [bar, JSON.parse(bar.dataset.series)]));
  const sort = byId('sortBy');
  const metric = byId('metric');
  function rank() {
    invalidate();
    const index = metric?.selectedIndex ?? 0;
    const ranked = bars.map(bar => ({ bar, ...series.get(bar)[index] }))
      .sort((a, b) => b.value - a.value);
    const max = ranked[0].value;
    ranked.forEach(({ bar, value, display }, i) => {
      bar.classList.toggle('alt', value === max);
      bar.querySelector('.pos').textContent = i + 1;
      bar.querySelector('.val').textContent = display;
      bar.querySelector('.bar-fill').style.width = (max ? value / max * 100 : 0) + '%';
    });
    if (sort.value !== 'value') ranked.sort((a, b) =>
      collator.compare(a.bar.dataset[sort.value], b.bar.dataset[sort.value]));
    byId('rank').append(...ranked.map(item => item.bar));
  }
  sort?.addEventListener('change', rank);
  metric?.addEventListener('change', rank);
  if (sort) rank();
}

function chartMarkup(chart, rows) {
  if (!chart) return '';
  const metrics = chart.metrics === undefined ? [{ key: 'value' }] : list(chart.metrics, 'metrics');
  indexed(metrics, 'metric key', 'key');
  const items = list(chart.items, 'bar chart items');
  indexed(items, 'bar id');
  const format = new Intl.NumberFormat('en-US', { maximumFractionDigits: 6 });
  const select = chart.metrics ? `<label>Metric <select class="copy-btn" id="metric">
    ${metrics.map(m => `<option value="${m.key}">${escape(text(m.label))}</option>`).join('')}
  </select></label>` : '';
  return `<aside class="panel" id="charts-rail">
  <div class="panel-head"><strong>${escape(text(chart.title))}</strong></div>
  <div class="chips">${select}
    <label>Sort <select class="copy-btn" id="sortBy"><option value="value">Value</option>
    <option value="name">Name</option><option value="category">Category</option></select></label>
  </div>
  <p class="chart-title">${escape(chart.subtitle ?? '')}</p>
  <div class="rank" id="rank">
  ${items.map(item => {
    const { id, label, category } = item;
    if (!rows.has(id)) throw Error('Each bar needs a matching row id');
    const series = metrics.map(({ key, suffix = '' }) => {
      const value = item[key] ?? rows.get(id)[key];
      if (!Number.isFinite(value) || value < 0) throw Error('Expected nonnegative bar metric ' + key);
      const display = key === 'value' && item.displayValue != null ? item.displayValue :
        format.format(value) + suffix;
      return { value, display };
    });
    const group = escape(category ?? rows.get(id).category ?? '');
    const name = escape(text(label));
    return `<div class="rank-row" data-series="${escape(JSON.stringify(series))}" data-id="${id}" data-name="${name}" data-category="${group}">
      <div class="pos"></div>
      <button class="name copy-btn" aria-label="Go to ${name}">${name}</button>
      <div class="bar-bg"><div class="bar-fill"></div></div>
      <div class="val"></div>
      <div class="delta">${group}</div>
    </div>`;
  }).join('\n')}
  </div>
</aside>`;
}

build('dashboard', (spec, { name, title, image }) => {
  const rows = indexed(list(spec.rows, 'rows'), 'row id');
  const columns = list(spec.columns, 'columns');
  indexed(columns, 'column key', 'key');
  const categories = new Map((spec.categories ?? []).map(c => typeof c === 'string'
    ? [text(c), c] : [text(c.id), text(c.label)]));
  for (const { category } of rows.values()) if (category && !categories.has(category)) categories.set(text(category), category);
  const classes = c => [
    c.align === 'right' ? 'num' : c.align === 'center' ? 'center' : '',
    c.isMono ? 'reg-cell' : '',
  ].join(' ').trim();
  const headers = columns.map(c => {
    const label = escape(text(c.label));
    const sortable = c.sortable !== false;
    const content = sortable ? `<button class="copy-btn">${label}</button>` : label;
    return `<th scope="col" class="${classes(c)}"${sortable ? ' aria-sort="none"' : ''}>${content}</th>`;
  });
  const body = spec.rows.map(row => {
    const cells = columns.map(c => {
      const value = Object.hasOwn(row, c.key) ? row[c.key] ?? '' : '';
      const url = c.isLink && (/^https?:\/\//i.test(value) ? value : row.url);
      const content = url ? link(url, value && value !== url ? value : new URL(url).hostname + ' ↗', true)
        : `<span data-field>${escape(value)}</span>`;
      return `<td class="${classes(c)}">${content}</td>`;
    });
    return `<tr data-id="${row.id}" data-category="${escape(row.category ?? '')}">
      ${cells.join('\n      ')}
      <td><button class="star-btn" aria-pressed="${row.starred === true}" aria-label="Bookmark ${row.id}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><polygon points="12,2 15.09,8.26 22,9.27 17,14.14 18.18,21.02 12,17.77 5.82,21.02 7,14.14 2,9.27 8.91,8.26"/></svg>
      </button></td>
      <td><textarea class="note-textarea" aria-label="Note for ${row.id}" rows="1">${escape(row.note ?? '')}</textarea></td>
    </tr>`;
  });
  const bar = scaffold('02-bar', true);
  const checklist = scaffold('checklist');
  const header = scaffold('comparison').header;
  return {
    css: [header, bar.theme, bar.rank, bar.narrow, checklist.star, checklist.note].join('\n'),
    body: `<a class="skip-link" href="#main-content">Skip to main content</a>
<main class="shell" id="main-content">
  <header class="page-header">
    <div class="eyebrow">${spec.date}</div><h1>${title}</h1>
    <p class="tldr">${escape(spec.subtitle ?? spec.description ?? '')}</p>
    ${image}
  </header>
  <div class="control-bar">
    <div class="search-wrap">
      <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <circle cx="6.5" cy="6.5" r="5"/><line x1="10.5" y1="10.5" x2="14" y2="14"/>
      </svg>
      <input id="search" type="search" placeholder="Find a record" aria-label="Search records">
      <button id="clear-search" aria-label="Clear search">×</button>
    </div>
    <div class="chips" role="group" aria-label="Categories">
      ${[...categories].map(([id, label]) => `<button class="chip-label" data-filter="${escape(id)}" aria-pressed="false">${escape(label)}</button>`).join('\n')}
      <button id="clear-chips">× clear</button>
    </div>
    ${spec.barChart ? '<button class="copy-btn" id="inspector-toggle" type="button" aria-controls="charts-rail" aria-expanded="true" aria-pressed="false">Hide sidebar</button>' : ''}
    <button class="copy-btn" id="theme-toggle" aria-label="Theme">Theme</button>
    <button class="copy-btn" id="copy">Copy as prompt</button><span role="status" id="status"></span>
  </div>
  <textarea id="prompt-fallback" readonly hidden aria-label="Bookmark and note prompt"></textarea>
  <div class="hero">${(spec.kpis ?? []).map(kpi => `<div class="tile">
    <div class="t-label">${escape(text(kpi.label))}</div><div class="t-value">${escape(kpi.value)}</div>
    <div class="t-sub">${escape(kpi.detail ?? '')}</div></div>`).join('\n')}</div>
  <div class="${spec.barChart ? 'dash-grid' : ''}">
    <section class="panel" aria-label="Records">
      <div class="panel-head"><strong id="row-count" role="status"></strong></div>
      <div class="table-wrap" role="region" tabindex="0" aria-label="Scrollable records">
        <table><thead><tr>${headers.join('')}<th scope="col">Save</th><th scope="col">Note</th></tr></thead>
          <tbody>${body.join('\n')}</tbody></table>
      </div>
      <p id="no-results">No matches</p>
    </section>
    ${chartMarkup(spec.barChart, rows)}
  </div>
  <footer><span>${name}</span><span>${escape(spec.footerNote ?? '')}</span><span>${spec.date}</span></footer>
</main>`,
    script: [shared('search'), shared('escape-rx'), bindPrompt, `(${dashboard})();`, shared('sidebar')].join('\n'),
  };
});
