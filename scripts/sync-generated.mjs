// Build-time only. Delivered HTML never imports these files.
import { fileURLToPath } from 'node:url';
import { readRegular, install, outputStat } from './lib/local-files.mjs';
process.chdir(fileURLToPath(new URL('..', import.meta.url)));
const read = file => readRegular(file, 'utf8');
const {shapes} = JSON.parse(read('contracts/shapes.json'));
const {primitives} = JSON.parse(read('contracts/primitives.json'));
// Validate fields used as paths, selectors, numbers or JS identifiers before
// building the write list. Free-form labels still go through esc/JSON.stringify.
const slug = s => typeof s === 'string' && /^[a-z0-9][a-z0-9-]*$/.test(s);
for (const {id, register, href, example, sample} of shapes) {
  if (!slug(id) || !['reading', 'instrument', 'hybrid'].includes(register) ||
      href !== id + '.html' || example !== 'examples/' + href || !slug(sample.node) ||
      !['r', 'prim', 'feat', 'dims', 'kb', 'load'].every(k => Number.isFinite(sample[k])))
    throw Error('Invalid shape generation fields');
}
for (const {id, href, example, gallery} of primitives) {
  if (!slug(id) || !/^primitives\/\d+-[a-z0-9-]+\.html$/.test(href) || example !== 'examples/' + href ||
      !slug(gallery.anchor) || !slug(gallery.group) || !Number.isSafeInteger(gallery.height))
    throw Error('Invalid primitive generation fields');
}
const pending = new Map();
const get = file => pending.get(file) ?? read(file);
const esc = text => text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;');
const title = text => text[0].toUpperCase() + text.slice(1);
const code = value => '`' + value + '`';
const number = i => String(i + 1).padStart(2, '0');

function block(file, name, lines, shared = false) {
  const src = get(file);
  const js = shared || ['nodes','blocks'].includes(name);
  const tag = part => (js ? '/* ' : '<!-- ') + (shared ? 'shared:' : 'generated:') +
    name + ':' + part + (js ? ' */' : ' -->');
  const begin = tag('begin'), end = tag('end');
  const [prefix, body, ...extra] = src.split(begin);
  if (!body || extra.length || src.split(end).length !== 2 || !body.includes(end))
    throw Error(file + ': expected exactly one ordered marker pair for ' + name);
  pending.set(file, prefix + begin + '\n' + lines.join('\n') + '\n' + end + body.split(end)[1]);
}

const example = id => 'examples/' + id + '.html';
const components = {
  clipboard: [...shapes.map(s => s.example), example('checklist'), example('podcast-transcript'), 'bin/render-podcast', 'index.html',
    'references/config.html','references/alternatives.html','scripts/build-last30days.py',
    ...primitives.filter(p => p.requiredFeatures.includes('copy_as_prompt') || p.id === 'comparison-matrix').map(p => p.example)],
  state: ['calculator','checklist','document','editorial','execution-log','itinerary','last30days','triage-board','visual-compare'].map(example)
    .concat('index.html','references/config.html','references/alternatives.html','scripts/build-last30days.py',
      example('podcast'), example('podcast-transcript'), 'bin/render-podcast'),
  search: ['dashboard','triage-board','index','primitives'].map(example),
  'escape-rx': [example('editorial'),'index.html'],
};
for (const [name, files] of Object.entries(components)) {
  const source = read('scripts/shared/' + name + '.js').trimEnd();
  for (const file of files) block(file, name, [source], true);
}
// One source, two blocks: theme-head runs in <head> before first paint, theme wires the toggle.
const themed = ['calculator','document','editorial','itinerary','podcast','podcast-transcript','last30days','deck-review','execution-log','primitives','visual-compare'].map(example)
  .concat('bin/render-podcast','scripts/build-last30days.py','references/config.html','references/alternatives.html');
const [themeHead, themeToggle, ...themeExtra] = read('scripts/shared/theme.js').split('// theme:toggle\n');
if (!themeToggle || themeExtra.length) throw Error('scripts/shared/theme.js: expected one theme:toggle divider');
for (const file of themed) {
  block(file, 'theme-head', [themeHead.trimEnd()], true);
  block(file, 'theme', [themeToggle.trimEnd()], true);
}

