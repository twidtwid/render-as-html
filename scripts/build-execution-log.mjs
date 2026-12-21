#!/usr/bin/env node
import { build, escape as esc, list, text } from './lib/build-shape.mjs';
import { filters, report, search } from './lib/interactive-report.mjs';

build('execution-log', (spec, ctx) => {
  const stages = list(spec.phases, 'phases');
  const phases = stages.map(({ title, status }, i) => {
    if (!['done', 'running', 'pending', 'warn', 'error'].includes(status)) throw Error('Invalid phase status');
    return `<article class="phase"><div class="phase-id">Phase ${i + 1}</div>
      <h2>${esc(text(title))}</h2><span class="state ${status}">${status}</span></article>`;
  });
  const done = stages.filter(stage => stage.status === 'done').length;
  const levels = new Map([['info', 'INFO'], ['warn', 'WARN'], ['error', 'FAIL'], ['ok', 'PASS']]);
  const events = list(spec.events, 'events');
  const rows = events.map(({ time, level, message }) => {
    if (!levels.has(level)) throw Error('Invalid event level');
    return `<tr data-kind="${level}"><td class="time" data-search>${esc(text(time))}</td>
      <td><span class="pill ${levels.get(level)}">${level}</span></td>
      <td class="message" data-search>${esc(text(message))}</td></tr>`;
  });
  const counts = [...levels.keys()].map(level =>
    `${events.filter(e => e.level === level).length} ${level}`);
  return report(spec, ctx, {
    layout: (head, foot) => `<main class="shell" id="main" data-report>${head}
      <section class="summary" aria-label="Phase progress"><div class="phases">${phases.join('')}</div>
        <div class="progress"><progress aria-label="Completed phases" value="${done}" max="${stages.length}"></progress>
        <span>${done} of ${stages.length} complete</span></div></section>
      <h2>Events</h2><div class="report-meta">${counts.join(' · ')}</div>
      ${filters(levels.keys())}${search('Search timestamps and messages')}
      <div class="table-wrap"><table><thead><tr><th>Time</th><th>Level</th><th>Message</th></tr></thead>
      <tbody>${rows.join('')}</tbody></table></div>${foot}</main>`,
    instruction: 'explain the visible events and recommend next steps.',
    start: function ({ all, filterRows }) {
      return filterRows(all('tbody tr'));
    },
  });
});
