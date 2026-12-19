import fs from 'node:fs';
import path from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { attrValue } from './html-checks.mjs';
import { readRegular } from './local-files.mjs';

const SENSITIVITY = JSON.parse(fs.readFileSync(
  new URL('../../contracts/public-sensitivity.json', import.meta.url)
));

function compileRules(entries) {
  return (entries || []).map(entry => ({
    kind: entry.kind,
    stripUrls: Boolean(entry.stripUrls),
    regex: new RegExp(entry.pattern, entry.caseSensitive ? '' : 'i'),
  }));
}

const FAIL_RULES = compileRules(SENSITIVITY.rules);
const WARN_RULES = compileRules(SENSITIVITY.warnings);

// Every HTML5 named reference that a browser shows as ASCII or as white space,
// grouped by what it expands to. Names are case-sensitive. References that expand
// to other characters (for example &tilde; U+02DC and &hyphen; U+2010) stay as
// text, as they do in bin/render-podcast's html.unescape reader.
const ENTITY_GROUPS = {
  '\t': 'Tab', '\n': 'NewLine', '!': 'excl', '"': 'QUOT quot', '#': 'num', '$': 'dollar',
  '%': 'percnt', '&': 'AMP amp', "'": 'apos', '(': 'lpar', ')': 'rpar', '*': 'ast midast',
  '+': 'plus', ',': 'comma', '.': 'period', '/': 'sol', ':': 'colon', ';': 'semi',
  '<': 'LT lt', '=': 'equals', '>': 'GT gt', '?': 'quest', '@': 'commat', '[': 'lbrack lsqb',
  '\\': 'bsol', ']': 'rbrack rsqb', '^': 'Hat', '_': 'UnderBar lowbar',
  '`': 'DiacriticalGrave grave', 'fj': 'fjlig', '{': 'lbrace lcub',
  '|': 'VerticalLine verbar vert', '}': 'rbrace rcub',
  '\u00a0': 'NonBreakingSpace nbsp', '\u2002': 'ensp', '\u2003': 'emsp', '\u2004': 'emsp13',
  '\u2005': 'emsp14', '\u2007': 'numsp', '\u2008': 'puncsp', '\u2009': 'ThinSpace thinsp',
  '\u200a': 'VeryThinSpace hairsp', '\u205f': 'MediumSpace', '\u205f\u200a': 'ThickSpace',
};
const NAMED_ENTITIES = new Map(Object.entries(ENTITY_GROUPS)
  .flatMap(([text, names]) => names.split(' ').map(name => [name, text])));
// The references a browser also accepts with no semicolon.
const LEGACY_ENTITY = /&(nbsp|amp|AMP|lt|LT|gt|GT|quot|QUOT)(?!;)/g;

function decodeStep(text) {
  return text
    .replace(/\\u\{([\da-f]{1,6})\}|\\u([\da-f]{4})|\\x([\da-f]{2})|%([\da-f]{2})|&#x([\da-f]{1,6});?|&#(\d{1,7});?/gi,
      (raw, uBrace, u, x, pct, hex, dec) => {
        const n = dec ? Number(dec) : parseInt(uBrace || u || x || pct || hex, 16);
        return Number.isFinite(n) && n <= 0x10ffff ? String.fromCodePoint(n) : raw;
      })
    .replaceAll('\\/', '/')
    .replace(/&([A-Za-z][A-Za-z\d]*);/g, (raw, name) => NAMED_ENTITIES.get(name) ?? raw)
    .replace(LEGACY_ENTITY, (raw, name) => NAMED_ENTITIES.get(name));
}

function stripUrls(text) {
  return text.replace(/https?:\/\/[^\s"'<>]+/gi, m => ' '.repeat(m.length));
}

function stripTagsAndComments(text) {
  return text.replace(/<!--[\s\S]*?-->|<[^>]+>/g, '');
}

function matchRuleSet(variants, rules, allowSet, seenKinds) {
  const hits = [];
  for (const variant of variants) {
    for (const rule of rules) {
      if (allowSet.has(rule.kind.toLowerCase()) || seenKinds.has(rule.kind)) continue;
      const hay = rule.stripUrls ? stripUrls(variant) : variant;
      const index = hay.search(rule.regex);
      if (index !== -1) {
        seenKinds.add(rule.kind);
        const line = hay.slice(0, index).split('\n').length;
        hits.push('Sensitive ' + rule.kind + ' near line ' + line);
      }
    }
  }
  return hits;
}

// High-confidence publication guard, not a substitute for editorial review.
// Preserve matching locations without printing the matched string.
export function scanSensitive(html, allow = []) {
  const allowSet = new Set([...allow].map(k => String(k).trim().toLowerCase()).filter(Boolean));
  const seenFail = new Set();
  const seenWarn = new Set();
  const fails = [];
  const warns = [];
  let text = String(html ?? '');
  for (let i = 0; i < 8; i++) {
    const stripped = stripTagsAndComments(text);
    const variants = stripped === text ? [text] : [text, stripped];
    fails.push(...matchRuleSet(variants, FAIL_RULES, allowSet, seenFail));
    warns.push(...matchRuleSet(variants, WARN_RULES, allowSet, seenWarn));
    const decoded = decodeStep(text);
    if (decoded === text) break;
    text = decoded;
  }
  return { fails, warns };
}

export function sensitive(html, allow = []) {
  return scanSensitive(html, allow).fails[0] || '';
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

function island(html, allow = []) {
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
      || sensitive(JSON.stringify(data), allow)) throw Error();
  return data;
}

export function checkPodcast(file, html, allow = []) {
  const name = path.basename(file);
  if (!pair.includes(name) && !/episode-data|data-shape\s*=\s*["']podcast["']/i.test(html)) return;
  const other = pair.find(page => page !== name);
  const sibling = path.join(path.dirname(file), other);
  if (!pair.includes(name) || !fs.lstatSync(sibling).isFile()) throw Error();
  const peer = readRegular(sibling, 'utf8');
  if (sensitive(peer, allow)) throw Error();
  if (!isDeepStrictEqual(island(html, allow), island(peer, allow))) throw Error();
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
