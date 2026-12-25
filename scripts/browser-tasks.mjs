#!/usr/bin/env node
// Trusted repository examples only. --serve [port] runs the same wrapper in
// simulator Safari; individual pages are also available at their repo paths.
// --generated includes the document, podcast and research fixtures. --round-trip requires
// the integration module (otherwise auto-detected) and at least one assertion.
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { findChrome, measure, instrument, onStop, killGroup, removeTree } from './phone-check.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const sizes = [
  [320, 568], [375, 812], [390, 844], [382, 580], [382, 618],
  [594, 368], [594, 406], [669, 867], [669, 902], [951, 585],
  [951, 620], [385, 571], [385, 609], [820, 1180], [834, 1124], [1180, 820], [1440, 900],
];

// Runs in the parent page. Each case starts with a new window; resize tasks
// deliberately keep that window and its document alive.
async function suite(files, sizes, measure, fixtures, roundTripTasks) {
  const report = { device: location.hash.slice(1), screen: [screen.width, screen.height], files, sizes, cases: 0, checks: 0, roundTripChecks: 0, failures: [], measurements: [] };
  const frame = document.querySelector('iframe');
  const out = document.querySelector('pre');
  let file, size;
  const covered = new Set();
  function taskCheck(...args) {
    covered.add(file);
    check(...args);
  }
  function check(condition, action, actual = condition, expected = true) {
    report.checks++;
    if (!condition) report.failures.push({ file, size, action, actual, expected });
  }
  window.recordError = message => check(false, 'JavaScript error', message, 'none');
  window.suiteStarted = true;
  const layout = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  async function waitFor(test, action) {
    const deadline = performance.now() + 3000;
    while (!test()) {
      if (performance.now() > deadline) throw Error('Timeout: ' + action);
      await layout();
    }
  }
  function dimensions(width, height) {
    size = width + 'x' + height;
    frame.width = width;
    frame.height = height;
    out.textContent = file + ' ' + size;
  }
  async function open(name, width, height) {
    if (!files.includes(name)) throw Error('Unknown example: ' + name);
    file = name;
    dimensions(width, height);
    await new Promise(resolve => {
      frame.onload = resolve;
      frame.src = '/' + file;
    });
    const win = frame.contentWindow;
    if (!win.document.querySelector('meta[name=task-page]')) throw Error('Failed to load ' + name);
    await win.document.fonts.ready;
    await layout();
    if (file === 'examples/network-map.html') {
      await waitFor(() => win.document.querySelector('.node-group'), 'initial graph');
    }
    check(win.innerWidth === width && win.innerHeight === height, 'load viewport',
      win.innerWidth + 'x' + win.innerHeight, size);
    return win;
  }
  async function resize(win, width, height) {
    const doc = win.document;
    dimensions(width, height);
    await layout();
    check(win.document === doc, 'resize without reload');
    check(win.innerWidth === width && win.innerHeight === height, 'resize viewport',
      win.innerWidth + 'x' + win.innerHeight, size);
  }
  const center = el => el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
  function hit(el) {
    const r = el.getBoundingClientRect();
    const target = el.ownerDocument.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return el.contains(target) ? null : target?.outerHTML.slice(0, 85) || 'offscreen';
  }
  function geometry(win) {
    const { scrollWidth, viewport, wide, smallControls } = measure(win);
    check(scrollWidth <= viewport, 'page width', { scrollWidth, wide }, viewport);
    if (viewport <= 951) check(!smallControls.length, 'field sizes', smallControls, '>=16px');
    const controls = win.document.querySelectorAll('button,input,select,textarea,summary,[role=button],a[href]');
    for (const el of controls) {
      const style = win.getComputedStyle(el);
      const rect = el.getBoundingClientRect();
      if (!rect.width || !rect.height || el.matches(':disabled') || style.visibility !== 'visible' ||
          style.pointerEvents === 'none' || style.opacity === '0') continue;
      const label = el.id || el.className || el.tagName;
      // Outside a scrollport only the scrollport itself needs to fit.
      const bounds = rect.toJSON();
      for (let p = el.parentElement; p; p = p.parentElement) {
        const css = win.getComputedStyle(p);
        const box = p.getBoundingClientRect();
        for (const [overflow, start, end] of [[css.overflowX, 'left', 'right'], [css.overflowY, 'top', 'bottom']]) {
          if (overflow === 'auto' || overflow === 'scroll') {
            bounds[start] = box[start];
            bounds[end] = box[end];
          } else if (overflow === 'hidden' || overflow === 'clip') {
            check(bounds[start] >= box[start] - 1 && bounds[end] <= box[end] + 1,
              'clipped ' + label, [bounds[start], bounds[end]], [box[start], box[end]]);
          }
        }
      }
    }
  }
  async function target(el) {
    center(el);
    await layout();
    const covered = hit(el);
    check(!covered, 'hit ' + (el.id || el.className || el.tagName), covered, 'unobscured');
  }

  async function shortScreens() {
    const phone = await open('examples/triage-board.html', 320, 568);
    const search = phone.document.querySelector('#search');
    search.value = 'linter';
    search.dispatchEvent(new phone.Event('input', { bubbles: true }));
    await layout();
    geometry(phone);
    const clear = phone.document.querySelector('#search-clear');
    check(clear.offsetWidth > 0, 'clear search visible', clear.offsetWidth, '>0');
    await target(clear);

    const win = await open('examples/triage-board.html', 594, 368);
    const query = selector => win.document.querySelector(selector);
    const move = query('.card-move-select');
    async function space(action) {
      await target(move);
      check(win.scrollY > 0, 'scroll to card', win.scrollY, '>0');
      const pinned = selector => {
        const el = query(selector);
        return ['sticky', 'fixed'].includes(win.getComputedStyle(el).position)
          ? el.getBoundingClientRect().height : 0;
      };
      const actual = Math.round(win.innerHeight - pinned('.topbar') - pinned('.export-bar'));
      const expected = '>= ' + win.innerHeight / 2;
      report.measurements.push({ file, size, action, actual, expected });
      check(actual >= win.innerHeight / 2, action, actual, expected);
    }
    await space('free height after scroll');
    const copy = query('.export-btn');
    await target(copy);
    Object.defineProperty(win.navigator, 'clipboard', { configurable: true,
      value: { writeText: () => Promise.reject(new Error('denied')) } });
    copy.click();
    await layout();
    const fallback = query('#prompt-out');
    check(fallback.value.length && fallback.selectionStart === 0 &&
      fallback.selectionEnd === fallback.value.length, 'fallback selected');
    await target(fallback);
    geometry(win);
    await space('free height with fallback');

    for (const [name, selector] of [['timeline', '.controls-bar'], ['dashboard', '.control-bar']]) {
      const page = await open('examples/' + name + '.html', 594, 368);
      page.scrollTo({ top: 500, behavior: 'instant' });
      await layout();
      const bar = page.document.querySelector(selector).getBoundingClientRect();
      check(bar.bottom <= page.innerHeight / 2, 'pinned bar bottom', bar.bottom, '<=184px');
    }
    const doc = await open('examples/document.html', 320, 568);
    const button = doc.document.querySelector('.copy-section-btn');
    check(button.offsetWidth > 0 && doc.getComputedStyle(button).opacity !== '0',
      'visible section copy', doc.getComputedStyle(button).display, 'visible');
    await target(button);
    const wide = await open('examples/document.html', 1440, 900);
    const edge = selector => Math.round(wide.document.querySelector('#flatten-test ' + selector).getBoundingClientRect().left);
    for (const selector of ['.table-tools', '.table-wrap'])
      check(edge(selector) === edge('p'), 'document ' + selector + ' starts at the text edge', edge(selector), edge('p'));
    wide.scrollTo({ top: 1500, behavior: 'instant' });
    await layout();
    const themeBox = wide.document.querySelector('#theme-toggle').getBoundingClientRect();
    check(themeBox.top >= 0 && themeBox.bottom <= 60, 'document theme button stays in the top bar', themeBox.top, '0-60px');
    const briefing = await open('examples/document.html', 951, 585);
    for (const note of briefing.document.querySelectorAll('.fn-item')) note.open = true;
    await layout();
    await resize(briefing, 385, 571);
    geometry(briefing);
    const spark = await open('examples/primitives/03-sparkline.html', 320, 568);
    const cluster = spark.document.querySelector('.cluster');
    check(cluster.scrollWidth <= cluster.clientWidth, 'sparkline cluster width',
      cluster.scrollWidth, cluster.clientWidth);
  }

  async function researchBrief() {
    const win = await open('examples/last30days.html', 382, 580);
    const query = selector => win.document.querySelector(selector);
    const menu = query('#mobile-toc');
    menu.querySelector('summary').click();
    for (const [w, h] of [[382, 580], [385, 571], [320, 568], [594, 368]]) {
      await resize(win, w, h);
      const box = query('.toc-pop').getBoundingClientRect();
      check(box.width > 0 && box.left >= 0 && box.right <= w && box.bottom <= h,
        'open contents fits', box.toJSON(), size);
    }
    query('.toc-pop a').click();
    await layout();
    check(!menu.open, 'contents closes on selection');
    query('[data-filter="x"]').click();
    const rows = [...win.document.querySelectorAll('#evidence-table tbody tr')];
    check(rows.some(r => r.offsetHeight) && rows.some(r => !r.offsetHeight) &&
      rows.every(r => Boolean(r.offsetHeight) === (r.dataset.src === 'x')), 'source filter');
    query('#filter-clear').click();
    check(rows.every((r, i) => Boolean(r.offsetHeight) === (i < 6)), 'clear restores compact evidence');
    query('#t-more').click();
    check(rows.every(r => r.offsetHeight), 'expand all evidence');
    query('#t-more').click();
    check(rows.filter(r => r.offsetHeight).length === 6, 'collapse evidence');

    if (!files.includes('empty-brief.html')) return;
    const empty = await open('empty-brief.html', 375, 812);
    const get = selector => empty.document.querySelector(selector);
    check(get('#bars').textContent.includes('No source counts') && get('#bar-sort').disabled,
      'missing source counts');
    check(get('#t-count').textContent === '0 of 0 items', 'empty evidence');
    const href = get('.toc-pop a').getAttribute('href');
    check(empty.document.getElementById(decodeURIComponent(href.slice(1))) === get('.story'),
      'punctuated fragment resolves');
    Object.defineProperty(empty.navigator, 'clipboard', { value: undefined });
    get('.story .copy-btn').click();
    await layout();
    const out = get('.story .prompt-fallback');
    const payload = out.value.split('\nBEGIN ARTIFACT STATE DATA\n')[1].split('\nEND ARTIFACT STATE DATA\n')[0];
    check(out.offsetWidth && JSON.parse(payload).id === get('.story').id &&
      out.value.startsWith('In empty-brief.html,'), 'punctuated story fallback');
  }

  async function graph() {
    const win = await open('examples/network-map.html', 951, 585);
    const query = selector => win.document.querySelector(selector);
    const node = () => query('.node-group[data-id="s-document"]');
    const selected = action => taskCheck(node().classList.contains('focused') &&
      query('#rail-detail').offsetWidth && query('#rail-name').textContent === 'document',
      action, query('.node-group.focused')?.dataset.id || 'none', 's-document');
    const original = node();
    await target(original.querySelector('circle'));
    original.dispatchEvent(new win.MouseEvent('click', { bubbles: true }));
    await layout();
    selected('select document');
    await resize(win, 382, 580);
    await waitFor(() => node() && node() !== original, 'rebuilt graph');
    selected('selection after resize');
    const search = query('#search-input');
    const shapes = query('[data-cluster="Shapes"]');
    const type = async term => {
      search.value = term;
      search.dispatchEvent(new win.Event('input', { bubbles: true }));
      await layout();
    };
    const enabled = id => win.getComputedStyle(query('[data-id="' + id + '"]')).pointerEvents !== 'none';
    await type('document');
    selected('selection still matches query');
    shapes.click();
    await layout();
    selected('selection still matches cluster');
    check(!enabled('s-dashboard'), 'cluster preserves search');
    await type('lineage');
    check(!enabled('l-article') && !enabled('s-document'), 'search intersects cluster');
    check(!query('.node-group.focused') && !query('#rail-detail').offsetWidth, 'ineligible selection removed');
    await type('');
    check(!enabled('l-article') && enabled('s-document'), 'clearing search preserves cluster');
  }

  async function podcast(name, selector, width = 951) {
    const win = await open(name, width, 585);
    const toggle = win.document.querySelector('#inspector-toggle');
    const rail = win.document.querySelector(selector);
    await target(toggle);
    toggle.click();
    await layout();
    check(!rail.offsetWidth, 'hide rail', rail.offsetWidth, 0);
    if (width > 951) {
      await resize(win, 951, 585);
      check(rail.offsetWidth > 0, 'rail accessible without toggle at 951', rail.offsetWidth, '>0');
    }
    await resize(win, 669, 867);
    check(rail.offsetWidth > 0, 'rail accessible without toggle at 669', rail.offsetWidth, '>0');
    await resize(win, width, 585);
    check(!rail.offsetWidth && toggle.getAttribute('aria-pressed') === 'true',
      'restore desktop preference', rail.offsetWidth, 0);
    await target(toggle);
    toggle.click();
    await layout();
    check(rail.offsetWidth > 0, 'show rail again', rail.offsetWidth, '>0');
  }

  try {
    for (const name of files) {
      for (const [width, height] of sizes) {
        const win = await open(name, width, height);
        geometry(win);
        report.cases++;
      }
    }
    // Targeted interactions follow the complete geometry sweep.
    for (const name of files) {
      const win = await open(name, 594, 368);
      win.scrollTo({ top: 500, behavior: 'instant' });
      await layout();
      for (const el of win.document.querySelectorAll('button,input,select,textarea')) {
        const css = win.getComputedStyle(el);
        if (el.getBoundingClientRect().width && !el.disabled && css.visibility === 'visible' &&
            css.opacity !== '0' && css.pointerEvents !== 'none') await target(el);
      }
      await resize(win, 382, 580);
    }
    if (!fixtures) {
      await shortScreens();
      await researchBrief();
      await graph();
      const { actions } = await import('/scripts/answer-tasks.mjs');
      for (const [id, action] of Object.entries(actions)) {
        try {
          const win = await open(tasks[id], id === 'podcast' ? 1181 : 1180, 820);
          Object.defineProperty(win.navigator, 'clipboard', {value: undefined});
          await action({
            win, layout, check: taskCheck,
            q: s => win.document.querySelector(s),
            all: s => [...win.document.querySelectorAll(s)],
            input(el, value, type = 'input') {
              el.value = value;
              el.dispatchEvent(new win.Event(type, { bubbles:true }));
            },
            key: (el, key) => el.dispatchEvent(new win.KeyboardEvent('keydown', {key, bubbles:true})),
          });
        } catch (error) { check(false, id, String(error)); }
      }
      await podcast('examples/podcast.html', '.col-inspector', 1181);
      await podcast('examples/podcast-transcript.html', '.chapter-rail');
      if (files.includes('podcast-at-a-glance.html')) {
        await podcast('podcast-at-a-glance.html', '.col-inspector', 1181);
        await podcast('annotated-transcript.html', '.chapter-rail');
        const doc = (await open('pilot.html', 375, 812)).document;
        const query = doc.querySelector('#query');
        query.value = 'randomized';
        query.dispatchEvent(new Event('input'));
        check(doc.querySelector('#decision').hidden && doc.querySelector('#evidence details').open &&
          doc.querySelector('.toc-inline li').hidden, 'search evidence and filter contents');
        check(doc.querySelector('details mark')?.textContent === 'randomized', 'locate evidence');
        doc.querySelector('#clear').click();
        check(!doc.querySelector('#decision').hidden, 'restore sections');
        Object.defineProperty(doc.defaultView.navigator, 'clipboard', { value: undefined });
        doc.querySelector('#decision button').click();
        await layout();
        const field = doc.querySelector('#fallback-decision');
        check(field.value.startsWith('In pilot.html, revise the section #decision ') &&
          field.selectionEnd === field.value.length && field.offsetHeight, 'generated section copy');
        geometry(doc.defaultView);
      }
    }
    if (roundTripTasks) {
      await roundTripTasks(open, (...args) => {
        report.roundTripChecks++;
        taskCheck(...args);
      });
      check(report.roundTripChecks > 0, 'round-trip assertions', report.roundTripChecks, '>0');
    }
    for (const [id, page] of Object.entries(tasks)) check(covered.has(page), 'missing assertion: ' + id);
  } catch (error) {
    window.recordError(String(error));
  }
  report.pass = !report.failures.length && report.cases === files.length * sizes.length;
  out.textContent = JSON.stringify(report, null, 2);
  frame.remove();
  await fetch('/result', { method: 'POST', body: JSON.stringify(report) });
}

