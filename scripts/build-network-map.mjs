#!/usr/bin/env node
import { escape, indexed, json, list, scaffold, shared, text } from './lib/build-shape.mjs';
import { interactive, url } from './lib/interactive.mjs';

function graph(nodes, edges, groups) {
  const svg = byId('graph-svg'), search = byId('search-input'), detail = byId('rail-detail');
  const chips = [...document.querySelectorAll('[data-group]')];
  const colors = ['accent', 'note', 'ok', 'accent-2', 'muted'];
  const lookup = new Map(nodes.map(node => [node.id, node]));
  const paths = edges.map(() => makeSvgEl('path', {class:'edge-path'}));
  svg.append(...paths);
  let selected = null, group = '';
  const invalidate = promptFor('explain the selected connections. Preserve all other nodes and edges.',
    () => ({ group, search:search.value, selected, nodes:visible().map(n => ({id:n.id, label:n.label})),
      connections:connections() }));
  for (const node of nodes) {
    const g = makeSvgEl('g', {class:'node node-group', 'data-id':node.id, role:'button',
      tabindex:0, 'aria-label':node.label});
    const label = makeSvgEl('text', {x:20, y:26});
    label.textContent = node.label;
    const dot = colors[groups.indexOf(node.group) % colors.length];
    g.append(makeSvgEl('rect', {width:NODE_W, height:NODE_H, rx:5}),
      makeSvgEl('circle', {cx:11, cy:21, r:4, fill:'var(--' + dot + ')'}), label);
    svg.append(g);
    if (label.getComputedTextLength() > 111) {
      label.textContent = Array.from(node.label).slice(0,20).join('');
      while (label.textContent.length && label.getComputedTextLength() > 100)
        label.textContent = label.textContent.slice(0, -1);
      label.textContent += '…';
    }
    node.el = g;
    g.addEventListener('click', () => select(node.id));
    g.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(node.id); }
    });
  }

  function visible() {
    const term = search.value.trim().toLowerCase();
    return nodes.filter(n => (!group || n.group === group) &&
      [n.label, n.group, n.detail].some(field => field.toLowerCase().includes(term)));
  }
  function connections() {
    return edges.filter(e => e.from === selected || e.to === selected);
  }
  function select(id) {
    selected = selected === id ? null : id;
    render();
  }
  // Reflow into rows instead of shrinking the entire desktop graph on phones.
  function layout() {
    const shown = visible();
    const width = Math.max(310, svg.clientWidth);
    const cols = Math.min(Math.max(2, Math.floor(width / 165)), Math.max(1, Math.ceil(Math.sqrt(shown.length * 1.6))));
    const dx = width / cols, dy = Math.min(154, dx * .7);
    svg.setAttribute('viewBox', [0,0,width,Math.max(1, Math.ceil(shown.length / cols)) * dy].join(' '));
    shown.forEach((n,i) => {
      const row = Math.floor(i / cols), col = i % cols;
      n.x = dx * (row % 2 ? cols - col - .5 : col + .5);
      n.y = dy * (row + .5);
      n.el.setAttribute('transform', 'translate(' + (n.x - NODE_W/2) + ' ' + (n.y - NODE_H/2) + ')');
    });
    edges.forEach(({from,to},i) => {
      const a = lookup.get(from), b = lookup.get(to);
      const show = shown.includes(a) && shown.includes(b);
      paths[i].setAttribute('display', show ? 'inline' : 'none');
      if (!show) return;
      // Route long straight connections outside intervening node boxes.
      const via = [];
      if (Math.abs(a.y-b.y) > dy + 1) {
        const dir = Math.sign(b.y - a.y);
        const x = Math.min(width - dx, Math.min(a.x,b.x) + dx/2);
        const y1 = a.y + dir*dy/2, y2 = b.y - dir*dy/2;
        via.push({x:a.x,y:y1}, {x,y:y1}, {x,y:y2}, {x:b.x,y:y2});
      } else if (a.y === b.y && Math.abs(a.x-b.x) > dx + 1) {
        via.push({x:a.x, y:a.y-44}, {x:b.x, y:b.y-44});
      } else if (Math.abs(a.x-b.x) > dx + 1) {
        const y = (a.y+b.y)/2;
        via.push({x:a.x,y}, {x:b.x,y});
      }
      const points = [endpoint(a, via[0] || b), ...via, endpoint(b, via.at(-1) || a)];
      paths[i].setAttribute('d', 'M' + points.map(p => p.x + ',' + p.y).join(' L'));
    });
  }
  function render() {
    invalidate();
    const shown = visible(), links = connections();
    const connected = new Set(links.flatMap(e => [e.from,e.to]));
    chips.forEach(btn => btn.setAttribute('aria-pressed', btn.dataset.group === group));
    for (const {id,el} of nodes) {
      el.setAttribute('display', shown.includes(lookup.get(id)) ? 'inline' : 'none');
      el.setAttribute('aria-pressed', selected === id);
      el.classList.toggle('focused', selected === id);
      el.classList.toggle('match', Boolean(search.value.trim()));
      el.classList.toggle('lit', connected.has(id));
    }
    paths.forEach((path,i) => {
      path.classList.toggle('highlighted', links.includes(edges[i]));
      path.classList.toggle('dimmed', Boolean(selected) && !links.includes(edges[i]));
    });
    layout();
    byId('clear').disabled = !selected && !group && !search.value;
    detail.replaceChildren();
    const node = lookup.get(selected);
    if (!node) {
      detail.textContent = shown.length ? shown.length + ' visible. Select a node to inspect its connections.' : 'No matches. Clear the filters to see all nodes.';
      return;
    }
    const heading = document.createElement('h2'), note = document.createElement('p');
    heading.className = 'rail-node-name';
    heading.textContent = node.label;
    note.className = 'rail-note';
    note.textContent = [node.group, node.detail].filter(Boolean).join(' · ');
    detail.append(heading,note);
    if (node.url) {
      const a = document.createElement('a');
      a.href = node.url;
      a.textContent = 'Open source';
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      detail.append(a);
    }
    const list = document.createElement('div');
    list.className = 'edge-list';
    list.textContent = links.length ? 'Connections' : 'No connections';
    for (const {from,to,label} of links) {
      const neighbor = lookup.get(from === selected ? to : from);
      const button = document.createElement('button');
      button.className = 'edge-item';
      button.textContent = (from === selected ? '→ ' : '← ') + neighbor.label + (label ? ' · ' + label : '');
      button.onclick = () => {
        if (!shown.includes(neighbor)) { group = ''; search.value = ''; }
        select(neighbor.id);
        neighbor.el.focus();
      };
      list.append(button);
    }
    detail.append(list);
  }
  function clear() { group = ''; search.value = ''; select(null); }
  byId('clear').onclick = clear;
  chips.forEach(btn => btn.onclick = () => { group = btn.dataset.group; select(null); });
  search.oninput = () => select(null);
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { e.preventDefault(); selected ? select(null) : clear(); }
  });
  new ResizeObserver(layout).observe(svg);
  render();
}

