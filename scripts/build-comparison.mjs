#!/usr/bin/env node
import { bindPrompt, build, escape, indexed, json, list, scaffold, text } from './lib/build-shape.mjs';

function comparison() {
  function refresh() {
    recompute();
    const totals = document.querySelectorAll('.agg-val .num');
    document.querySelectorAll('.donut-val').forEach((score, i) => {
      score.textContent = totals[i].textContent;
    });
  }
  const byId = id => document.getElementById(id);
  const scroller = document.querySelector('.table-scroll');
  const hint = byId('scroll-hint');
  // Changing the hint also changes the scroller's height. Write on the next frame.
  new ResizeObserver(() => requestAnimationFrame(() => {
    hint.style.display = scroller.scrollWidth > scroller.clientWidth ? 'block' : 'none';
  })).observe(scroller);
  const invalidate = bindPrompt(byId('copy'), byId('prompt-output'), byId('status'),
    'revise the verdict using these weights and results. Preserve the raw scores.',
    () => ({
      weights: Object.fromEntries(criteria.map(c => [c.id, c.weight])),
      winner: byId('recName').textContent,
      results: [...document.querySelectorAll('.agg-val')].map((td, i) => ({
        id: options[i].id, label: items[i], score: td.querySelector('.num').textContent,
        rank: td.querySelector('.rank').textContent,
      })),
    }));
  const updates = criteria.map((c, i) => {
    const row = byId('tbody').rows[i];
    const number = row.querySelector('.weight-input');
    const slider = row.querySelector('[type=range]');
    const [less, more] = row.querySelectorAll('button');
    const scores = normalize(c);
    const best = Math.max(...scores);
    row.querySelectorAll('.cell').forEach((cell, j) => {
      cell.querySelector('.val').textContent = formatRaw(c.raw[j], c.unit);
      const fill = cell.querySelector('.bar-fill');
      fill.style.width = (scores[j] * 10) + '%';
      fill.style.background = scoreColor(scores[j]);
    });
    function update(weight, editing = false) {
      invalidate();
      c.weight = weight;
      if (!editing) number.value = weight;
      slider.value = weight;
      less.disabled = weight === 0;
      more.disabled = weight === 5;
      row.querySelectorAll('.cell').forEach((cell, j) =>
        cell.classList.toggle('winner', weight > 0 && scores[j] === best));
    }
    for (const input of [number, slider]) input.addEventListener('input', () => {
      if (!input.validity.valid || !Number.isFinite(input.valueAsNumber)) return invalidate();
      update(input.valueAsNumber, input === number);
      refresh();
    });
    number.addEventListener('change', () => { number.value = c.weight; });
    for (const button of [less, more]) button.addEventListener('click', () => {
      update(Math.min(5, Math.max(0, c.weight + (button === less ? -0.5 : 0.5))));
      refresh();
    });
    const original = c.weight;
    update(original);
    return () => update(original);
  });
  byId('reset').addEventListener('click', () => {
    updates.forEach(reset => reset());
    refresh();
  });
  refresh();
}

