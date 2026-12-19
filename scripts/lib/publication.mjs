import fs from 'node:fs';
import path from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { attrValue } from './html-checks.mjs';
import { readRegular } from './local-files.mjs';

const rules = Object.entries(JSON.parse(fs.readFileSync(
  new URL('../../contracts/public-sensitivity.json', import.meta.url)
))).map(([kind, pattern]) => [kind, new RegExp(pattern, 'i')]);

// High-confidence publication guard, not a substitute for editorial review.
// Preserve matching locations without printing the matched string.
export function sensitive(html) {
  let text = html;
  for (let i = 0; i < 3; i++) {
    for (const [kind, pattern] of rules) {
      const index = text.search(pattern);
      if (index !== -1) return 'Sensitive ' + kind + ' near line ' + text.slice(0, index).split('\n').length;
    }
    const decoded = text.replace(/\\u([\da-f]{4})|\\x([\da-f]{2})|%([\da-f]{2})|&#x([\da-f]{1,6});?|&#(\d{1,7});?/gi,
      (raw, u, x, pct, hex, dec) => {
        const n = dec ? Number(dec) : parseInt(u || x || pct || hex, 16);
        return n <= 0x10ffff ? String.fromCodePoint(n) : raw;
      }).replaceAll('\\/', '/').replaceAll('&sol;', '/').replaceAll('&colon;', ':')
      .replaceAll('&period;', '.').replaceAll('&commat;', '@').replaceAll('&amp;', '&');
    if (decoded === text) break;
    text = decoded;
  }
  return '';
}

const fields = JSON.parse(fs.readFileSync(new URL('../../contracts/podcast-public.json', import.meta.url)));
export const pair = ['podcast-at-a-glance.html', 'annotated-transcript.html'];

// Offline signature checks only. A browser decode is still needed for damaged images.
export function checkImage(file, value) {
  if (/^https?:\/\//i.test(value)) {
    const url = new URL(value);
    if (!url.hostname || url.username || url.password) throw Error();
    return;
  }
  const name = decodeURIComponent(value);
  if (!name || name !== path.basename(name) || /[\\:\x00-\x1f]/.test(name) || /[?#]/.test(value)) throw Error();
  const src = path.join(path.dirname(file), name);
  const b = readRegular(src);
  if (/\.png$/i.test(name) && b.length >= 57 && b.toString('hex', 0, 16) === '89504e470d0a1a0a0000000d49484452'
      && b.readUInt32BE(16) && b.readUInt32BE(20) && b.includes('IDAT') && b.includes('IEND')) return;
  if (/\.jpe?g$/i.test(name) && b.length > 12 && b.toString('hex', 0, 3) === 'ffd8ff'
      && b.toString('hex', b.length - 2) === 'ffd9') return;
  if (/\.webp$/i.test(name) && b.length > 20 && b.toString('ascii', 0, 4) === 'RIFF'
      && b.readUInt32LE(4) + 8 === b.length && /^WEBPVP8[ LX]$/.test(b.toString('ascii', 8, 16))) return;
  throw Error();
}

function projected(row, keys) {
  return row && typeof row === 'object' && !Array.isArray(row) && Object.entries(row).every(([key, value]) =>
    keys.includes(key) && (key === 'hosts' || key === 'guests'
      ? Array.isArray(value) && value.every(item => typeof item === 'string')
      : value === null || typeof value !== 'object'));
}

function island(html) {
  const scripts = [...html.matchAll(/(<script\b[^>]*>)([\s\S]*?)<\/script>/gi)]
    .filter(m => attrValue(m[1], 'id') === 'episode-data');
  if (scripts.length !== 1 || attrValue(scripts[0][1], 'data-scope') !== 'public-v1'
      || attrValue(scripts[0][1], 'type') !== 'application/json') throw Error();
  const data = JSON.parse(scripts[0][2]);
  const { episode, ...root } = data;
  for (const [key, names] of Object.entries(fields.rows)) {
    if (!Array.isArray(root[key]) || !root[key].every(item =>
      (key === 'takeaways' && typeof item === 'string') || projected(item, names))) throw Error();
    delete root[key];
  }
  if (!projected(episode, fields.episode) || !projected(root, fields.root)
      || sensitive(JSON.stringify(data))) throw Error();
  return data;
}

export function checkPodcast(file, html) {
  const name = path.basename(file);
  if (!pair.includes(name) && !/episode-data|data-shape\s*=\s*["']podcast["']/i.test(html)) return;
  const other = pair.find(page => page !== name);
  const sibling = path.join(path.dirname(file), other);
  if (!pair.includes(name) || !fs.lstatSync(sibling).isFile()) throw Error();
  const peer = readRegular(sibling, 'utf8');
  if (sensitive(peer)) throw Error();
  if (!isDeepStrictEqual(island(html), island(peer))) throw Error();
  const pages = new Map([[name, html], [other, peer]]);
  const anchors = new Map();
  for (const [filename, page] of pages) {
    const ids = [...page.matchAll(/<[a-z][^>]*>/gi)].map(([tag]) => attrValue(tag, 'id')).filter(Boolean);
    anchors.set(filename, new Set(ids));
  }
  for (const [filename, page] of pages) {
    const links = [...page.matchAll(/<a\b[^>]*>/gi)].map(([tag]) => attrValue(tag, 'href'));
    if (!links.includes(filename === name ? other : name)) throw Error();
    for (const href of links) {
      if (/^(?:https?:\/\/|mailto:)/i.test(href)) continue;
      const [dest, ...parts] = href.split('#');
      const fragment = parts.length ? parts.join('#') : undefined;
      if (!href || (dest && !pages.has(dest))) throw Error();
      if (fragment !== undefined && !anchors.get(dest || filename).has(decodeURIComponent(fragment))) throw Error();
    }
  }
}
