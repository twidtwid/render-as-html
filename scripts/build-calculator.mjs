#!/usr/bin/env node
import { escape, indexed, json, list, text } from './lib/build-shape.mjs';
import { interactive, money } from './lib/interactive.mjs';

function calculator(inputs, rows, presets, currency) {
  const format = new Intl.NumberFormat('en-US', {style:'currency',currency}).format;
  const controls = [...document.querySelectorAll('.parameter')];
  const buttons = [...document.querySelectorAll('[data-scenario]')];
  const ranges = controls.map(c => c.querySelector('[type=range]'));
  const numbers = controls.map(c => c.querySelector('[type=number]'));
  const initial = inputs.map(c => c.value);
  const calculate = values => rows.map(row => row.factors.reduce((n, i) => n * values[i], row.weight));
  const sum = costs => costs.reduce((a,b) => a+b, 0);
  const base = calculate(initial);
  let snapshot;
  const invalidate = promptFor('apply the selected assumptions and recalculate the totals. Preserve all rates.', () => snapshot);
  function render() {
    invalidate();
    const values = ranges.map(el => el.valueAsNumber);
    const costs = calculate(values), total = sum(costs), max = Math.max(...costs);
    const active = presets.findIndex(p => p.values.every((v,i) => v === values[i]));
    buttons.forEach((b,i) => b.setAttribute('aria-pressed', i === active));
    const scenario = presets[active]?.label ?? (values.every((v,i) => v === initial[i]) ? 'Base' : 'Custom');
    byId('scenario').textContent = scenario;
    byId('total').textContent = format(total);
    byId('delta').textContent = format(total - sum(base));
    byId('largest').textContent = format(max);
    byId('leader').textContent = max ? rows[costs.indexOf(max)].label : '—';
    chart.replaceChildren();
    const breakdown = rows.map(({id,label},i) => {
      const share = total ? costs[i] / total : 0;
      const cells = byId('breakdown').rows[i].cells;
      cells[1].textContent = format(base[i]);
      cells[2].textContent = format(costs[i]);
      cells[3].textContent = Math.round(share * 100) + '%';
      const y = i * 44;
      mark('text', {x:0,y:y+16}, label.length > 27 ? label.slice(0,26) + '…' : label);
      mark('text', {class:'value',x:418,y:y+16,'text-anchor':'end'}, format(costs[i]));
      mark('rect', {class:'step',x:0,y:y+23,height:12,width:max ? costs[i]/max*420 : 0,rx:2});
      return {id,label,value:costs[i]};
    });
    snapshot = {scenario, inputs:inputs.map(({id,label},i) => ({id,label,value:values[i]})), breakdown,total,currency};
  }
  function apply(values) {
    values.forEach((value,i) => { ranges[i].value = numbers[i].value = value; });
    render();
  }
  numbers.forEach((number,i) => {
    const range = ranges[i];
    range.oninput = () => { number.value = range.value; render(); };
    number.oninput = () => {
      if (!number.validity.valid || !Number.isFinite(number.valueAsNumber)) return invalidate();
      range.value = number.value;
      render();
    };
    number.onblur = () => { number.value = range.value; };
  });
  buttons.forEach((b,i) => b.onclick = () => apply(presets[i].values));
  byId('reset').onclick = () => apply(initial);
  apply(initial);
}

function valid({min,max,step}, value) {
  const ticks = (value - min) / step;
  return Number.isFinite(value) && value >= min && value <= max &&
    Math.abs(ticks - Math.round(ticks)) < 1e-7;
}

