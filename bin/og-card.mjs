#!/usr/bin/env node
// og-card.mjs — generate a 1200×630 social card PNG for a render-as-html artifact,
// using the artifact's OWN title / og:description / design tokens, then (optionally)
// inject og:image + twitter:image into the artifact <head> so a hosted artifact
// unfurls with a real preview. Fixes the "published post lacked an og image" gap.
//
// Usage:
//   node bin/og-card.mjs <artifact.html> [--inject]
// Writes <artifact-dir>/<stem>.og.png (report-portal auto-detects this sibling).
// With --inject, also rewrites the artifact <head>: adds og:image=<stem>.og.png,
// twitter:image=<stem>.og.png, and upgrades twitter:card to summary_large_image.
// The tags carry the sibling's own filename, so the preview resolves wherever the
// page and card sit side by side (file://, the flat tailnet portal directory).
// report-portal `publish` rewrites both tags to og-card.<ext> in the PUBLIC copy
// only; never hand-edit the source to og-card.png.
//
// Browser discovery: set OG_CARD_CHROME to a browser binary to override the
// built-in candidate probe (useful off macOS or in CI).
//
// --no-screenshot: for tests/CI — skips browser resolution and the screenshot
// entirely but still performs --inject. Not part of the publish contract.

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import os from 'node:os';
import { pathToFileURL } from 'node:url';
import { readRegular, outputStat, install, installScreenshot } from '../scripts/lib/local-files.mjs';
import { attrValue, metadata, mapMeta } from '../scripts/lib/html-checks.mjs';

const file = process.argv[2];
const inject = process.argv.includes('--inject');
const noScreenshot = process.argv.includes('--no-screenshot');
if (!file || file.startsWith('--') || process.argv.slice(3).some(arg => !['--inject', '--no-screenshot'].includes(arg))) {
  console.error('usage: og-card.mjs <artifact.html> [--inject] [--no-screenshot]');
  process.exit(2);
}
let html, original;
try {
  if (inject) original = outputStat(file);
  html = readRegular(file, 'utf8');
} catch (error) {
  console.error('og-card: ' + error.message);
  process.exit(1);
}
const pick = (rx, d = '') => (html.match(rx)?.[1] ?? d).trim();
// Retain complete entities for a single decode by the card's HTML parser.
const esc = s => s.replace(/&(?!(?:#\d+|#x[\da-f]+|[a-z][a-z0-9]+);)/gi, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const head = html.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1];
if (inject && head == null) { console.error('og-card: missing head'); process.exit(1); }
const tags = metadata(head || '');
const keyOf = tag => (attrValue(tag, 'property') || attrValue(tag, 'name')).toLowerCase();
const valueOf = key => attrValue(tags.find(t => keyOf(t) === key) || '', 'content').trim();

const title = pick(/<title>([\s\S]*?)<\/title>/i, 'Untitled');
const desc = valueOf('og:description') || valueOf('description');
const kicker = valueOf('og:site_name') || 'render-as-html';
// tokens from :root (fall back to house reading-register values)
const tok = (name, d) => pick(new RegExp('--' + name + ':\\s*(#[0-9a-fA-F]{3,8})'), d);
const paper = tok('paper', '#faf6ef'), ink = tok('ink', '#1a1815'),
      accent = tok('accent', '#8a3a1a'), muted = tok('muted', '#736d62'), rule = tok('rule', '#d9d1c2');

const card = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{margin:0;box-sizing:border-box}
html,body{width:1200px;height:630px}
body{background:${paper};color:${ink};font-family:"Charter","Iowan Old Style",Palatino,Georgia,serif;padding:76px 84px;display:flex;flex-direction:column;justify-content:space-between}
.kick{font-family:ui-monospace,Menlo,monospace;font-size:20px;letter-spacing:.16em;text-transform:uppercase;color:${accent}}
h1{font-size:${title.length > 78 ? 54 : title.length > 52 ? 64 : 76}px;line-height:1.08;font-weight:700;letter-spacing:-.01em;max-width:1020px}
p{font-size:30px;line-height:1.4;color:${muted};max-width:1000px}
.rule{height:6px;width:120px;background:${accent};border-radius:3px;margin-bottom:30px}
.foot{font-family:ui-monospace,Menlo,monospace;font-size:19px;color:${muted};border-top:1px solid ${rule};padding-top:18px}
</style></head><body>
<div><div class="kick">${esc(kicker)}</div></div>
<div><div class="rule"></div><h1>${esc(title)}</h1></div>
<div class="foot">${esc([...desc].slice(0, 120).join(''))}</div>
</body></html>`;

// Per-artifact name so a shared reports dir doesn't collide (report-portal
// copies this to og-card.png inside each published slug dir).
const stem = path.basename(file).replace(/\.html?$/i, '');
const cardName = `${stem}.og.png`;
const out = path.join(path.dirname(path.resolve(file)), cardName);

import { findChrome } from '../scripts/phone-check.mjs';

if (!noScreenshot) {
  let prior;
  try { prior = outputStat(out, true); }
  catch (error) { console.error('og-card: ' + error.message); process.exit(1); }
  const chrome = findChrome(process.env.OG_CARD_CHROME);
  if (!chrome) {
    console.error('og-card: no Chrome/Chromium found — set OG_CARD_CHROME to a browser binary');
    process.exit(1);
  }
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'og-card-'));
  const tmp = path.join(tmpDir, 'card.html');
  const capture = path.join(tmpDir, 'capture.png');
  try {
    fs.writeFileSync(tmp, card);
    execFileSync(chrome, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
      '--no-first-run', '--user-data-dir=' + path.join(tmpDir, 'profile'),
      '--window-size=1200,630', '--screenshot=' + capture, pathToFileURL(tmp).href],
      { stdio: 'ignore', timeout: 60000 });
    installScreenshot(capture, out, prior);
    console.log('wrote ' + out);
  } catch (e) {
    console.error('og-card: screenshot failed: ' + e.message);
    process.exitCode = 1;
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true, maxRetries: 5 });
  }
  if (process.exitCode === 1) process.exit(1);
}

if (inject) {
  const local = encodeURIComponent(cardName);
  const remote = key => /^https?:\/\//i.test(valueOf(key)) ? valueOf(key) : '';
  const fallback = remote('og:image') || remote('twitter:image') || local;
  const required = new Map([
    ['og:image', remote('og:image') || fallback],
    ['twitter:image', remote('twitter:image') || fallback],
    ['twitter:card', 'summary_large_image'],
  ]);
  const tagFor = (key, value) =>
    `<meta ${key === 'og:image' ? 'property' : 'name'}="${key}" content="${esc(value).replace(/"/g, '&quot;')}">`;
  const seen = new Set();
  let updated = mapMeta(head, tag => {
    const key = keyOf(tag);
    if (!required.has(key)) return tag;
    if (seen.has(key)) return '';
    seen.add(key);
    return tagFor(key, required.get(key));
  });
  for (const [key, value] of required) if (!seen.has(key)) updated += '\n' + tagFor(key, value);
  if (updated !== head) {
    install(file, html.replace(/(<head\b[^>]*>)[\s\S]*?<\/head>/i, (_, start) => start + updated + '</head>'), original);
    console.log('Updated card metadata in ' + path.basename(file));
  } else console.log('og:image already present');
}
