#!/usr/bin/env node
import { build, escape as esc, list, text } from './lib/build-shape.mjs';
import { report, sourceLink } from './lib/interactive-report.mjs';

build('timeline', (spec, ctx) => {
  const tags = new Map();
  const eras = list(spec.eras, 'eras').map((era, index) => {
    const events = list(era.events, 'events').map(event => {
      const date = text(event.date);
      if (!/^\d{4}-\d\d-\d\d$/.test(date) || !Number.isFinite(Date.parse(date)) ||
          new Date(date).toISOString().slice(0, 10) !== date) throw Error('Invalid event date');
      if (event.tags != null && !Array.isArray(event.tags)) throw Error('Expected a tag list');
      const chips = [...new Set(event.tags ?? [])].map(tag => {
        if (!tags.has(text(tag))) tags.set(tag, tags.size);
        return `<span class="tag" data-tag="${tags.get(tag)}">${esc(tag)}</span>`;
      });
      const title = text(event.title);
      return `<article class="event-row">
        <div class="event-date-col"><time datetime="${date}"><span class="event-timestamp">${date.slice(0, 4)}</span>
          <span class="event-date-num">${date.slice(5)}</span></time><span class="event-dot"></span></div>
        <div class="event-card-col"><div class="event-card" tabindex="-1">
          <h3 class="event-title">${event.url ? sourceLink(event.url, title) : esc(title)}</h3>
          <p class="event-body">${esc(event.body ?? '')}</p><div class="event-tags">${chips.join('')}</div>
        </div></div></article>`;
    });
    return `<section class="week-group"><h2 id="era-${index}" tabindex="-1">${esc(text(era.title))}</h2>
      <div class="week-events">${events.join('')}</div></section>`;
  });
  return report(spec, ctx, {
    layout: (head, foot) => `<main id="main" data-report class="page">${head}
      <nav class="report-tools" aria-label="Jump to era">${spec.eras.map((era, i) =>
        `<button data-era="${i}">${esc(era.title)}</button>`).join('')}</nav>
      <nav class="report-tools" aria-label="Jump to tag">${tags.size ? '<button data-topic="all" class="chip" aria-pressed="true">All tags</button>' : ''}${[...tags].map(([tag, i]) =>
        `<button class="chip" aria-pressed="false" data-topic="${i}">#${esc(tag)}</button>`).join('')}</nav>
      <div class="timeline-body" tabindex="-1">${eras.join('')}</div>${foot}</main>`,
    instruction: 'expand the selected point on this timeline.',
    start: function ({ one, all, jump }) {
      let selected = null;
      for (const button of all('[data-era], [data-topic]')) {
        button.onclick = () => {
          const { era, topic } = button.dataset;
          const tag = topic ?? 'all';
          for (const chip of all('[data-topic]')) chip.setAttribute('aria-pressed', chip.dataset.topic === tag);
          for (const row of all('.event-row')) {
            row.hidden = tag !== 'all' && !row.querySelector('[data-tag="' + tag + '"]');
          }
          for (const group of all('.week-group')) group.hidden = !group.querySelector('.event-row:not([hidden])');
          const target = tag === 'all' && era === undefined ? one('.timeline-body')
            : era !== undefined ? one('#era-' + era)
            : one('[data-tag="' + topic + '"]').closest('.event-card');
          selected = topic === 'all' ? null : { jump: button.textContent, target: target.querySelector('h3')?.textContent ?? target.textContent };
          jump(target);
        };
      }
      return () => ({ selected });
    },
  });
});