build('comparison', (spec, { name, title, image }) => {
  const options = list(spec.options, 'options').map(option => typeof option === 'string'
    ? { id: option, label: option } : { id: option.id, label: text(option.label ?? option.name) });
  if (options.length < 2 || new Set(options.map(o => text(o.id))).size !== options.length)
    throw Error('Provide at least two distinct options');
  const criteria = list(spec.criteria, 'criteria').map((c, i) => {
    const id = text(c.id);
    const label = text(c.label ?? c.name);
    const dir = c.direction ?? 'higher';
    const weight = c.weight ?? 1;
    if (!['higher', 'lower'].includes(dir) || !Number.isFinite(weight) || weight < 0 || weight > 5 ||
        !Number.isInteger(weight * 2)) throw Error('Expected higher/lower direction and weight 0–5 in half steps');
    const scores = c.scores ?? (Array.isArray(spec.scores) ? spec.scores[i] : spec.scores?.[id]);
    const raw = options.map((o, j) => Array.isArray(scores) ? scores[j] : scores?.[o.id]);
    if (!raw.every(Number.isFinite)) throw Error('Missing or invalid scores for ' + id);
    return { id, label, weight, dir, raw, unit: c.unit ?? '' };
  });
  indexed(criteria, 'criterion id');
  const matrix = scaffold('07-table-comparison', true);
  const theme = scaffold('02-bar', true).theme;
  const heroCss = image
    ? `.svg-bar { display: block; max-width: 100%; height: auto; margin: 0 auto 1.25rem; border: 1px solid var(--rule); border-radius: 4px; box-sizing: border-box; }
.hero-art { margin: 0 auto 1.25rem; max-width: 100%; box-sizing: border-box; }
.hero-art .svg-bar { margin-bottom: 0; }`
    : '';
  return {
    css: [theme, matrix.matrix, heroCss].filter(Boolean).join('\n'),
    body: `<a class="skip-link" href="#main-content">Skip to main content</a>
<div class="sticky-header"><div class="sticky-header-inner">
  <span class="artifact-title">Weighted comparison</span>
  <div class="controls-row">
    <button class="btn" id="theme-toggle" aria-label="Theme">Theme</button>
    <button class="btn" id="reset">Reset weights</button>
    <button class="btn btn-accent" id="copy">Copy as prompt</button><span role="status" id="status"></span>
  </div>
</div></div>
<main class="page-wrap" id="main-content">
  <header class="page-header">
    <div class="eyebrow">${spec.date}</div><h1>${title}</h1>
    <p class="tldr">${escape(spec.subtitle ?? '')}</p>
  </header>
  ${image}
  <div class="winner-banner">Current result
    <span id="recName" class="winner-name" aria-live="polite"></span>
  </div>
  <div class="donut-wrap" aria-label="Weighted scores out of 100">
    ${options.map(o => `<div class="donut-item"><span class="donut-label">${escape(o.label)}</span>
      <span class="donut-val"></span></div>`).join('')}
  </div>
  <textarea id="prompt-output" readonly aria-label="Comparison prompt"></textarea>
  <div class="table-scroll" role="region" tabindex="0" aria-label="Weighted scores">
    <p class="criterion-note" id="scroll-hint">Scroll across the table to compare each option.</p>
    <table id="comparison-table">
      <thead><tr><th class="weight-col" scope="col">Weight</th><th class="crit-col" scope="col">Criterion</th>
        ${options.map(o => `<th scope="col">${escape(o.label)}</th>`).join('')}</tr></thead>
      <tbody id="tbody">
      ${criteria.map(c => {
        const label = escape(c.label);
        return `<tr data-id="${c.id}">
          <td class="col-weight">
            <div class="weight-stepper">
              <button class="step-btn" aria-label="Decrease weight for ${label}">−</button>
              <input class="weight-input" type="number" min="0" max="5" step="0.5" value="${c.weight}" aria-label="Weight for ${label}">
              <button class="step-btn" aria-label="Increase weight for ${label}">+</button>
            </div>
            <input type="range" min="0" max="5" step="0.5" value="${c.weight}" aria-label="Adjust weight for ${label}">
          </td>
          <th scope="row" class="crit-name">${label}<span class="dir">${c.dir === 'higher' ? '↑' : '↓'} better</span></th>
          ${options.map(() => `<td class="cell"><span class="star" aria-label="Best">★</span><span class="val"></span>
            <span class="bar"><span class="bar-fill"></span></span></td>`).join('')}
        </tr>`;
      }).join('\n')}
      </tbody>
      <tfoot><tr><td class="agg-label" colspan="2">Weighted score / 100</td>
        ${options.map((_, i) => `<td class="agg-val" data-item="${i}"><span class="num"></span><span class="rank"></span></td>`).join('')}
      </tr></tfoot>
    </table>
    <p class="tldr">Each row scales from worst to best. Equal values score halfway. Set a weight to zero to exclude that row.</p>
    <div class="page-header"><h2>Initial verdict</h2><p>${escape(text(spec.verdict))}</p></div>
  </div>
</main>
<footer class="page-wrap"><div class="page-footer"><span>${name}</span><span>${spec.date}</span></div></footer>`,
    script: `const options = ${json(options)};
const items = options.map(o => o.label);
const criteria = ${json(criteria)};
${matrix.normalize}
${matrix.score}
${bindPrompt}
(${comparison})();`,
  };
});