interactive('network-map', (spec, {title, subtitle, image, parts, copy, fallback, theme}) => {
  const nodes = list(spec.nodes,'nodes').map(n => ({
    id:n.id, label:text(n.label), group:text(n.group ?? 'General'),
    detail:n.detail == null ? '' : text(n.detail), url:n.url == null ? null : url(n.url),
  }));
  const ids = indexed(nodes,'node id');
  if (nodes.length > 30 || !Array.isArray(spec.edges) || spec.edges.length > 30)
    throw Error('Provide at most 30 nodes and 30 edges');
  const edges = spec.edges.map(({from,to,label}) => {
    if (!ids.has(from) || !ids.has(to) || from === to) throw Error('Invalid edge endpoints');
    return {from,to,label:label == null ? '' : text(label)};
  });
  const groups = [...new Set(nodes.map(n => n.group))];
  const topology = scaffold('05-topology',true);
  return {
    css:[scaffold('02-bar',true).theme, topology.topology].join('\n'),
    body:`<header class="site-header"><h1>${title}</h1>
      <div class="search-wrap"><input type="search" id="search-input" placeholder="Search nodes" aria-label="Search nodes"></div>
      <div class="chips" role="group" aria-label="Filter by group">
        ${['',...groups].map(g => `<button class="chip" data-group="${escape(g)}">${escape(g || 'All groups')}</button>`).join('')}
      </div><button class="chip" id="clear">Clear</button><div class="chips"><button class="chip" id="inspector-toggle" type="button" aria-controls="rail" aria-expanded="true" aria-pressed="false">Hide sidebar</button>${theme}</div></header>
      <div class="layout"><main class="graph-area" id="main">
        ${image}<svg id="graph-svg" role="group" aria-label="Connection map"></svg>
        <p class="hint">${subtitle}</p><a class="inspect-link" href="#rail-detail">Inspect selected node ↓</a>
      </main><aside class="rail" id="rail"><div id="rail-detail" aria-live="polite"></div>
        <div class="copy-prompt-wrap">${copy}${fallback}</div></aside></div>`,
    script:`${parts.svg}
const NODE_W = 138, NODE_H = 42;
${topology.endpoint}
(${graph})(${json(nodes)}, ${json(edges)}, ${json(groups)});
${shared('sidebar')}`,
  };
});
