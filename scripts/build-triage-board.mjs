#!/usr/bin/env node
import { build, escape as esc, indexed, list, text } from './lib/build-shape.mjs';
import { report, search } from './lib/interactive-report.mjs';

build('triage-board', (spec, ctx) => {
  const columns = indexed(list(spec.columns, 'columns'), 'column');
  if (columns.size < 3 || columns.size > 5) throw Error('Expected 3–5 columns');
  const cards = indexed(list(spec.cards, 'cards'), 'card');
  const budget = spec.budget;
  if (budget !== undefined && (!budget || !columns.has(budget.column) || !Number.isFinite(budget.limit) || budget.limit <= 0))
    throw Error('Budget needs a column and positive limit');
  const groups = new Map([...columns.keys()].map(id => [id, []]));
  for (const { id, title, body, column, cost = 1, note = '' } of cards.values()) {
    if (!groups.has(column) || !Number.isFinite(cost) || cost < 0) throw Error('Invalid card column or cost');
    groups.get(column).push(`<article class="card" draggable="true" data-id="${id}" data-cost="${cost}">
      <h3 class="card-title" data-search>${esc(text(title))}</h3>
      <p class="card-rationale" data-search>${esc(body ?? '')}</p>
      ${budget ? `<div class="card-meta">Cost ${cost}</div>` : ''}
      <label class="card-move-wrap">Move to<select class="card-move-select">
        ${[...columns.values()].map(col => `<option value="${col.id}"${column === col.id ? ' selected' : ''}>${esc(text(col.title))}</option>`).join('')}
      </select></label>
      <label>Notes<textarea rows="2">${esc(note)}</textarea></label></article>`);
  }
  const meter = budget ? `<label>${esc(columns.get(budget.column).title)} budget
    <meter data-budget="${budget.column}" max="${budget.limit}"></meter> <output id="spent"></output></label>` : '';
  const board = [...columns.values()].map(col => `<section class="col" data-col="${col.id}">
    <div class="col-header"><h2 class="col-title">${esc(col.title)}</h2><output class="col-count"></output></div>
    <div class="col-body">${groups.get(col.id).join('')}</div></section>`).join('');
  return report(spec, ctx, {
    layout: (head, foot) => `<main id="main" class="board-outer" data-report>${head}${search('Filter cards')}
      <div class="report-tools"><button id="undo" disabled>Undo</button><button id="reset">Reset</button>${meter}</div>
      <div class="board" data-columns="${columns.size}">${board}</div>${foot}</main>`,
    instruction: 'revise the plan using the card assignments and notes.',
    start: function ({ one, all, invalidate, filterRows }) {
      const cards = all('.card');
      const columns = new Map(all('.col').map(el => [el.dataset.col, el.querySelector('.col-body')]));
      const meter = one('meter');
      const undo = one('#undo');
      const history = [];
      function update() {
        invalidate();
        undo.disabled = !history.length;
        for (const [id, body] of columns) {
          const items = [...body.children];
          body.parentNode.querySelector('output').textContent = items.length;
          if (id === meter?.dataset.budget) {
            const sum = items.reduce((s, el) => s + Number(el.dataset.cost), 0);
            meter.value = sum;
            one('#spent').textContent = Number(sum.toFixed(6)) + ' / ' + meter.max +
              (sum > meter.max + 1e-9 ? ' over budget' : '');
          }
        }
      }
      const filter = filterRows(cards, update);
      const note = card => card.querySelector('textarea');
      const column = card => card.closest('.col').dataset.col;
      const byId = new Map(cards.map(card => [card.dataset.id, card]));
      const snapshot = () => all('.card').map(card => ({
        id: card.dataset.id, column: column(card), note: note(card).value,
      }));
      const initial = snapshot();
      function restore(state) {
        state.forEach(item => {
          const card = byId.get(item.id);
          columns.get(item.column).append(card);
          card.querySelector('select').value = item.column;
          note(card).value = item.note;
        });
        update();
      }
      function move(card, id) {
        if (column(card) === id) return;
        history.push(snapshot());
        columns.get(id).append(card);
        const select = card.querySelector('select');
        select.value = id;
        update();
        select.focus();
      }
      undo.onclick = () => restore(history.pop());
      one('#reset').onclick = () => {
        history.push(snapshot());
        one('#clear').click();
        restore(initial);
      };
      let dragging;
      for (const card of cards) {
        card.querySelector('select').onchange = e => move(card, e.target.value);
        // Group a focus session into one undo, regardless of keystroke count.
        let before;
        note(card).onfocus = () => { before = snapshot(); };
        note(card).oninput = () => {
          if (before) history.push(before);
          before = null;
          update();
        };
        card.ondragstart = e => {
          dragging = card;
          e.dataTransfer.setData('text/plain', card.dataset.id);
        };
        card.ondragend = () => {
          dragging = null;
          for (const body of columns.values()) body.classList.remove('drag-over');
        };
      }
      for (const [id, body] of columns) {
        body.ondragover = e => {
          if (!dragging) return;
          e.preventDefault();
          body.classList.add('drag-over');
        };
        body.ondragleave = () => body.classList.remove('drag-over');
        body.ondrop = e => {
          if (!dragging) return;
          e.preventDefault();
          body.classList.remove('drag-over');
          move(dragging, id);
          dragging = null;
        };
      }
      return () => ({ ...filter(), cards: snapshot() });
    },
  });
});