interactive('calculator', (spec, {title,subtitle,image,parts,theme,copy,fallback}) => {
  const currency = money(spec.currency).resolvedOptions().currency;
  const inputs = list(spec.inputs,'inputs').map(({id,label,min=0,max,step=1,value}) => {
    const input = {id,label:text(label),min,max,step,value};
    if (![min,max,step].every(Number.isFinite) || min < 0 || step <= 0 || max < min + step ||
        !valid(input,value) || !valid(input,max)) throw Error('Invalid input range, step or value');
    return input;
  });
  const ids = indexed(inputs,'input id');
  const rows = list(spec.breakdown,'breakdown').map(({id,label,weight=1,factors}) => {
    if (!Number.isFinite(weight) || weight < 0 || !Array.isArray(factors) || factors.some(k => !ids.has(k)))
      throw Error('Expected a nonnegative weight and known factor IDs');
    return {id,label:text(label),weight,factors:factors.map(k => inputs.indexOf(ids.get(k)))};
  });
  indexed(rows,'breakdown id');
  if (inputs.some((_,i) => !rows.some(row => row.weight && row.factors.includes(i))))
    throw Error('Each input needs a weighted breakdown term');
  const ceiling = rows.reduce((sum,row) => sum + row.factors.reduce((n,i) => n * inputs[i].max,row.weight),0);
  if (!Number.isFinite(ceiling)) throw Error('Formula exceeds numeric range');
  const presets = (spec.presets ?? []).map(({label,values}) => {
    if (!values || Array.isArray(values) || typeof values !== 'object' ||
        Object.entries(values).some(([k,v]) => !ids.has(k) || !valid(ids.get(k),v)))
      throw Error('Invalid scenario values');
    return {label:text(label),values:inputs.map(c => Object.hasOwn(values,c.id) ? values[c.id] : c.value)};
  });
  if (new Set(presets.map(p => p.label)).size !== presets.length ||
      new Set(presets.map(p => json(p.values))).size !== presets.length)
    throw Error('Expected distinct scenario names and values');
  return {
    body:`<div class="wrap"><header class="row"><div class="brand">Scenario calculator</div>
      <div class="actions">${theme}${copy}</div></header>${fallback}
      <main id="main"><div class="row intro"><div><h1>${title}</h1><p>${subtitle}</p></div>${image}
        <div class="actions presets">${presets.map((p,i) => `<button data-scenario="${i}">${escape(p.label)}</button>`).join('')}</div>
      </div><dl class="kpis" aria-live="polite">
        <div><dt>Total</dt><dd id="total"></dd></div><div><dt>Change from base</dt><dd id="delta"></dd></div>
        <div><dt>Largest expense</dt><dd id="largest"></dd><small id="leader"></small></div>
        <div><dt>Scenario</dt><dd id="scenario"></dd></div></dl>
      <div class="columns"><section class="panel">
        <div class="row"><h2>Assumptions</h2><button id="reset">Reset to base</button></div>
        <div id="parameters">${inputs.map((c,i) => {
          const label = escape(c.label), attrs = `min="${c.min}" max="${c.max}" step="${c.step}" value="${c.value}"`;
          return `<div class="parameter"><label for="range-${i}">${label}</label>
            <input id="range-${i}" type="range" ${attrs}>
            <input type="number" required ${attrs} aria-label="${label} (exact value)"></div>`;
        }).join('')}</div></section>
        <section class="result"><h2>Cost breakdown · ${currency}</h2>
          <svg id="waterfall" viewBox="0 0 420 ${44 * rows.length}" role="img" aria-label="Costs by category, detailed in the table"></svg>
          <table><thead><tr><th>Expense</th><th>Base</th><th>Current</th><th>Share</th></tr></thead>
          <tbody id="breakdown">${rows.map(r => `<tr><th scope="row">${escape(r.label)}</th><td></td><td></td><td></td></tr>`).join('')}</tbody></table>
          <div class="rates">${rows.map(r => `<p><strong>${escape(r.label)}</strong> = ${[r.weight,...r.factors.map(i => escape(inputs[i].label))].join(' × ')}</p>`).join('')}</div>
        </section></div></main></div>`,
    script:`const chart = byId('waterfall');
${parts.mark}
(${calculator})(${json(inputs)}, ${json(rows)}, ${json(presets)}, ${json(currency)});`,
  };
});