block('SKILL.md', 'shapes', [
  '| id | Reader task | Pick when | Register |',
  '|---|---|---|---|',
  ...shapes.map(s => '| ' + [code(s.id),s.task,s.pickWhen,s.register].join(' | ') + ' |'),
  '',
  'Gold: `examples/<id>.html`. Read `references/shapes/<id>.md` first for ' +
    shapes.filter(s => s.reference).map(s => code(s.id)).join(', ') + '.',
]);
block('SKILL.md', 'primitives', [
  '| id | Pick when | Gold file under `examples/primitives/` |',
  '|---|---|---|',
  ...primitives.map(p => '| ' + [code(p.id),p.pickWhen,code(p.href.split('/').at(-1))].join(' | ') + ' |'),
]);

const index = example('index');
block(index, 'cards', shapes.map(({id,register,href,gallery:g}) =>
  `    <a class="card" data-shape="${id}" data-register="${register}" href="${href}"><span class="tag">${id} · ${register}</span><div class="ct">${esc(g.title)}</div><p class="cd">${esc(g.desc)}</p></a>`));
function count(file, kind, n) {
  block(file, kind + '-count', [`  <p class="count" id="count"><b>${n}</b> of ${n} ${kind}</p>`]);
}
count(index, 'examples', get(index).match(/<a class="card" /g).length);
const gallery = example('primitives');
count(gallery, 'primitives', primitives.length);
block(gallery, 'toc', primitives.map(({gallery:g},i) =>
  `    <a data-toc="${g.anchor}" href="#${g.anchor}"><span class="num">${number(i)}</span>${esc(g.label)} <span class="group">${g.group}</span></a>`));
const sections = [...get(gallery).matchAll(/<section class="prim" data-group="(\w+)" data-num="(\d+)" id="([\w-]+)">([\s\S]*?)<\/section>/g)];
if (sections.length !== primitives.length) throw Error('Primitive gallery section count mismatch');
for (const [i, {id,href,gallery:g}] of primitives.entries()) {
  const [,group,num,anchor,body] = sections[i];
  if (group !== g.group || num !== number(i) || anchor !== g.anchor ||
      !body.includes('generated:frame-' + id + ':begin'))
    throw Error(id + ': missing or misplaced primitive gallery section');
  block(gallery,'frame-'+id, [
    `      <div class="frame-bar"><span class="live"></span>${id} <span class="src">source: <a href="${href}">${href}</a></span></div>`,
    `      <iframe src="${href}" loading="lazy" title="${esc(g.title)}" style="height: ${g.height}px;"></iframe>`,
  ]);
}

block(example('dashboard'), 'blocks', shapes.map(({id,register,sample:s}) =>
  `  { name:'${id}', kind:'shape', reg:'${register}', prim:${s.prim}, feat:${s.feat}, dims:${s.dims}, kb:${s.kb}, bar:'pass' },`));
block(example('network-map'), 'nodes', shapes.map(({id,sample:s,pickWhen}) =>
  `  { id: '${s.node}', label: '${id}', cluster: 'Shapes', r: ${s.r}, note: ${JSON.stringify(pickWhen).replaceAll('<','\\u003c')} },`));

const colors = {reading:'read', instrument:'instr', hybrid:'hybrid'};
const ordered = Object.keys(colors).flatMap(reg => shapes.filter(s => s.register === reg));
block(example('document'), 'rows', ordered.map(({id,register,pickWhen,sample:s}) =>
  `            <tr>
              <td>${id}</td>
              <td>${title(register)}</td>
              <td>${esc(pickWhen)}</td>
              <td data-v="${s.load}">${s.load} / ${esc(s.actions)}</td>
            </tr>`));
block(example('document'), 'bars', ordered.map(({register,sample:s},i) => {
  const step = 540 / ordered.length;
  const x = Math.round(48 + (i + 0.5) * step), width = Math.floor(step * 0.7);
  const h = 12 * s.load;
  return `          <rect x="${x-width/2}" y="${145-h}" width="${width}" height="${h}" class="bar-${colors[register]}"/>
          <text x="${x}" y="160" text-anchor="middle" class="bar-label">${esc(s.label)}</text>
          <text x="${x}" y="${139-h}" text-anchor="middle" class="bar-val" font-size="10">${s.load}</text>`;
}));

for (const [file, text] of pending) {
  if (text === read(file)) continue;
  if (process.argv.includes('--write')) install(file, text, outputStat(file));
  else {
    console.error(file + ': generated content stale; run make sync');
    process.exitCode = 1;
  }
}
