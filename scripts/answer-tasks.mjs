// Each action runs against a fresh example. Existing integration tasks are
// credited only when they actually make an assertion on the named page.
export const integrations = ['document', 'checklist', 'deck-review', 'triage-board', 'last30days', 'network-map'];

function parsePromptState(text, filename) {
  if (!text || !text.startsWith('In ' + filename + ',')) return null;
  const lines = text.split('\n');
  const start = lines.indexOf('BEGIN ARTIFACT STATE DATA');
  const end = lines.indexOf('END ARTIFACT STATE DATA');
  if (start < 1 || end !== start + 2) return null;
  try { return JSON.parse(lines[start + 1]); } catch { return null; }
}

export const actions = {
  dashboard({q, all, input, key, win, check}) {
    const search = q('#search');
    win.document.body.focus();
    key(win.document.body, '/');
    check(win.document.activeElement === search, 'slash focuses search');
    input(search, 'network-map');
    const rows = all('#shape-tbody tr').filter(row => row.offsetHeight);
    check(rows.length === 1 && /network-map/i.test(rows[0].textContent) && q('#row-count').textContent === '1 block', 'filtered table and count');
    key(search, 'Escape');
    check(search.value === '' && all('#shape-tbody tr').filter(row => row.offsetHeight).length > 1, 'escape clears search');
  },
  editorial({q, check}) {
    const tally = q('#poke-tally-text').textContent;
    q('.poke-opt[data-v="reject"] input').click();
    check(q('.poke-opt[data-v="reject"] input').checked && q('#poke-tally-text').textContent !== tally, 'record stance');
  },
  async developer({q, check, layout}) {
    q('.copy-btn').click();
    await layout();
    const field = q('#copy-fallback-1');
    check(field.offsetWidth && field.selectionEnd === field.value.length && /:\d+/.test(field.value), 'selected line finding');
  },
  timeline({q, all, input, check}) {
    const last = all('.event-title').at(-1);
    input(q('#search-input'), last.textContent.trim());
    check(q('.event-date-num').offsetHeight && q('.event-title').textContent === last.textContent, 'locate dated event');
  },
  podcast({q,check}) {
    q('#inspector-toggle').click();
    check(!q('.col-inspector').offsetWidth, 'focus briefing');
  },
  async 'podcast-transcript'({q, all, win, layout, check}) {
    const target = all('.chapter-rail a[href^="#"]').at(-1);
    target.click();
    await layout();
    check(win.location.hash === target.hash && q(target.hash).getClientRects().length, 'chapter jump');
  },
  comparison({q, all, input, check, win}) {
    const fields = all('.weight-input');
    fields[0].focus();
    for (const value of ['1','10','2.5']) input(fields[0], value);
    check(win.document.activeElement === fields[0] && fields[0].value === '2.5', 'edit without focus loss');
    function verify(label, count) {
      q('[onclick="copyRecommendation()"]').click();
      const state = parsePromptState(q('#prompt-output').value, 'comparison.html');
      check(q('#winner-name').textContent.startsWith(label) && all('.agg-winner').length === count &&
        state && state.recommended.startsWith(label), 'comparison: ' + label);
    }
    fields.forEach(el => input(el, '0'));
    verify('No active weights', 0);
    input(fields[2], '1');
    verify('Tie:', 3);
    input(fields[0], '1');
    check(all('.agg-winner').length === 1, 'single winner');
    // All options fail the mandatory score in this synthetic counterexample.
    win.eval('CRITERIA.filter(c => c.isMustHave).forEach(c => Object.keys(c.scores).forEach(id => c.scores[id] = 1))');
    if (!q('#must-have-toggle').checked) q('#must-have-toggle').click();
    else win.rerender();
    verify('No eligible options', 0);
  },
  runbook({win, q, check}) {
    for (const n of [1, 2, 1]) {
      win.openStuck();
      const state = parsePromptState(q('#stuck-textarea').value, 'runbook.html');
      check(state && state.currentStep.startsWith('Step ' + n + ':'), 'current step ' + n);
      win.closeStuck();
      q('#cb-1').click();
    }
    for (const id of [2,3,4,5,6,7,9,10]) q('#cb-' + id).click();
    win.openStuck();
    const state = parsePromptState(q('#stuck-textarea').value, 'runbook.html');
    check(state && state.currentStep.startsWith('Step 10:') &&
      ['Step 7', 'Step 8', 'Step 9'].every(s => state.completedSteps.includes(s)), 'displayed numbers after optional step');
  },
  'execution-log'({win, q, check}) {
    const label = q('#progress-label').textContent;
    check(q('#mode').textContent.includes('snapshot') && label.startsWith('2 / 4') &&
      q('#donut').getAttribute('aria-labelledby') === 'progress-label' &&
      win.snapshotText().includes(label) && win.eval('LOGS.every(e => e.at <= RUN.observedAt)'), 'consistent snapshot');
    q('.detail-btn').click();
    check(!q('.detail-row').hidden, 'inspect log event');
  },
  donut({q,check}) {
    const b = q('.legend button');
    b.click();
    check(b.getAttribute('aria-pressed') === 'true' && q('.seg.dim'), 'isolate category');
    q('#clearBtn').click();
    check(b.getAttribute('aria-pressed') === 'false' && !q('.seg.dim'), 'clear category');
  },
  bar({q, input, check}) {
    input(q('#sortBy'), 'delta', 'change');
    check(q('.rank-row .name').textContent === 'registry.npmjs.org' && q('.alt .val').textContent === '8.4 GB', 'sort without changing magnitude emphasis');
  },
  sparkline({q, win, key, check}) {
    const el = q('.spark');
    el.focus();
    for (const [k, attr] of [['Home','min'],['End','max']]) {
      key(el, k);
      check(el.getAttribute('aria-valuenow') === el.getAttribute('aria-value' + attr), 'reading ' + k);
      el.dispatchEvent(new win.PointerEvent('pointerdown', { pointerType:'touch', clientX:el.getBoundingClientRect()[k === 'Home' ? 'right':'left'] }));
      check(el.getAttribute('aria-valuenow') !== el.getAttribute('aria-value' + attr), 'touch opposite end');
    }
  },
  'stacked-bar'({q,check}) {
    const total = () => q('.tile-meta').textContent;
    check(total().includes('16,277') && q('#xAxis span').textContent === '7', 'series total and UTC day');
    q('#chips button').click();
    check(!total().includes('16,277'), 'exclude hidden series');
    q('#chips button').click();
    check(total().includes('16,277'), 'restore series');
  },
  topology({q,key,check}) {
    const node = q('.node');
    node.focus();
    key(node, 'Enter');
    check(node.classList.contains('focused') && q('#clearFocus'), 'inspect node');
    key(node, ' ');
    check(!node.classList.contains('focused'), 'clear focus');
  },
  'dense-ops-table'({q, input, check}) {
    q('th[data-col=latency] button').click();
    check(q('th[aria-sort=ascending]') && q('tbody tr').textContent.includes('12'), 'sort latency');
    for (const [query, expected] of [['zzz','No latency readings'],['postgres','median 14 ms'],['http','median 20 ms'],['198.51.100.4','median 18 ms']]) {
      input(q('#search'), query);
      check(q('tfoot .right').textContent === expected, 'median ' + query, q('tfoot .right').textContent, expected);
    }
  },
  'comparison-matrix'({q, all, input, check}) {
    const fields = all('.weight-input');
    fields.forEach(el => input(el,'0'));
    check(!q('.winner') && all('.rank').every(r => r.textContent === 'Unranked'), 'undefined rank');
    input(fields[0],'1.5');
    check(all('.agg-val.winner').length === 2 && q('#recName').textContent.startsWith('Tie:'), 'equal scores');
    input(fields[1],'2');
    check(q('#recName').textContent === 'Qdrant', 'single leader');
  },
  async 'annotated-diff'({q,check,layout}) {
    const line = q('.ln[role=button]');
    const n = line.textContent;
    line.click();
    await layout();
    check(line.textContent === n && q('#line-ref').value.endsWith(':' + n.trim()) && q('#line-ref').offsetWidth, 'blocked line copy');
    q('.anno button').click();
    await layout();
    const state = parsePromptState(q('.anno textarea.show')?.value, '08-diff.html');
    check(!q('.anno .copied') && state && typeof state.line === 'string' && state.line.length > 0, 'blocked finding copy');
  },
  'log-stream'({q, win, input, check}) {
    win.eval('events[0].payload = {message:"<b>literal</b>", count:2}; render()');
    const row = q('.log-row');
    check(!row.querySelector('.payload b') && row.querySelector('.payload .s')?.textContent.includes('<b>') &&
      row.querySelector('.payload .n')?.textContent === '2', 'literal payload and syntax colors');
    row.click();
    win.pushTail();
    const retained = () => q('.log-row.expanded')?.dataset.id === row.dataset.id;
    check(retained(), 'open payload after append');
    input(q('#search'), 'zzzz');
    input(q('#search'), '');
    check(retained(), 'open payload after filter');
  },
  scatter({q, win, key, check}) {
    const point = q('.pt');
    point.dispatchEvent(new win.MouseEvent('click'));
    check(point.getAttribute('aria-pressed') === 'true' && q('#readout').textContent.includes('/Mtok'), 'pin point');
    key(point,'Escape');
    check(!q('.pt.active') && q('#readout').textContent === 'No selection', 'clear point');
  },
};

export function registry(shapes, primitives) {
  const entries = [...shapes, ...primitives, ...['checklist','podcast-transcript'].map(id => ({id, example:'examples/' + id + '.html'}))];
  const tasks = [...integrations, ...Object.keys(actions)];
  for (const id of tasks) if (!entries.some(row => row.id === id)) throw Error('Stale task: ' + id);
  for (const {id} of entries) if (tasks.filter(name => name === id).length !== 1) throw Error('Expected one task: ' + id);
  return Object.fromEntries(entries.map(row => [row.id, row.example]));
}