const scriptJSON = value => JSON.stringify(value).replaceAll('<', '\\u003c');

// A module that does not parse never calls the suite, so the page would never
// report. Refuse it before Chrome starts and name the file.
function checkSyntax(file) {
  try {
    execFileSync(process.execPath, ['--check', path.join(root, file)], { stdio: ['ignore', 'ignore', 'pipe'] });
  } catch (error) {
    const lines = String(error.stderr || error.message).split('\n').map(line => line.trim()).filter(Boolean);
    throw Error('Syntax error in ' + file + ': ' + (lines.find(line => /Error/.test(line)) || lines[0] || 'does not parse'));
  }
}

// Runs before the suite module. If the module or one of its imports fails to
// load or throws on load, report that at once and do not leave the runner
// waiting for its timeout. After the suite starts, it does its own reporting.
function reporter() {
  let sent = false;
  window.reportFatal = message => {
    if (sent || window.suiteStarted) return;
    sent = true;
    fetch('/result', { method: 'POST', body: JSON.stringify({ fatal: String(message) }) });
  };
  addEventListener('error', event => window.reportFatal(event.message || 'a page script failed to load'));
  addEventListener('unhandledrejection', event => window.reportFatal(event.reason?.message || event.reason));
}

const temps = new Set();

async function pages() {
  let tasks = {};
  if (!process.argv.includes('--fixtures')) {
    const { registry } = await import('./answer-tasks.mjs');
    const read = name => JSON.parse(fs.readFileSync(path.join(root, 'contracts', name + '.json')))[name];
    tasks = registry(read('shapes'), read('primitives'));
  }
  const files = ['index.html'];
  for (const dir of ['examples', 'examples/primitives']) {
    const names = fs.readdirSync(path.join(root, dir)).filter(n => n.endsWith('.html')).sort();
    if (!names.length) throw Error('No examples in ' + dir);
    files.push(...names.map(n => dir + '/' + n));
  }
  const pages = new Map();
  function add(file, dir) {
    const src = path.join(dir, file);
    if (!fs.lstatSync(src).isFile()) throw Error('Expected regular file: ' + file);
    pages.set('/' + file, instrument(fs.readFileSync(src, 'utf8')));
  }
  if (!process.argv.includes('--fixtures')) files.push('references/alternatives.html', 'references/config.html');
  for (const file of files) add(file, root);
  if (process.argv.includes('--generated')) {
    const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'render-tasks-'));
    temps.add(temp);
    try {
      execFileSync('uv', ['run', 'python', 'bin/render-podcast', 'tests/fixtures/episode.package.json',
        '-o', temp], { cwd: root, env: { ...process.env, RENDER_AS_HTML_REPO: root } });
      const spec = {
        topic: 'How does </script> work?', title: 'No sources this month', window: {from:'Oct', to:'Nov'},
        sources: [], evidence: [], stories: [{id:"today's-news", headline:'One\nheadline', html:'<p>No data.</p>'}]
      };
      const input = path.join(temp, 'brief.json');
      fs.writeFileSync(input, JSON.stringify(spec));
      execFileSync('uv', ['run', 'python', 'scripts/build-last30days.py', input,
        path.join(temp, 'empty-brief.html')], { cwd: root });
      execFileSync(process.execPath, ['scripts/build-document.mjs', 'tests/fixtures/document.json',
        path.join(temp, 'pilot.html')], { cwd: root });
      for (const file of ['pilot.html', 'podcast-at-a-glance.html', 'annotated-transcript.html', 'empty-brief.html']) {
        add(file, temp);
        files.push(file);
      }
    } finally {
      fs.rmSync(temp, { recursive: true, force: true });
    }
  }
  if (Object.keys(tasks).length) {
    checkSyntax('scripts/answer-tasks.mjs');
    pages.set('/scripts/answer-tasks.mjs', fs.readFileSync(path.join(root,'scripts/answer-tasks.mjs')));
  }
  const extra = 'scripts/round-trip-tasks.mjs';
  const present = fs.existsSync(path.join(root, extra));
  if (!present && process.argv.includes('--round-trip')) throw Error('Required module missing: ' + extra);
  if (present) {
    checkSyntax(extra);
    pages.set('/' + extra, fs.readFileSync(path.join(root, extra)));
  }
  pages.set('/', `<!doctype html><meta name="viewport" content="width=device-width">
    <style>body{margin:0}iframe{border:none}pre{white-space:pre-wrap}</style>
    <pre></pre><iframe></iframe><script>(${reporter})();</script>
    <script type="module" onerror="reportFatal('a suite module failed to load')">
    ${present ? "import { roundTripTasks } from '/" + extra + "';" : 'const roundTripTasks = null;'}
    const tasks = ${scriptJSON(tasks)};
    (${suite})(${scriptJSON(files)}, ${scriptJSON(sizes)}, ${measure},
      ${process.argv.includes('--fixtures')}, roundTripTasks);
    </script>`);
  return pages;
}

