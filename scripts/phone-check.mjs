#!/usr/bin/env node
// phone-check.mjs — measure an artifact at a TRUE phone viewport, stdlib only.
//
// Why this exists: `chrome --headless --window-size=375,…` does not give a
// 375px layout. Chrome clamps the window to ~500px and the screenshot is just
// cropped, so a page that overflows at 375 looks fine (2026-11-09: a document
// with squeezed tables passed the "resize to 375" check this way).
//
// How: a wrapper page holds the artifact in a <iframe width=375>. Media queries
// and layout inside the frame see a 375px viewport. Headless Chrome loads the
// wrapper with file access enabled, the wrapper measures the frame and writes
// the result into its own DOM, and this script reads it back via --dump-dom.
//
// Usage:
//   node scripts/phone-check.mjs <artifact.html> [--width 375] [--height 812] [--screenshot out.png] [--json]
//
// Exit codes: 0 ok · 1 runtime error, horizontal overflow or sub-16px form control · 2 usage /
// no browser / measurement failed.
//
// Browser discovery: PHONE_CHECK_CHROME, else OG_CARD_CHROME, else the same
// candidate probe as bin/og-card.mjs.

import fs from 'node:fs';
import { readRegular, outputStat, installScreenshot } from './lib/local-files.mjs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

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

if (isMain) {
  const args = process.argv.slice(2);
  const values = new Map();
  let file, invalid = false;
  while (args.length) {
    const arg = args.shift();
    if (values.has(arg)) invalid = true;
    else if (arg === '--json') values.set(arg, true);
    else if (['--width', '--height', '--screenshot'].includes(arg) && args[0] && !args[0].startsWith('--'))
      values.set(arg, args.shift());
    else if (!file && !arg.startsWith('--')) file = arg;
    else invalid = true;
  }
  const flag = name => values.get(name);
  const width = Number(flag('--width') ?? 375);
  const height = Number(flag('--height') ?? 812);
  const shot = flag('--screenshot');
  const asJson = values.has('--json');
  if (invalid || !file || !Number.isInteger(width) || width < 240 || width > 4096 ||
      !Number.isInteger(height) || height < 1 || height > 4096) {
    console.error('usage: phone-check.mjs <artifact.html> [--width 375] [--height 812] [--screenshot out.png] [--json]');
    process.exit(2);
  }
  if (!fs.existsSync(file)) {
    console.error(`phone-check: no such file: ${file}`);
    process.exit(2);
  }

  let source, prior;
  try {
    source = readRegular(file, 'utf8');
    if (shot) {
      prior = outputStat(shot, true);
      if (prior && fs.realpathSync(file) === fs.realpathSync(shot)) throw Error('Input and output must differ');
    }
  } catch (error) {
    console.error('phone-check: ' + error.message);
    process.exit(2);
  }
  const chrome = findChrome();
  if (!chrome) {
    console.error('phone-check: no Chrome/Chromium found — set PHONE_CHECK_CHROME to a browser binary');
    process.exit(2);
  }

  const MEASURE = `
    const errors = [];
    window.recordError = message => errors.push(message);
    const done = payload => document.getElementById('result').textContent =
      btoa(unescape(encodeURIComponent(JSON.stringify(payload))));
    const frame = document.getElementById('frame');
    frame.addEventListener('load', () => setTimeout(() => {
      try {
        if (!frame.contentDocument.querySelector('meta[name=task-page]')) throw Error('Artifact failed to load');
        done({ ...(${measure})(frame.contentWindow), errors });
      }
      catch (e) { done({ ok: false, error: String(e) }); }
    }, 300));
  `;

  const wrapper = (frameHeight, scale) => `<!doctype html>
  <html lang="en"><head><meta charset="utf-8"><title>phone-check</title>
  <style>html,body{margin:0;background:#fff}iframe{border:0;display:block;transform-origin:0 0;transform:scale(${scale})}pre{display:none}</style>
  </head><body>
  <iframe id="frame" width="${width}" height="${frameHeight}" src="artifact.html"></iframe>
  <pre id="result"></pre>
  <script>${MEASURE}</script>
  </body></html>`;

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'phone-check-'));
  const wrapperPath = path.join(tmpDir, 'wrapper.html');
  const base = [
    '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
    '--allow-file-access-from-files', `--user-data-dir=${path.join(tmpDir, 'profile')}`,
  ];
  const run = (extra) => execFileSync(chrome, [...base, ...extra, pathToFileURL(wrapperPath).href], {
    encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 60_000, maxBuffer: 64 * 1024 * 1024,
  });

  let result;
  try {
    const baseURL = pathToFileURL(path.resolve(file)).href;
    const page = instrument(source).replace('<meta name="task-page">',
      () => '<base href="' + baseURL.replaceAll('&', '&amp;') + '"><meta name="task-page">');
    fs.writeFileSync(path.join(tmpDir, 'artifact.html'), page);
    fs.writeFileSync(wrapperPath, wrapper(height, 1));
    const dom = run(['--window-size=800,900', '--virtual-time-budget=5000', '--dump-dom']);
    const encoded = dom.match(/<pre id="result">([^<]*)<\/pre>/)?.[1] ?? '';
    if (!encoded) throw new Error('the wrapper produced no measurement (frame did not load?)');
    result = JSON.parse(Buffer.from(encoded, 'base64').toString('utf8'));
    if (!result.ok) throw new Error(result.error);

    if (shot) {
      // Second pass: frame as tall as the page, scaled so 375 CSS px fill the
      // 500px minimum window. Rendered at 2x for legible crops.
      const scale = Math.max(1, 500 / width);
      const frameHeight = Math.min(result.scrollHeight, 12000);
      fs.writeFileSync(wrapperPath, wrapper(frameHeight, scale));
      const output = path.join(tmpDir, 'capture.png');
      run([
        `--window-size=${Math.max(500, width)},${Math.ceil(frameHeight * scale)}`, '--force-device-scale-factor=2',
        '--virtual-time-budget=5000', `--screenshot=${output}`,
      ]);
      installScreenshot(output, shot, prior);
    }
  } catch (e) {
    console.error(`phone-check: ${e.message}`);
    process.exitCode = 2;
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true, maxRetries: 5 });
  }
  if (process.exitCode === 2) process.exit(2);

  const overflow = result.scrollWidth > result.viewport;
  const failed = result.errors.length > 0 || overflow || result.smallControls.length > 0;
  if (asJson) {
    console.log(JSON.stringify({ file, ...result, overflow, pass: !failed }, null, 2));
  } else {
    console.log(`${failed ? 'FAIL' : 'PASS'}  ${file}  (viewport ${result.viewport}px · page ${result.scrollWidth}px wide · ${result.scrollHeight}px tall)`);
    for (const error of result.errors) console.log('  ✗ JavaScript error: ' + error);
    if (overflow) console.log(`  ✗ body scrolls horizontally: ${result.scrollWidth}px content in a ${result.viewport}px viewport`);
    for (const w of result.wide) console.log(`  ${overflow ? '✗' : '⚠'} extends to ${w.right}px outside a scroll container: ${w.el}`);
    for (const c of result.smallControls) console.log(`  ✗ form control under 16px (${c.fontSize}) zooms the page on iOS: ${c.el}`);
    if (shot) console.log(`  screenshot: ${path.resolve(shot)}`);
  }
  process.exit(failed ? 1 : 0);
}
