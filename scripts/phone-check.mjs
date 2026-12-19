#!/usr/bin/env node
// phone-check.mjs — measure an artifact at a TRUE phone viewport, stdlib only.
//
// Why this exists: `chrome --headless --window-size=375,…` does not give a
// 375px layout. Chrome clamps the window to ~500px and the screenshot is just
// cropped, so a page that overflows at 375 looks fine (2026-11-09: a document
// with squeezed tables passed the "resize to 375" check this way).
//
// A private Chrome instance measures same-origin iframes on a loopback server.
// One case returns the historical JSON object. A batch returns {results, pass}
// in file-major order. The screenshot always shows the first file and size.
//
// Usage:
//   node scripts/phone-check.mjs <artifact.html> [more.html ...] [--sizes 375x812,594x368]
//       [--width 375 --height 812] [--screenshot out.png] [--json]
// Exit codes: 0 ok · 1 runtime error, horizontal overflow or sub-16px form control · 2 usage /
// no browser / measurement failed.
//
// Browser discovery: PHONE_CHECK_CHROME, else OG_CARD_CHROME, else the same
// candidate probe as bin/og-card.mjs.

import fs from 'node:fs';
import http from 'node:http';
import { randomUUID } from 'node:crypto';
import { once } from 'node:events';
import { checkDirectory, readRegular, outputStat, installScreenshot } from './lib/local-files.mjs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync, spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export function findChrome(override = process.env.PHONE_CHECK_CHROME || process.env.OG_CARD_CHROME) {
  if (override) {
    try {
      fs.accessSync(override, fs.constants.X_OK);
      return fs.statSync(override).isFile() ? path.resolve(override) : null;
    } catch { return null; }
  }
  const candidates = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];
  for (const c of candidates) if (fs.existsSync(c)) return c;
  for (const bin of ['google-chrome', 'chromium', 'chromium-browser']) {
    try {
      return execFileSync('which', [bin], { encoding: 'utf8' }).trim() || null;
    } catch { /* keep probing */ }
  }
  return null;
}

// For trusted pages only. Install before any artifact script runs.
export function instrument(html) {
  const hook = `<meta name="task-page"><script>
    addEventListener('error', e => parent.recordError?.(e.message));
    addEventListener('unhandledrejection', e => parent.recordError?.(String(e.reason)));
  </script>`;
  const head = /<head\b[^>]*>/i;
  return head.test(html) ? html.replace(head, tag => tag + hook)
    : html.replace(/^(\s*(?:<!doctype[^>]*>)?\s*(?:<html\b[^>]*>)?)/i, '$1' + hook);
}

export function measure(win) {
  const doc = win.document;
  const describe = (el) => {
    const cls = typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).join('.') : '';
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + cls;
  };
  const vw = win.innerWidth;
  const clipped = (el) => {
    for (let p = el.parentElement; p && p !== doc.documentElement; p = p.parentElement) {
      const o = win.getComputedStyle(p).overflowX;
      if (o === 'auto' || o === 'scroll' || o === 'hidden' || o === 'clip') return true;
    }
    return false;
  };
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const wide = [...doc.body.querySelectorAll('*')]
    .filter((el) => visible(el) && el.getBoundingClientRect().right > vw + 1 && !clipped(el))
    .slice(0, 12)
    .map((el) => ({ el: describe(el), right: Math.round(el.getBoundingClientRect().right) }));
  const smallControls = [...doc.querySelectorAll('input:not([type=range]):not([type=checkbox]):not([type=radio]), select, textarea')]
    .filter((el) => visible(el) && parseFloat(win.getComputedStyle(el).fontSize) < 16)
    .slice(0, 12)
    .map((el) => ({ el: describe(el), fontSize: win.getComputedStyle(el).fontSize }));
  return {
    ok: true,
    viewport: vw,
    height: win.innerHeight,
    scrollWidth: doc.documentElement.scrollWidth,
    scrollHeight: doc.documentElement.scrollHeight,
    wide,
    smallControls,
  };
}