async function removeProfile(profile) {
  // Chrome helpers can recreate files during traversal. Restart at the root
  // so each attempt sees late writes, including new files under Default/.
  for (let attempt = 0; ; attempt++) {
    try {
      await fs.promises.rm(profile, { recursive: true, force: true });
      return;
    } catch (error) {
      if (attempt >= 6 || !['ENOTEMPTY', 'EBUSY', 'EPERM'].includes(error.code)) throw error;
      await delay(100 * (attempt + 1));
    }
  }
}

async function main() {
  const args = process.argv.slice(2);
  const serve = args[0] === '--serve';
  const chrome = findChrome();
  if (!serve && !chrome) throw Error('no Chrome/Chromium found; set PHONE_CHECK_CHROME');
  const release = serve ? () => {} : onStop(() => {
    killGroup(child);
    for (const dir of temps) removeTree(dir);
  });
  let child;
  const routes = await pages();
  const server = http.createServer((req, res) => {
    if (req.method === 'POST' && req.url === '/result') {
      if (req.headers.origin !== url.slice(0, -1)) return res.writeHead(403).end();
      req.setEncoding('utf8');
      let body = '';
      req.on('data', chunk => {
        body += chunk;
        if (body.length > 8 * 1024 * 1024) req.destroy();
      });
      req.on('end', () => {
        res.end();
        server.emit('result', body);
      });
    } else if (routes.has(req.url)) {
      res.setHeader('Content-Type', (req.url.endsWith('.mjs') ? 'text/javascript' : 'text/html') + '; charset=utf-8');
      res.end(routes.get(req.url));
    } else res.writeHead(404).end();
  });
  server.listen(serve ? Number(args[1] || 8765) : 0, '127.0.0.1');
  await once(server, 'listening');
  const url = 'http://127.0.0.1:' + server.address().port + '/';
  if (serve) {
    console.log(url);
    server.on('result', body => console.log(body));
    return;
  }
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'browser-tasks-'));
  temps.add(profile);
  // The debugging pipe carries no commands. Chrome exits when it closes, so
  // Chrome cannot outlive this process. Its own process group lets one kill
  // reach every helper.
  child = spawn(chrome, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
    '--remote-debugging-pipe', '--user-data-dir=' + profile, '--window-size=1500,1300', url],
    { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'], detached: true });
  child.stdio[3].on('error', () => {});
  child.stdio[4].resume();
  const closed = once(child, 'close');
  let timer;
  try {
    const [body] = await Promise.race([
      once(server, 'result'),
      closed.then(() => { throw Error('Chrome exited before reporting'); }),
      new Promise((_, reject) => { timer = setTimeout(() => reject(Error('Browser timed out')), 180000); }),
    ]);
    const report = JSON.parse(body);
    if (report.fatal !== undefined) throw Error('the suite page failed before it ran: ' + report.fatal);
    if (args.includes('--json')) console.log(body);
    else {
      console.log(report.files.length + ' pages x ' + report.sizes.length + ' sizes; ' +
        report.cases + ' cases; ' + report.checks + ' checks (' + report.roundTripChecks +
        ' round-trip); ' + report.failures.length + ' failures');
      for (const row of [...report.measurements, ...report.failures]) console.log(JSON.stringify(row));
    }
    if (report.pass !== true || report.failures.length || report.cases !== report.files.length * report.sizes.length) process.exitCode = 1;
  } finally {
    clearTimeout(timer);
    server.close();
    server.closeAllConnections();
    try {
      if (child.pid && child.exitCode === null && !child.signalCode) {
        killGroup(child, 'SIGTERM');
        const force = setTimeout(() => killGroup(child), 5000);
        try { await closed; } finally { clearTimeout(force); }
      }
    } finally {
      killGroup(child);
      await removeProfile(profile);
      release();
    }
  }
}

main().catch(error => {
  console.error('browser-tasks: ' + error.message);
  process.exitCode = 2;
});
