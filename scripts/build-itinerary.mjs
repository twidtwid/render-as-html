#!/usr/bin/env node
import { escape, indexed, json, list, text } from './lib/build-shape.mjs';
import { interactive, money, source } from './lib/interactive.mjs';

function itinerary(currency) {
  const format = new Intl.NumberFormat('en-US', {style:'currency',currency}).format;
  const days = [...document.querySelectorAll('.day-block')];
  const tabs = [...document.querySelectorAll('.day-chip')];
  const stops = [...document.querySelectorAll('.stop-card')];
  const snapshot = () => stops.map(card => ({
    id:card.dataset.id, day:card.closest('.day-block').dataset.day,
    title:card.querySelector('h3').textContent, decision:card.dataset.decision,
    note:card.querySelector('.stop-note').value,
  }));
  const invalidate = promptFor('keep the chosen stops and propose replacements for swaps. Preserve the day order and apply all notes.', snapshot);
  function budget() {
    invalidate();
    const totals = days.map(day => {
      const kept = [...day.querySelectorAll('[data-decision="keep"]')];
      const sum = kept.reduce((n, card) => n + Number(card.dataset.cost), 0);
      day.querySelector('.day-meta').textContent = kept.length + ' kept · ' + format(sum);
      return sum;
    });
    const max = Math.max(...totals);
    totals.forEach((value,i) => {
      byId('amount-' + i).textContent = format(value);
      byId('bar-' + i).setAttribute('width', max ? value/max*195 : 0);
    });
    const swaps = stops.filter(s => s.dataset.decision === 'swap').length;
    const spend = format(totals.reduce((a,b) => a+b,0));
    byId('m-spend').textContent = spend;
    byId('summary').textContent = (stops.length-swaps) + ' kept · ' + swaps + ' to swap · ' + spend;
  }
  tabs.forEach((tab,i) => {
    tab.onclick = () => {
      invalidate();
      byId('schedule').setAttribute('aria-labelledby',tab.id);
      tabs.forEach(b => b.setAttribute('aria-selected', b === tab));
      tabs.forEach(b => b.tabIndex = b === tab ? 0 : -1);
      days.forEach(day => day.hidden = !!tab.dataset.day && day.dataset.day !== tab.dataset.day);
    };
    tab.onkeydown = e => {
      const index = {ArrowRight:i+1, ArrowLeft:i-1, Home:0, End:tabs.length-1}[e.key];
      if (index == null) return;
      e.preventDefault();
      const next = tabs[(index + tabs.length) % tabs.length];
      next.focus();
      next.click();
    };
  });
  for (const stop of stops) {
    const badge = stop.querySelector('.status-badge');
    const {cls,shape,label} = STATUS_META[stop.dataset.status];
    badge.classList.add(cls);
    badge.textContent = shape + ' ' + label;
    const choices = stop.querySelectorAll('[data-choice]');
    for (const button of choices) button.onclick = () => {
      stop.dataset.decision = button.dataset.choice;
      choices.forEach(b => b.setAttribute('aria-pressed', b === button));
      budget();
    };
    stop.querySelector('.stop-note').oninput = invalidate;
  }
  tabs[0].click();
  budget();
}

interactive('itinerary', (spec, {header,bar,parts}) => {
  const days = list(spec.days,'days');
  indexed(days,'day id');
  const items = days.flatMap(d => list(d.items,'day items'));
  indexed(items,'stop id');
  const formatter = money(spec.currency);
  const {format} = formatter;
  const currency = formatter.resolvedOptions().currency;
  function card(s) {
    if (!['booked','tentative','backup'].includes(s.status)) throw Error('Invalid booking status');
    if (!Number.isFinite(s.cost) || s.cost < 0) throw Error('Expected a nonnegative stop cost');
    const title = escape(text(s.title));
    const leg = s.transit;
    return `<article class="stop-card" data-id="${s.id}" data-cost="${s.cost}" data-status="${s.status}" data-decision="keep">
      <div class="stop-top"><div class="stop-time-wrap"><span class="stop-time">${escape(text(s.time))}</span>
        <span class="status-badge"></span></div><span class="stop-cost">${format(s.cost)}</span></div>
      <h3 class="stop-title">${source(s) || title}</h3>
      <p class="stop-desc">${escape(s.detail ?? '')}</p>
      <div class="stop-actions"><div class="dec-group" role="group" aria-label="Plan for ${title}">
        <button class="dec-btn" data-choice="keep" aria-pressed="true">✓ Keep</button>
        <button class="dec-btn" data-choice="swap" aria-pressed="false">⇄ Swap</button></div>
        <input class="stop-note" type="text" placeholder="Timing or replacement" aria-label="Note for ${title}" value="${escape(s.note ?? '')}">
      </div></article>
      ${leg == null ? '' : `<div class="transit-leg"><span class="transit-mode">${escape(text(leg.mode))}</span>
        <span class="transit-time">${escape(text(leg.duration))}</span>${escape(leg.detail ?? '')}</div>`}`;
  }
  return {
    body:`${header('Itinerary')}
      <section class="chart-panel"><div class="panel-head">
        <h2 class="panel-title">Kept stops · <span id="m-spend"></span></h2>
        <span class="panel-note">Swaps leave the budget until you choose a replacement.</span></div>
        <div class="chart-wrap"><svg id="pacing-svg" role="img" aria-label="Budget by day" viewBox="0 0 380 ${days.length*28}">
          ${days.map((d,i) => `<g transform="translate(0,${i*28})" fill="var(--ink)" font-size="13">
            <text y="18">Day ${i+1}</text><rect x="60" y="6" height="14" rx="3" fill="var(--accent)" id="bar-${i}"/>
            <text x="378" y="18" text-anchor="end" id="amount-${i}"></text></g>`).join('')}
        </svg></div></section>
      <div class="controls"><div class="filter-row" role="tablist" aria-label="Filter by day">
        <button class="chip day-chip" data-day="" role="tab" aria-controls="schedule" id="all-days">All days</button>
        ${days.map((d,i) => `<button class="chip day-chip" role="tab" data-day="${d.id}" id="tab-${d.id}"
          aria-controls="schedule">Day ${i+1} · ${escape(text(d.title))}</button>`).join('')}
      </div></div><div id="schedule" role="tabpanel">
      ${days.map((d,i) => `<section class="day-block" data-day="${d.id}">
        <div class="day-header"><h2><span class="day-kicker">Day ${i+1} · ${escape(d.date ?? '')}</span>${escape(d.title)}</h2>
          <span class="day-meta"></span></div><div class="stop-list">${d.items.map(card).join('')}</div>
      </section>`).join('')}</div>${bar}`,
    script:`${parts.booking}
(${itinerary})(${json(currency)});`,
  };
});