const isMain = (() => {
  if (!process.argv[1]) return false;
  try {
    return fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
})();

// One Chrome instance, one disposable profile and a fresh same-origin iframe
// for every case. Only preflighted pages are served. No directory is mounted.
async function inFrame(measure, url, width, height, capture, single) {
  document.body.replaceChildren();
  localStorage.clear();
  sessionStorage.clear();
  const errors = [];
  window.recordError = message => errors.push(String(message));
  const frame = document.createElement('iframe');
  frame.width = width;
  frame.height = height;
  frame.style.cssText = 'display:block;border:0;transform-origin:0 0';
  await new Promise(resolve => {
    frame.onload = resolve;
    frame.src = url;
    document.body.append(frame);
  });
  if (!frame.contentDocument?.querySelector('meta[name=task-page]')) throw Error('Artifact failed to load');
  const layout = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  await frame.contentDocument.fonts.ready;
  if (single) await new Promise(resolve => setTimeout(resolve, 300));
  await layout();
  const result = measure(frame.contentWindow);
  if (result.viewport !== width || result.height !== height) throw Error('Unexpected viewport');
  if (capture) {
    frame.height = Math.min(result.scrollHeight, 12000);
    frame.style.transform = 'scale(' + Math.max(1, 500 / width) + ')';
    await layout();
  }
  return { ...result, errors };
}

// Chrome's private debugging pipe uses NUL-delimited JSON. One outstanding
// command at a time, so events can be skipped until the expected reply arrives.
async function* messages(stream) {
  let pending = '';
  try {
    for await (const chunk of stream.setEncoding('utf8')) {
      const pieces = chunk.split('\0');
      pending += pieces.shift();
      if (pieces.length) {
        yield JSON.parse(pending);
        pending = pieces.pop();
        for (const part of pieces) yield JSON.parse(part);
      }
    }
  } catch (err) {
    if (err && (err.code === 'ECONNRESET' || err.code === 'EPIPE'))
      throw Error('Chrome exited before reporting');
    throw err;
  }
  throw Error('Chrome exited before reporting');
}

async function runCases(child, url, cases, capture) {
  const replies = messages(child.stdio[4]);
  const queued = [];
  let id = 0, sessionId;
  async function receive(matches) {
    const hit = queued.findIndex(matches);
    if (hit !== -1) return queued.splice(hit, 1)[0];
    for (;;) {
      const { value } = await replies.next();
      if (matches(value)) return value;
      if (value && value.method) {
        queued.push(value);
        if (queued.length > 64) queued.shift();
      }
    }
  }
  async function send(method, params = {}) {
    const request = { id: ++id, method, params, sessionId };
    child.stdio[3].write(JSON.stringify(request) + '\0');
    const response = await receive(message => message.id === request.id);
    if (response.error) throw Error(method + ': ' + response.error.message);
    return response.result;
  }
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
  ({ sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }));
  await send('Page.enable');
  const { errorText } = await send('Page.navigate', { url });
  if (errorText) throw Error(errorText);
  await receive(message => message.sessionId === sessionId && message.method === 'Page.loadEventFired');

  const results = [];
  for (const { file, route, width, height } of cases) {
    const shot = !!capture && !results.length;
    const args = [route, width, height, shot, cases.length === 1];
    const { exceptionDetails, result } = await send('Runtime.evaluate', {
      expression: '(' + inFrame + ')(' + measure + ', ...' + JSON.stringify(args) + ')',
      awaitPromise: true, returnByValue: true,
    });
    if (exceptionDetails) throw Error(file + ': ' + (exceptionDetails.exception?.description || exceptionDetails.text));
    const row = result.value;
    const overflow = row.scrollWidth > row.viewport;
    const pass = !row.errors.length && !overflow && !row.smallControls.length;
    results.push({ file, ...row, overflow, pass });
    if (shot) {
      const scale = Math.max(1, 500 / width);
      const clip = { x: 0, y: 0, width: Math.max(500, width),
        height: Math.ceil(Math.min(row.scrollHeight, 12000) * scale), scale: 2 };
      const { data } = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip });
      fs.writeFileSync(capture, Buffer.from(data, 'base64'), { flag: 'wx' });
    }
  }
  return results;
}

async function batch(chrome, pages, cases, shot, prior) {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'phone-check-'));
  const capture = shot && path.join(profile, 'capture.png');
  // Keep local reports private even from unrelated clients on the same host.
  const prefix = '/' + randomUUID();
  const server = http.createServer((req, res) => {
    if (req.method !== 'GET' || req.headers.host !== '127.0.0.1:' + server.address().port)
      return res.writeHead(403).end();
    const page = req.url.startsWith(prefix + '/') ? pages.get(req.url.slice(prefix.length)) : undefined;
    if (page === undefined) return res.writeHead(404).end();
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' });
    res.end(page);
  });
  let timer, child, closed;
  try {
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    const url = 'http://127.0.0.1:' + server.address().port + prefix + '/';
    child = spawn(chrome, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
      '--remote-debugging-pipe', '--user-data-dir=' + path.join(profile, 'browser'), 'about:blank'],
      { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
    closed = once(child, 'exit');
    const spawnErr = new Promise((_, reject) => child.once('error', reject));
    const results = await Promise.race([
      runCases(child, url, cases, capture),
      spawnErr,
      closed.then(() => { throw Error('Chrome exited before reporting'); }),
      once(child.stdio[3], 'error').then(([error]) => {
        if (error && (error.code === 'EPIPE' || error.code === 'ECONNRESET'))
          throw Error('Chrome exited before reporting');
        throw error;
      }),
      new Promise((_, reject) => { timer = setTimeout(() => reject(Error('Chrome timed out')), 60000); }),
    ]);
    if (shot) installScreenshot(capture, shot, prior);
    return results;
  } finally {
    clearTimeout(timer);
    server.close();
    server.closeAllConnections();
    try {
      if (child?.pid && child.exitCode === null && !child.signalCode) {
        child.stdio[3].end();
        child.stdio[4].resume();
        child.kill('SIGTERM');
        const force = setTimeout(() => child.kill('SIGKILL'), 3000);
        try { await closed; } finally { clearTimeout(force); }
      }
    } finally {
      fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
    }
  }
}

