#!/usr/bin/env node
// og-card.mjs — generate an editorial 1200×630 social card PNG for a render-as-html
// artifact using its own title, description, shape register, design tokens, and
// real content signals (embedded artwork/illo, podcast takeaways, last30days source
// bars, KPI metrics, or section outlines), then optionally inject og:image +
// twitter:image into <head>.
//
// Usage:
//   node bin/og-card.mjs <artifact.html> [--inject] [--theme light|dark] [--no-screenshot]
//
// Browser discovery: set OG_CARD_CHROME to override the built-in probe.

import fs from 'node:fs';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import os from 'node:os';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { readRegular, outputStat, install, installScreenshot, verifyUnchanged } from '../scripts/lib/local-files.mjs';
import { attrValue, metadata, mapMeta, FEATURES } from '../scripts/lib/html-checks.mjs';
import { findChrome } from '../scripts/phone-check.mjs';

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SHAPES = (() => {
  try {
    const data = JSON.parse(fs.readFileSync(path.join(REPO, 'contracts/shapes.json'), 'utf8'));
    return Object.fromEntries((data.shapes || []).map(s => [s.id, s]));
  } catch {
    return {};
  }
})();

const SHAPE_LABELS = {
  podcast: 'Podcast Briefing',
  last30days: 'Research Brief',
  dashboard: 'Dashboard',
  document: 'Document',
  editorial: 'Editorial',
  comparison: 'Comparison Matrix',
  'execution-log': 'Execution Log',
  'deck-review': 'Deck Review',
  timeline: 'Timeline',
  runbook: 'Runbook',
  'network-map': 'Network Map',
  'triage-board': 'Triage Board',
  developer: 'Code Review',
};

const FEATURE_LABELS = {
  search: 'Search',
  table: 'Tables',
  copy_as_prompt: 'Copy Prompt',
  sorting: 'Sort',
  filtering: 'Filters',
  local_storage: 'Saved State',
  drag: 'Drag & Drop',
  toggle: 'Controls',
  cross_highlight: 'Cross-Link',
};

const SOURCE_LABELS = {
  x: 'X',
  reddit: 'Reddit',
  youtube: 'YouTube',
  tiktok: 'TikTok',
  instagram: 'Instagram',
  grounding: 'Web',
  web: 'Web',
  hn: 'Hacker News',
  hackernews: 'Hacker News',
  github: 'GitHub',
  polymarket: 'Polymarket',
  bluesky: 'Bluesky',
  threads: 'Threads',
  linkedin: 'LinkedIn',
  substack: 'Substack',
  podcast: 'Podcasts',
  news: 'News',
  arxiv: 'arXiv',
  patents: 'Patents',
  sec: 'SEC',
  jobs: 'Hiring',
};

