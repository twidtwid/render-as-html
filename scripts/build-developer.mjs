#!/usr/bin/env node
import { build, escape as esc, list, shared, text } from './lib/build-shape.mjs';
import { filters, report } from './lib/interactive-report.mjs';

build('developer', (spec, ctx) => {
  const severity = new Set();
  const findings = [];
  const rail = [];
  const files = list(spec.files, 'files').map((file, i) => {
    const path = esc(text(file.path));
    rail.push(`<a class="rail-file" href="#file-${i}">${path}</a>`);
    const rows = list(file.lines, 'lines').map(({ number, type = 'ctx', code, finding }, j) => {
      const id = `line-${i}-${j}`;
      if (!['add', 'del', 'ctx'].includes(type) || !Number.isSafeInteger(number) || number < 1)
        throw Error('Expected a positive line number and add, del or ctx');
      const sign = { add: '+', del: '−', ctx: ' ' }[type];
      const row = `<tr class="${type}" id="${id}" tabindex="-1">
        <td class="ln">${number}</td><td class="code-cell"><span class="diff-sign">${sign}</span>${esc(code)}</td></tr>`;
      if (!finding) return row;
      const { severity: level, title, body } = finding;
      if (!['critical', 'warning', 'nit'].includes(level)) throw Error('Unknown finding severity');
      severity.add(level);
      const badge = `<span class="sev-pill ${level}">${level}</span>`;
      findings.push(`<article class="finding-card ${level}" data-kind="${level}">
        <div class="finding-head">${badge}<h3 class="finding-title">${esc(text(title))}</h3></div>
        <div class="finding-body"><p>${esc(text(body))}</p>
        <a href="#${id}">${path} · line ${number}</a></div></article>`);
      return row + `<tr class="annotation" data-kind="${level}"><td colspan="2">
        <div class="annotation-bubble">${badge} ${esc(title)}</div></td></tr>`;
    });
    return `<section><h2 class="section-anchor" id="file-${i}" tabindex="-1">${path}</h2>
      <div class="diff-block"><div class="diff-scroll"><table class="diff-table" aria-label="${path}">
        <tbody>${rows.join('')}</tbody></table></div></div></section>`;
  });
  if (!findings.length) throw Error('Expected at least one annotated line');
  return report(spec, ctx, {
    layout: (head, foot) => `<div class="shell" data-report>
      <nav class="rail" aria-label="Files"><h2 class="rail-head">Files</h2>${rail.join('')}</nav>
      <main class="main" id="main">${head}${filters(severity).replace('</div>', '<button id="inspector-toggle" type="button" aria-controls="findings-rail" aria-expanded="true" aria-pressed="false">Hide sidebar</button></div>')}
        <div class="review-layout"><div>${files.join('')}</div><section class="findings-section" id="findings-rail"><h2>Findings</h2>
          <output id="matches"></output><div class="findings-grid">${findings.join('')}</div></section>
          </div>${foot}
      </main></div>`,
    instruction: 'review the selected findings and suggest the smallest safe changes.',
    start: function ({ one, all, jump, filterRows }) {
      const filter = filterRows(all('.finding-card'), level => {
        for (const row of all('.annotation')) row.hidden = level !== 'all' && row.dataset.kind !== level;
        one('[data-hit]')?.removeAttribute('data-hit');
      });
      for (const link of all('.rail-file, .finding-card a')) {
        link.onclick = event => {
          event.preventDefault();
          const target = one(link.hash);
          jump(target);
          const heading = target.closest('section').querySelector('h2');
          for (const item of all('.rail-file')) item.classList.toggle('active', item.hash === '#' + heading.id);
        };
      }
      return () => ({ ...filter(), target: one('[data-hit]')?.id });
    },
    extraScript: shared('sidebar'),
  });
});