function options(args) {
  const values = new Map(), files = [];
  function usage() {
    throw Error('usage: phone-check.mjs <artifact.html> [more.html ...] [--width 375 --height 812 | --sizes 375x812,594x368] [--screenshot out.png] [--json]');
  }
  while (args.length) {
    const arg = args.shift();
    if (values.has(arg)) usage();
    if (arg === '--json') values.set(arg, true);
    else if (['--width', '--height', '--screenshot', '--sizes'].includes(arg)) {
      if (!args[0] || args[0].startsWith('--')) usage();
      values.set(arg, args.shift());
    } else if (!arg || arg.startsWith('--')) usage();
    else files.push(arg);
  }
  if (!files.length || (values.has('--sizes') && (values.has('--width') || values.has('--height')))) usage();
  const sizes = values.has('--sizes') ? values.get('--sizes').split(',').map(size => {
    if (!/^\d+x\d+$/.test(size)) usage();
    return size.split('x').map(Number);
  }) : [[Number(values.get('--width') ?? 375), Number(values.get('--height') ?? 812)]];
  for (const [w, h] of sizes) {
    if (!Number.isInteger(w) || w < 240 || w > 4096 || !Number.isInteger(h) || h < 1 || h > 4096) usage();
  }
  return { files, sizes, shot: values.get('--screenshot'), asJson: values.has('--json') };
}

async function main() {
  const { files, sizes, shot, asJson } = options(process.argv.slice(2));
  const pages = new Map([['/', '<!doctype html><meta charset="utf-8"><body style="margin:0">']]);
  const cases = [];
  const output = shot && checkDirectory(shot);
  const prior = output && outputStat(output, true);
  const dirs = new Map();
  for (const file of files) {
    if (!fs.existsSync(file)) throw Error('no such file: ' + file);
    const target = checkDirectory(file);
    if (prior && fs.realpathSync(target) === fs.realpathSync(output)) throw Error('Input and output must differ');
    const dir = path.dirname(target);
    if (!dirs.has(dir)) dirs.set(dir, dirs.size);
    const route = dirs.get(dir) + '/' + encodeURIComponent(path.basename(target));
    pages.set('/' + route, instrument(readRegular(target, 'utf8')));
    for (const [width, height] of sizes) cases.push({ file, route, width, height });
  }
  const chrome = findChrome();
  if (!chrome) throw Error('no Chrome/Chromium found — set PHONE_CHECK_CHROME to a browser binary');
  const results = await batch(chrome, pages, cases, output, prior);
  const pass = results.every(row => row.pass);
  if (asJson) console.log(JSON.stringify(results.length === 1 ? results[0] : { results, pass }, null, 2));
  else {
    for (const row of results) printRow(row, results.length > 1);
    if (shot) console.log('  screenshot: ' + path.resolve(shot));
  }
  if (!pass) process.exitCode = 1;
}

function printRow(result, multiple) {
  const { file, pass, overflow } = result;
  const viewport = multiple ? result.viewport + 'x' + result.height : result.viewport + 'px';
  console.log((pass ? 'PASS' : 'FAIL') + '  ' + file + '  (viewport ' + viewport + ' · page ' +
    result.scrollWidth + 'px wide · ' + result.scrollHeight + 'px tall)');
  for (const error of result.errors) console.log('  ✗ JavaScript error: ' + error);
  if (overflow) console.log('  ✗ body scrolls horizontally: ' + result.scrollWidth + 'px content in a ' + result.viewport + 'px viewport');
  for (const w of result.wide) console.log('  ' + (overflow ? '✗' : '⚠') + ' extends to ' + w.right + 'px outside a scroll container: ' + w.el);
  for (const c of result.smallControls) console.log('  ✗ form control under 16px (' + c.fontSize + ') zooms the page on iOS: ' + c.el);
}

if (isMain) await main().catch(error => {
  console.error('phone-check: ' + error.message);
  process.exitCode = 2;
});