const HAS_DATA_VIZ = /<svg\b[^>]*viewBox=["']0\s+0\s+(?:[1-9]\d{2,}|[6-9]\d)\b|<div\b[^>]*class=["'][^"']*\b(?:bars|chart|spark|donut|plot|viz)\b|\bbarCell\s*\(/i;

const DARK_DEFAULTS = {
  paper: '#1a1815',
  paperTint: '#23201b',
  paperCard: '#26221c',
  ink: '#f0eee8',
  inkSoft: '#c9c3b6',
  muted: '#9a948a',
  rule: '#3b352c',
  ruleSoft: '#2e2922',
  accent: '#e0794f',
  accent2: '#d8a73a',
};

const LIGHT_DEFAULTS = {
  paper: '#faf6ef',
  paperTint: '#f3ede1',
  paperCard: '#fffdf9',
  ink: '#1a1815',
  inkSoft: '#4a443c',
  muted: '#6f695f',
  rule: '#d9d1c2',
  ruleSoft: '#ebe4d6',
  accent: '#8a3a1a',
  accent2: '#c2901a',
};

// Retain complete entities for a single decode by the card's HTML parser.
const esc = s => String(s ?? '')
  .replace(/&(?!(?:#\d+|#x[\da-f]+|[a-z][a-z0-9]+);)/gi, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;');

const escAttr = s => esc(s).replace(/"/g, '&quot;');

function decodeBasic(s) {
  return String(s ?? '')
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([\da-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&nbsp;/gi, ' ')
    .replace(/&mdash;/gi, '—')
    .replace(/&ndash;/gi, '–')
    .replace(/&hellip;/gi, '…')
    .replace(/&middot;/gi, '·');
}

function stripTags(s) {
  return decodeBasic(String(s ?? '').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
}

export function truncateWords(text, maxChars) {
  const clean = decodeBasic(String(text ?? '')).replace(/\s+/g, ' ').trim();
  const chars = [...clean];
  if (chars.length <= maxChars) return clean;
  const slice = chars.slice(0, maxChars - 1).join('');
  const cut = slice.lastIndexOf(' ');
  const trimmed = (cut > maxChars * 0.55 ? slice.slice(0, cut) : slice).replace(/[,;:\-—–.\s]+$/, '');
  return trimmed + '…';
}

function formatDuration(seconds) {
  const sec = Number(seconds);
  if (!Number.isFinite(sec) || sec <= 0) return '';
  const mins = Math.round(sec / 60);
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}

function safeRasterDataUri(src) {
  const s = String(src ?? '').trim();
  if (!/^data:image\/(?:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$/i.test(s)) return '';
  return s.replace(/\s+/g, '');
}

function extractEpisodeData(html) {
  const m = html.match(/<script\b[^>]*\bid=["']episode-data["'][^>]*>([\s\S]*?)<\/script>/i);
  if (!m) return null;
  try {
    const data = JSON.parse(m[1]);
    return data && typeof data === 'object' ? data : null;
  } catch {
    return null;
  }
}

function extractEmbeddedRaster(html, episodeData) {
  // 1. Prefer structured episode-data illo artwork when present.
  if (episodeData?.illo && typeof episodeData.illo === 'object') {
    const src = safeRasterDataUri(episodeData.illo.src);
    if (src.length > 4000) {
      return {
        src,
        caption: truncateWords(episodeData.illo.caption || '', 96),
        credit: truncateWords(episodeData.illo.credit || '', 36),
      };
    }
  }
  // 2. Otherwise look for a substantial inline data:image raster <img> in body markup.
  //    Prefer an enclosing <figure>'s <figcaption> over <img alt> for the visible card caption.
  const body = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
  for (const fig of body.matchAll(/<figure\b[^>]*>([\s\S]*?)<\/figure>/gi)) {
    const inner = fig[1];
    for (const m of inner.matchAll(/<img\b[^>]*>/gi)) {
      const tag = m[0];
      const src = safeRasterDataUri(attrValue(tag, 'src'));
      if (src.length > 4000) {
        const figcap = stripTags((inner.match(/<figcaption\b[^>]*>([\s\S]*?)<\/figcaption>/i) || [])[1] || '');
        const rawCap = figcap || attrValue(tag, 'alt') || '';
        return {
          src,
          caption: truncateWords(rawCap, 96),
          credit: '',
        };
      }
    }
  }
  for (const m of body.matchAll(/<img\b[^>]*>/gi)) {
    const tag = m[0];
    const src = safeRasterDataUri(attrValue(tag, 'src'));
    if (src.length > 4000) {
      return {
        src,
        caption: truncateWords(attrValue(tag, 'alt') || '', 96),
        credit: '',
      };
    }
  }
  return null;
}

// "Episode — Show" (also with an en dash, hyphen, pipe or colon) becomes "Episode".
function stripShowSuffix(title, show) {
  const t = String(title ?? '').trim();
  const name = String(show ?? '').trim();
  if (!t || !name) return t;
  const tail = new RegExp('\\s+[—–|:-]\\s+' + name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\s*$', 'i');
  return t.replace(tail, '').trim() || t;
}

function extractPodcastDom(html) {
  const body = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>|<style\b[^>]*>[\s\S]*?<\/style>/gi, '');
  const takeaways = [];
  for (const m of body.matchAll(/<article\b[^>]*class=["'][^"']*\btakeaway-tile\b[^"']*["'][^>]*>([\s\S]*?)<\/article>/gi)) {
    const p = (m[1].match(/<p\b[^>]*>([\s\S]*?)<\/p>/i) || [])[1] || m[1];
    const text = stripTags(p).replace(/^\d{1,2}\s+/, '').trim();
    if (text.length >= 12) {
      takeaways.push(truncateWords(text, 88));
      if (takeaways.length >= 3) break;
    }
  }
  const kickerRaw = stripTags((body.match(/<p\b[^>]*class=["'][^"']*\bkicker\b[^"']*["'][^>]*>([\s\S]*?)<\/p>/i) || [])[1] || '');
  const metaRow = stripTags((body.match(/<p\b[^>]*class=["'][^"']*\bmeta-row\b[^"']*["'][^>]*>([\s\S]*?)<\/p>/i) || [])[1] || '');
  const kickerParts = kickerRaw.split(/\s*[·|]\s*/).filter(Boolean);
  const showName = kickerParts[0] || '';
  const durPart = kickerParts.find(p => /\b\d+\s*(?:h|hr|m|min)\b/i.test(p)) || '';
  const metaParts = metaRow.split(/\s*[·|]\s*/).filter(Boolean);
  // The briefing masthead puts the date in the kicker and the people in pills;
  // older pages used a meta row for both.
  const datePart = [...metaParts, ...kickerParts.slice(1)].find(p => /\b20\d{2}\b/.test(p)) || '';
  const pills = [...body.matchAll(/<li\b[^>]*class=["'][^"']*\bperson-pill\b[^"']*["'][^>]*>\s*<span\b[^>]*>([\s\S]*?)<\/span>([\s\S]*?)<\/li>/gi)]
    .map(m => `${stripTags(m[2]).trim()} (${stripTags(m[1]).trim().toLowerCase()})`);
  const people = (pills.length ? pills : metaParts.filter(p => p !== datePart)).join('  ·  ');
  return { takeaways, showName, duration: durPart, date: datePart, byline: people };
}

function extractLast30DaysSignals(html) {
  const rows = [];
  const seen = new Set();
  // Map data-filter="id" data-name="Label" for nice source names.
  const nameMap = { ...SOURCE_LABELS };
  for (const m of html.matchAll(/<button\b[^>]*data-filter=["']([^"']+)["'][^>]*>/gi)) {
    const tag = m[0];
    const id = attrValue(tag, 'data-filter').toLowerCase();
    const label = attrValue(tag, 'data-name').trim();
    if (id && label) nameMap[id] = label;
  }

  for (const m of html.matchAll(/<div\b[^>]*class=["'][^"']*\bbar-row\b[^"']*["'][^>]*>([\s\S]*?)<\/div>\s*<\/div>/gi)) {
    const chunk = m[1];
    const label = stripTags((chunk.match(/class=["'][^"']*\bbar-lbl\b[^"']*["'][^>]*>([\s\S]*?)<\/span>/i) || [])[1] || '');
    const countRaw = stripTags((chunk.match(/class=["'][^"']*\bbar-val\b[^"']*["'][^>]*>([\s\S]*?)<\/span>/i) || [])[1] || '');
    const numMatch = countRaw.match(/\d[\d,]*/);
    const count = numMatch ? Number(numMatch[0].replace(/,/g, '')) : 0;
    if (label && count > 0 && !seen.has(label.toLowerCase())) {
      seen.add(label.toLowerCase());
      rows.push({ label: truncateWords(label, 22), count });
    }
  }
  if (!rows.length) {
    // Count evidence items carrying data-src="..." (v5 last30days brief markup).
    const body = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>|<style\b[^>]*>[\s\S]*?<\/style>/gi, '');
    const counts = new Map();
    for (const m of body.matchAll(/\bdata-src=["']([^"']+)["']/gi)) {
      const id = m[1].trim().toLowerCase();
      if (!id || id === 'all') continue;
      counts.set(id, (counts.get(id) || 0) + 1);
    }
    for (const [id, count] of counts.entries()) {
      const label = nameMap[id] || (id.charAt(0).toUpperCase() + id.slice(1));
      rows.push({ label: truncateWords(label, 22), count });
    }
  }
  if (!rows.length) {
    // Fallback: extract source filter buttons ("Reddit (14)")
    for (const m of html.matchAll(/<button\b[^>]*data-src=["']([^"']+)["'][^>]*>([\s\S]*?)<\/button>/gi)) {
      const id = m[1].trim();
      if (!id || id === 'all') continue;
      const text = stripTags(m[2]);
      const nm = text.match(/(\d[\d,]*)/);
      const count = nm ? Number(nm[1].replace(/,/g, '')) : 1;
      const label = text.replace(/\s*\(?\d[\d,]*\)?\s*$/, '').trim() || id;
      if (label && !seen.has(id.toLowerCase())) {
        seen.add(id.toLowerCase());
        rows.push({ label: truncateWords(label, 22), count });
      }
    }
  }
  rows.sort((a, b) => b.count - a.count);
  const totalItems = rows.reduce((a, b) => a + b.count, 0);
  const isoWindow = html.match(/\b(20\d{2}-\d{2}-\d{2}\s*(?:→|–|-|to)\s*20\d{2}-\d{2}-\d{2})\b/i);
  const proseWindow = html.match(/\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}\s*(?:to|–|-|→)\s*(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+)?\d{1,2},?\s*20\d{2})\b/i);
  const regMatch = html.match(/class=["'][^"']*\bregister\b[^"']*["'][^>]*>([\s\S]*?)<\/span>/i);
  return {
    sources: rows.slice(0, 5),
    totalItems,
    window: (isoWindow?.[1] || proseWindow?.[1] || '').replace(/\s+/g, ' '),
    register: regMatch ? stripTags(regMatch[1]) : '',
  };
}

function extractMetrics(html) {
  const body = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>|<style\b[^>]*>[\s\S]*?<\/style>/gi, '');
  const metrics = [];
  const seen = new Set();
  const rx = /<(?:div|article|section)\b[^>]*class=["'][^"']*\b(?:kpi|stat|metric|tile)\b[^"']*["'][^>]*>([\s\S]{10,450}?)<\/(?:div|article|section)>/gi;
  for (const m of body.matchAll(rx)) {
    const block = m[1];
    const lbl = stripTags((block.match(/class=["'][^"']*\b(?:kpi-label|stat-label|t-label|tile-label|label|lbl|k)\b[^"']*["'][^>]*>([\s\S]*?)<\/[a-z]+>/i) || [])[1] || '');
    const val = stripTags((block.match(/class=["'][^"']*\b(?:kpi-val|stat-val|t-value|tile-val|val|value|num|big|v)\b[^"']*["'][^>]*>([\s\S]*?)<\/[a-z]+>/i) || [])[1] || '');
    const sub = stripTags((block.match(/class=["'][^"']*\b(?:t-sub|kpi-sub|stat-sub|sub)\b[^"']*["'][^>]*>([\s\S]*?)<\/[a-z]+>/i) || [])[1] || '');
    if (lbl && lbl.length <= 36 && !seen.has(lbl.toLowerCase())) {
      if (val && val.length <= 24) {
        seen.add(lbl.toLowerCase());
        metrics.push({ label: truncateWords(lbl, 26), value: truncateWords(val, 18), sub: truncateWords(sub, 26) });
      } else if (sub && sub.length <= 32) {
        seen.add(lbl.toLowerCase());
        metrics.push({ label: truncateWords(lbl, 26), value: 'Live', sub: truncateWords(sub, 26) });
      }
      if (metrics.length >= 4) return metrics;
    }
  }
  return metrics;
}

function extractHeadings(html) {
  const body = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>|<style\b[^>]*>[\s\S]*?<\/style>/gi, '');
  const out = [];
  const seen = new Set();
  let total = 0;
  for (const m of body.matchAll(/<h2\b[^>]*>([\s\S]*?)<\/h2>/gi)) {
    const raw = m[1];
    if (/\$\{/.test(raw)) continue;
    const text = stripTags(raw).replace(/^\d+[.\s·—–-]+/, '').trim();
    if (text.length >= 6 && !/^slide title$/i.test(text) && !seen.has(text.toLowerCase())) {
      seen.add(text.toLowerCase());
      total += 1;
      if (out.length < 3) out.push(truncateWords(text, 74));
    }
  }
  return { items: out, total };
}

function extractThesis(html, episodeData) {
  if (episodeData?.bottom_line) return truncateWords(episodeData.bottom_line, 150);
  const m = html.match(/<(?:blockquote|p|div)\b[^>]*class=["'][^"']*\b(?:thesis-quote|thesis|lede|dek|bottom-line)\b[^"']*["'][^>]*>([\s\S]*?)<\/(?:blockquote|p|div)>/i);
  return m ? truncateWords(stripTags(m[1]), 150) : '';
}

function shapeEmblemSvg(shape, accent, accent2, rule, { wide = false } = {}) {
  const w = wide ? 340 : 120;
  const h = wide ? 116 : 64;
  const common = `width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none" aria-hidden="true"`;
  if (shape === 'podcast') {
    const bars = wide
      ? [22, 42, 68, 36, 86, 56, 30, 74, 48, 92, 62, 34, 78, 44, 58, 28, 66, 38, 24]
      : [18, 34, 52, 28, 56, 42, 24, 48, 30];
    const step = wide ? 17 : 12;
    const bw = wide ? 9 : 6;
    return `<svg ${common}>${bars.map((bh, i) =>
      `<rect x="${10 + i * step}" y="${(h - bh) / 2}" width="${bw}" height="${bh}" rx="${bw / 2}" fill="${i % 3 === 1 ? accent2 : accent}" opacity="${i % 2 ? '0.9' : '0.42'}"/>`
    ).join('')}</svg>`;
  }
  if (shape === 'network-map') {
    if (wide) {
      return `<svg ${common}>
        <line x1="42" y1="86" x2="128" y2="30" stroke="${rule}" stroke-width="2.5"/>
        <line x1="128" y1="30" x2="226" y2="46" stroke="${accent}" stroke-width="2.5"/>
        <line x1="128" y1="30" x2="168" y2="90" stroke="${rule}" stroke-width="2.5"/>
        <line x1="226" y1="46" x2="298" y2="26" stroke="${rule}" stroke-width="2.5"/>
        <line x1="168" y1="90" x2="282" y2="88" stroke="${accent2}" stroke-width="2.5"/>
        <line x1="226" y1="46" x2="282" y2="88" stroke="${rule}" stroke-width="2.5"/>
        <circle cx="128" cy="30" r="14" fill="${accent}"/>
        <circle cx="42" cy="86" r="10" fill="${accent2}"/>
        <circle cx="226" cy="46" r="12" fill="${accent}" opacity="0.72"/>
        <circle cx="168" cy="90" r="9" fill="${accent2}" opacity="0.82"/>
        <circle cx="298" cy="26" r="8" fill="${rule}"/>
        <circle cx="282" cy="88" r="10" fill="${accent}" opacity="0.5"/>
      </svg>`;
    }
    return `<svg ${common}>
      <line x1="20" y1="48" x2="54" y2="18" stroke="${rule}" stroke-width="2"/>
      <line x1="54" y1="18" x2="96" y2="34" stroke="${rule}" stroke-width="2"/>
      <line x1="54" y1="18" x2="68" y2="50" stroke="${accent}" stroke-width="2"/>
      <circle cx="54" cy="18" r="8" fill="${accent}"/>
      <circle cx="20" cy="48" r="6" fill="${accent2}"/>
      <circle cx="96" cy="34" r="6.5" fill="${accent}" opacity="0.65"/>
      <circle cx="68" cy="50" r="5" fill="${accent2}" opacity="0.8"/>
    </svg>`;
  }
  if (['dashboard', 'comparison', 'execution-log', 'last30days', 'triage-board'].includes(shape)) {
    if (wide) {
      const cols = [44, 72, 58, 96, 84, 62, 78, 102, 68, 52];
      return `<svg ${common}>
        <line x1="12" y1="${h - 10}" x2="${w - 12}" y2="${h - 10}" stroke="${rule}" stroke-width="1.5"/>
        ${cols.map((ch, i) =>
          `<rect x="${18 + i * 31}" y="${h - 12 - ch}" width="20" height="${ch}" rx="4" fill="${i === 7 ? accent : i === 3 ? accent2 : rule}" opacity="${i === 7 || i === 3 ? '0.92' : '0.72'}"/>`
        ).join('')}
      </svg>`;
    }
    const widths = [96, 74, 54, 36];
    return `<svg ${common}>${widths.map((bw, i) =>
      `<rect x="6" y="${8 + i * 14}" width="${bw}" height="7" rx="3.5" fill="${i === 0 ? accent : i === 1 ? accent2 : rule}"/>`
    ).join('')}</svg>`;
  }
  if (wide) {
    return `<svg ${common}>
      <rect x="14" y="16" width="210" height="12" rx="4" fill="${accent}" opacity="0.88"/>
      <rect x="14" y="42" width="304" height="8" rx="4" fill="${rule}"/>
      <rect x="14" y="62" width="276" height="8" rx="4" fill="${rule}"/>
      <rect x="14" y="82" width="188" height="8" rx="4" fill="${accent2}" opacity="0.85"/>
    </svg>`;
  }
  return `<svg ${common}>
    <rect x="8" y="8" width="96" height="7" rx="3" fill="${accent}" opacity="0.88"/>
    <rect x="8" y="23" width="78" height="6" rx="3" fill="${rule}"/>
    <rect x="8" y="36" width="88" height="6" rx="3" fill="${rule}"/>
    <rect x="8" y="49" width="58" height="6" rx="3" fill="${accent2}" opacity="0.85"/>
  </svg>`;
}

export function buildCardHtml(html, { theme = 'light' } = {}) {
  const pick = (rx, d = '') => (html.match(rx)?.[1] ?? d).trim();
  const head = html.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1] || '';
  const tags = metadata(head);
  const keyOf = tag => (attrValue(tag, 'property') || attrValue(tag, 'name')).toLowerCase();
  const valueOf = key => attrValue(tags.find(t => keyOf(t) === key) || '', 'content').trim();

  const episodeData = extractEpisodeData(html);
  const ep = episodeData?.episode || null;

  const htmlTag = html.match(/<html\b[^>]*>/i)?.[0] || '';
  const declaredShape = attrValue(htmlTag, 'data-shape').toLowerCase();
  const shape = declaredShape || (ep ? 'podcast' : '');
  const shapeMeta = SHAPES[shape] || null;
  const register = shapeMeta?.register || 'reading';
  const isInstrument = register === 'instrument';

  const podDom = shape === 'podcast' && !ep ? extractPodcastDom(html) : null;

  // Podcast pages: the eyebrow already names the show, so the title is the clean
  // episode title, never "<episode> — <show>".
  const showName = ep?.podcast_title || podDom?.showName || '';
  const episodeTitle = shape === 'podcast' ? stripShowSuffix(ep?.short_title || ep?.title, showName) : '';
  const pageTitle = valueOf('og:title') || ep?.short_title || ep?.title || pick(/<title>([\s\S]*?)<\/title>/i, 'Untitled');
  const rawTitle = episodeTitle || (shape === 'podcast' ? stripShowSuffix(pageTitle, showName) : pageTitle);
  const title = truncateWords(rawTitle, 92);
  const rawDesc = valueOf('og:description') || valueOf('description') || ep?.description || '';
  const desc = truncateWords(rawDesc, 145);
  const rawKicker = valueOf('og:site_name') || ep?.podcast_title || '';
  const kicker = truncateWords(
    (rawKicker && rawKicker.toLowerCase() !== 'render-as-html')
      ? rawKicker
      : (ep?.podcast_title || podDom?.showName || rawKicker || 'render-as-html'),
    42
  );
  const shapeBadge = SHAPE_LABELS[shape] || (shape ? shape.replace(/-/g, ' ') : 'HTML Artifact');

  const isDark = theme === 'dark';
  const base = isDark ? DARK_DEFAULTS : LIGHT_DEFAULTS;
  const tok = (name, d) => {
    if (isDark) return d;
    return pick(new RegExp('--' + name + ':\\s*(#[0-9a-fA-F]{3,8})'), d);
  };
  const paper = tok('paper', base.paper);
  const paperTint = tok('paper-tint', base.paperTint);
  const paperCard = tok('paper-card', base.paperCard);
  const ink = tok('ink', base.ink);
  const inkSoft = tok('ink-soft', base.inkSoft);
  const muted = tok('muted', base.muted);
  const rule = tok('rule', base.rule);
  const ruleSoft = tok('rule-soft', base.ruleSoft);
  const accent = tok('accent', base.accent);
  const accent2 = tok('accent-2', base.accent2);

  // Build sub-byline / secondary badge
  const metaPills = [];
  let byline = '';
  if (ep) {
    const guests = Array.isArray(ep.guests) ? ep.guests.filter(Boolean) : [];
    const hosts = Array.isArray(ep.hosts) ? ep.hosts.filter(Boolean) : [];
    if (guests.length) byline = 'with ' + guests.join(', ');
    if (hosts.length) byline += (byline ? '  ·  ' : '') + hosts.join(', ');
    const dur = formatDuration(ep.duration_seconds);
    if (dur) metaPills.push(dur);
    if (ep.published_at) metaPills.push(String(ep.published_at).slice(0, 10));
  } else if (podDom) {
    if (podDom.byline) byline = podDom.byline;
    if (podDom.duration) metaPills.push(podDom.duration);
    if (podDom.date) metaPills.push(podDom.date);
  }

  const l30 = shape === 'last30days' ? extractLast30DaysSignals(html) : null;
  if (l30?.window) metaPills.push(l30.window);
  if (l30?.register && !/standard/i.test(l30.register)) metaPills.push(l30.register);

  // Detected interactive features for footer colophon (skip tiny UI icon SVGs)
  const detectedFeatures = [];
  if (HAS_DATA_VIZ.test(html)) detectedFeatures.push('Charts');
  for (const [k, rx] of Object.entries(FEATURES)) {
    if (FEATURE_LABELS[k] && rx.test(html)) detectedFeatures.push(FEATURE_LABELS[k]);
  }
  const footerChips = detectedFeatures.slice(0, 4);

  // Build right-column focal panel (priority: embedded artwork -> shape-specific visual -> highlights)
  const artwork = extractEmbeddedRaster(html, episodeData);
  const jsonTakeaways = Array.isArray(episodeData?.takeaways)
    ? episodeData.takeaways.map(t => truncateWords(typeof t === 'string' ? t : t?.text || '', 86)).filter(Boolean).slice(0, 3)
    : [];
  const takeaways = jsonTakeaways.length ? jsonTakeaways : (podDom?.takeaways || []);
  const takeawayCount = Array.isArray(episodeData?.takeaways) ? episodeData.takeaways.length : takeaways.length;
  const metrics = isInstrument ? extractMetrics(html) : [];
  const headingInfo = extractHeadings(html);
  const headings = headingInfo.items;
  const thesis = extractThesis(html, episodeData);

  let rightPanel = '';
  let layoutMode = 'split';

  if (artwork) {
    rightPanel = `
      <div class="art-frame">
        <div class="art-img-wrap">
          <img src="${artwork.src}" alt="" />
        </div>
        ${artwork.caption ? `
          <div class="art-cap">
            <div class="art-cap-text">${esc(artwork.caption)}</div>
          </div>` : ''}
      </div>`;
  } else if (l30 && l30.sources.length >= 2) {
    const maxCount = Math.max(...l30.sources.map(s => s.count), 1);
    const total = l30.totalItems || l30.sources.reduce((a, b) => a + b.count, 0);
    rightPanel = `
      <div class="panel-card">
        <div class="panel-head">
          <span>Source Signal</span>
          <span class="panel-meta">${total} items</span>
        </div>
        <div class="bars">
          ${l30.sources.map((s, i) => `
            <div class="bar-item">
              <div class="bar-row-top">
                <span class="bar-name">${esc(s.label)}</span>
                <span class="bar-num">${s.count}</span>
              </div>
              <div class="bar-track">
                <div class="bar-fill" style="width:${Math.max(10, Math.round((s.count / maxCount) * 100))}%;background:${i === 0 ? accent : i === 1 ? accent2 : inkSoft}"></div>
              </div>
            </div>`).join('')}
        </div>
        ${thesis ? `<div class="panel-quote">${esc(truncateWords(thesis, 105))}</div>` : ''}
      </div>`;
  } else if (takeaways.length >= 2) {
    rightPanel = `
      <div class="panel-card">
        <div class="panel-head">
          <span>Key Takeaways</span>
          <span class="panel-meta">${takeawayCount} notes</span>
        </div>
        <ol class="takeaway-list">
          ${takeaways.map((t, i) => `
            <li><span class="num">0${i + 1}</span><span>${esc(t)}</span></li>`).join('')}
        </ol>
      </div>`;
  } else if (metrics.length >= 2) {
    rightPanel = `
      <div class="panel-card">
        <div class="panel-head">
          <span>Live Snapshot</span>
          <span class="panel-meta">${esc(shapeBadge)}</span>
        </div>
        <div class="kpi-grid">
          ${metrics.map((m, i) => `
            <div class="kpi-box">
              <div class="kpi-l">${esc(m.label)}</div>
              <div class="kpi-v" style="color:${i === 0 ? accent : ink}">${esc(m.value)}</div>
              ${m.sub ? `<div class="kpi-s">${esc(m.sub)}</div>` : ''}
            </div>`).join('')}
        </div>
        <div class="panel-emblem">${shapeEmblemSvg(shape, accent, accent2, rule, { wide: true })}</div>
      </div>`;
  } else if (headings.length >= 2) {
    rightPanel = `
      <div class="panel-card">
        <div class="panel-head">
          <span>Inside</span>
          <span class="panel-meta">${esc(shapeBadge)}</span>
        </div>
        <ol class="takeaway-list">
          ${headings.map((h, i) => `
            <li><span class="num">0${i + 1}</span><span>${esc(h)}</span></li>`).join('')}
        </ol>
        <div class="panel-foot-row">
          <span class="panel-foot-tag">${headingInfo.total} sections</span>
          ${shapeEmblemSvg(shape, accent, accent2, rule)}
        </div>
      </div>`;
  } else {
    layoutMode = 'poster';
    rightPanel = `
      <div class="panel-card poster-card">
        <div class="panel-head">
          <span>${esc(shapeBadge)}</span>
          <span class="panel-meta">Interactive</span>
        </div>
        <div class="poster-motif">${shapeEmblemSvg(shape, accent, accent2, rule, { wide: true })}</div>
        ${thesis ? `<div class="panel-quote">${esc(truncateWords(thesis, 130))}</div>` : ''}
      </div>`;
  }

  const titleLen = [...title].length;
  const titleSize = titleLen > 56 ? 44 : titleLen > 40 ? 50 : titleLen > 26 ? 58 : 64;
  const displayFont = isInstrument
    ? 'ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
    : '"Charter", "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif';

  return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1200px;height:630px;overflow:hidden}
body{
  background-color:${paper};
  background-image:
    radial-gradient(circle at 88% 14%, ${accent2}1a 0%, transparent 42%),
    radial-gradient(circle at 12% 88%, ${accent}14 0%, transparent 45%),
    radial-gradient(${rule} 1px, transparent 1px);
  background-size: 100% 100%, 100% 100%, 24px 24px;
  color:${ink};
  font-family:${displayFont};
  display:flex;
  flex-direction:column;
  position:relative;
}
.ribbon{
  height:8px;
  width:100%;
  display:flex;
  flex-shrink:0;
}
.ribbon .r1{flex:78;background:${accent}}
.ribbon .r2{flex:22;background:${accent2}}
.canvas{
  flex:1;
  padding:38px 56px 32px;
  display:flex;
  flex-direction:column;
  justify-content:space-between;
  min-height:0;
}
.masthead{
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:16px;
  padding-bottom:16px;
  border-bottom:1px solid ${rule};
}
.kick{
  font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  font-size:17px;
  font-weight:700;
  letter-spacing:.14em;
  text-transform:uppercase;
  color:${accent};
  white-space:nowrap;
  overflow:hidden;
  text-overflow:ellipsis;
  max-width:680px;
}
.badges{display:flex;align-items:center;gap:8px;flex-shrink:0}
.pill{
  font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  font-size:13px;
  font-weight:600;
  letter-spacing:.08em;
  text-transform:uppercase;
  padding:5px 11px;
  border-radius:999px;
  border:1px solid ${rule};
  background:${paperCard};
  color:${inkSoft};
}
.pill.accent{
  border-color:${accent};
  color:${accent};
  background:${accent}12;
}
.stage{
  flex:1;
  display:grid;
  grid-template-columns:${layoutMode === 'poster' ? '1.35fr 0.85fr' : '1.28fr 0.92fr'};
  gap:40px;
  align-items:center;
  padding:22px 0;
  min-height:0;
}
.copy{
  display:flex;
  flex-direction:column;
  gap:16px;
  min-width:0;
}
.accent-rule{
  width:72px;
  height:5px;
  border-radius:3px;
  background:linear-gradient(90deg, ${accent}, ${accent2});
}
h1{
  font-size:${titleSize}px;
  line-height:1.13;
  padding-bottom:0.08em;
  font-weight:${isInstrument ? 800 : 700};
  letter-spacing:${isInstrument ? '-0.025em' : '-0.015em'};
  color:${ink};
  display:-webkit-box;
  -webkit-line-clamp:3;
  -webkit-box-orient:vertical;
  overflow:hidden;
}
.byline{
  font-family:ui-sans-serif,system-ui,-apple-system,sans-serif;
  font-size:21px;
  font-weight:600;
  color:${accent};
  letter-spacing:-0.005em;
}
.desc{
  font-family:ui-sans-serif,system-ui,-apple-system,sans-serif;
  font-size:20px;
  line-height:1.45;
  color:${inkSoft};
  display:-webkit-box;
  -webkit-line-clamp:3;
  -webkit-box-orient:vertical;
  overflow:hidden;
}
.art-frame{
  background:${paperCard};
  border:1px solid ${rule};
  border-radius:14px;
  padding:12px;
  box-shadow:0 18px 40px -18px rgba(26,24,21,0.28), 0 2px 6px rgba(26,24,21,0.08);
  display:flex;
  flex-direction:column;
  gap:10px;
  max-height:412px;
}
.art-img-wrap{
  width:100%;
  height:316px;
  border-radius:8px;
  overflow:hidden;
  background:${paperCard};
  border:1px solid ${ruleSoft};
}
.art-img-wrap img{
  width:100%;
  height:100%;
  /* contain: 16:9 and 1:1 artwork keeps its left and right edges; the frame's
     paper-card ground fills what is left. */
  object-fit:contain;
  display:block;
}
.art-cap{
  display:flex;
  flex-direction:column;
  gap:4px;
  padding:2px 4px;
}
.art-cap-text{
  font-family:"Charter",Georgia,serif;
  font-style:italic;
  font-size:14.5px;
  line-height:1.35;
  color:${inkSoft};
  display:-webkit-box;
  -webkit-line-clamp:2;
  -webkit-box-orient:vertical;
  overflow:hidden;
}
.panel-card{
  background:${paperCard};
  border:1px solid ${rule};
  border-radius:14px;
  padding:22px 24px;
  box-shadow:0 16px 36px -18px rgba(26,24,21,0.22), 0 2px 5px rgba(26,24,21,0.06);
  display:flex;
  flex-direction:column;
  gap:16px;
}
.panel-head{
  display:flex;
  justify-content:space-between;
  align-items:baseline;
  padding-bottom:10px;
  border-bottom:1px solid ${ruleSoft};
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:12.5px;
  font-weight:700;
  letter-spacing:.12em;
  text-transform:uppercase;
  color:${accent};
}
.panel-meta{color:${muted};font-weight:600}
.takeaway-list{
  list-style:none;
  display:flex;
  flex-direction:column;
  gap:12px;
}
.takeaway-list li{
  display:grid;
  grid-template-columns:28px 1fr;
  gap:10px;
  align-items:baseline;
  font-family:ui-sans-serif,system-ui,-apple-system,sans-serif;
  font-size:15.5px;
  line-height:1.38;
  color:${ink};
}
.takeaway-list .num{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:13.5px;
  font-weight:700;
  color:${accent};
}
.bars{display:flex;flex-direction:column;gap:11px}
.bar-row-top{
  display:flex;
  justify-content:space-between;
  font-family:ui-sans-serif,system-ui,-apple-system,sans-serif;
  font-size:15px;
  font-weight:600;
  color:${ink};
  margin-bottom:5px;
}
.bar-num{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  color:${muted};
  font-variant-numeric:tabular-nums;
}
.bar-track{
  height:9px;
  border-radius:999px;
  background:${paperTint};
  overflow:hidden;
}
.bar-fill{height:100%;border-radius:999px}
.kpi-grid{
  display:grid;
  grid-template-columns:1fr 1fr;
  gap:10px;
}
.kpi-box{
  background:${paperTint};
  border:1px solid ${ruleSoft};
  border-radius:8px;
  padding:10px 12px;
}
.kpi-l{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:10.5px;
  text-transform:uppercase;
  letter-spacing:.08em;
  color:${muted};
  margin-bottom:3px;
}
.kpi-v{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:20px;
  font-weight:700;
  font-variant-numeric:tabular-nums;
}
.kpi-s{
  font-family:ui-sans-serif,system-ui,-apple-system,sans-serif;
  font-size:11.5px;
  color:${muted};
  margin-top:2px;
  white-space:nowrap;
  overflow:hidden;
  text-overflow:ellipsis;
}
.panel-quote{
  font-family:"Charter",Georgia,serif;
  font-style:italic;
  font-size:15px;
  line-height:1.4;
  color:${inkSoft};
  padding-top:10px;
  border-top:1px solid ${ruleSoft};
}
.panel-emblem{display:flex;justify-content:center;opacity:0.95;padding-top:4px}
.panel-foot-row{
  display:flex;
  align-items:center;
  justify-content:space-between;
  padding-top:10px;
  border-top:1px solid ${ruleSoft};
}
.panel-foot-tag{
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:11.5px;
  letter-spacing:.09em;
  text-transform:uppercase;
  color:${muted};
}
.poster-card{align-items:stretch;min-height:240px;justify-content:space-between}
.poster-motif{display:flex;justify-content:center;padding:10px 0}
.foot{
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:16px;
  padding-top:14px;
  border-top:1px solid ${rule};
  font-family:ui-monospace,"SF Mono",Menlo,monospace;
  font-size:14px;
  color:${muted};
}
.brand-mark{
  display:inline-flex;
  align-items:center;
  gap:8px;
  background:${paper};
  padding:2px 0 2px 8px;
}
.brand-dot{
  width:8px;
  height:8px;
  border-radius:2px;
  background:${accent};
  display:inline-block;
}
.chips{display:flex;align-items:center;gap:8px;flex-wrap:nowrap}
.chip{
  font-size:12px;
  letter-spacing:.07em;
  text-transform:uppercase;
  padding:4px 9px;
  border-radius:5px;
  background:${paperTint};
  border:1px solid ${ruleSoft};
  color:${inkSoft};
}
</style></head><body>
<div class="ribbon"><div class="r1"></div><div class="r2"></div></div>
<div class="canvas">
  <div class="masthead">
    <div class="kick">${esc(kicker)}</div>
    <div class="badges">
      ${metaPills.map(p => `<span class="pill">${esc(p)}</span>`).join('')}
      <span class="pill accent">${esc(shapeBadge)}</span>
    </div>
  </div>
  <div class="stage">
    <div class="copy">
      <div class="accent-rule"></div>
      <h1>${esc(title)}</h1>
      ${byline ? `<div class="byline">${esc(byline)}</div>` : ''}
      ${desc ? `<p class="desc">${esc(desc)}</p>` : ''}
    </div>
    ${rightPanel}
  </div>
  <div class="foot">
    <div class="chips">
      ${(footerChips.length ? footerChips : ['Self-Contained HTML']).map(f => `<span class="chip">${esc(f)}</span>`).join('')}
    </div>
    <div class="brand-mark"><span class="brand-dot"></span>render-as-html</div>
  </div>
</div>
<script>
(() => {
  const fit = (sel, minPx, step) => {
    const el = document.querySelector(sel);
    if (!el) return;
    let size = parseFloat(getComputedStyle(el).fontSize);
    while (size > minPx && el.scrollHeight > el.clientHeight + 1) {
      size -= step;
      el.style.fontSize = size + 'px';
    }
  };
  fit('h1', 28, 2);
  fit('.desc', 15, 1);
})();
</script>
</body></html>`;
}

// Both render paths must stamp exactly the same revision and preserve hosted URLs.
export function injectCardMetadata(html, cardName, captured) {
  const head = html.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1];
  if (head == null) throw Error('missing head');
  const tags = metadata(head || '');
  const keyOf = tag => (attrValue(tag, 'property') || attrValue(tag, 'name')).toLowerCase();
  const valueOf = key => attrValue(tags.find(t => keyOf(t) === key) || '', 'content').trim();

  const local = encodeURIComponent(cardName);
  const remote = key => /^https?:\/\//i.test(valueOf(key)) ? valueOf(key) : '';
  const fallback = remote('og:image') || remote('twitter:image') || local;
  const required = new Map([
    ['og:image', remote('og:image') || fallback],
    ['twitter:image', remote('twitter:image') || fallback],
    ['twitter:card', 'summary_large_image'],
  ]);
  const tagFor = (key, value) =>
    `<meta ${key === 'og:image' ? 'property' : 'name'}="${key}" content="${escAttr(value)}">`;
  const seen = new Set();
  let updated = mapMeta(head, tag => {
    if (attrValue(tag, 'name').toLowerCase() === 'og-card-source') return '';
    const key = keyOf(tag);
    if (!required.has(key)) return tag;
    if (seen.has(key)) return '';
    seen.add(key);
    return tagFor(key, required.get(key));
  });
  for (const [key, value] of required) if (!seen.has(key)) updated += '\n' + tagFor(key, value);
  // Stamp source freshness only when a local card image was actually rendered
  // from this HTML revision; --no-screenshot strips any stale stamp instead.
  const withHead = body => html.replace(/(<head\b[^>]*>)[\s\S]*?<\/head>/i, (_, start) => start + body + '</head>');
  if (captured && required.get('og:image') === local) {
    const digest = createHash('sha256').update(withHead(updated)).digest('hex');
    updated += tagFor('og-card-source', 'sha256:' + digest);
  }
  return withHead(updated);
}

function runCli() {
  const args = process.argv.slice(2);
  let file = '';
  let inject = false;
  let noScreenshot = false;
  let theme = 'light';
  let invalid = false;

  while (args.length) {
    const arg = args.shift();
    if (arg === '--inject') inject = true;
    else if (arg === '--no-screenshot') noScreenshot = true;
    else if (arg === '--theme') {
      const val = args.shift();
      if (val !== 'light' && val !== 'dark') invalid = true;
      else theme = val;
    } else if (!file && !arg.startsWith('--')) file = arg;
    else invalid = true;
  }

  if (invalid || !file) {
    console.error('usage: og-card.mjs <artifact.html> [--inject] [--theme light|dark] [--no-screenshot]');
    process.exit(2);
  }

  let html, original;
  try {
    if (inject) original = outputStat(file);
    html = readRegular(file, 'utf8');
    if (inject && !/<head\b[^>]*>[\s\S]*?<\/head>/i.test(html)) throw Error('missing head');
  } catch (error) {
    console.error('og-card: ' + error.message);
    process.exit(1);
  }

  const card = buildCardHtml(html, { theme });

  // Per-artifact name so a shared reports dir doesn't collide (report-portal
  // copies this to og-card.png inside each published slug dir).
  const stem = path.basename(file).replace(/\.html?$/i, '');
  const cardName = `${stem}.og.png`;
  const out = path.join(path.dirname(path.resolve(file)), cardName);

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
      if (inject) verifyUnchanged(file, original);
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
    const updated = injectCardMetadata(html, cardName, !noScreenshot);
    verifyUnchanged(file, original);
    if (updated !== html) {
      install(file, updated, original);
      console.log('Updated card metadata in ' + path.basename(file));
    } else console.log('og:image already present');
  }
}

const isMain = (() => {
  if (!process.argv[1]) return false;
  try {
    return fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
})();

if (isMain) runCli();
