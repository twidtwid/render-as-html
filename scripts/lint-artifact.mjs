#!/usr/bin/env node
// lint-artifact.mjs — run the MECHANICAL subset of SKILL.md's pre-save checklist
// against a freshly generated artifact at an ARBITRARY path.
//
// review-contracts.mjs and perf_harness.py already encode these checks, but both
// only ever run against the repo's own examples/. This points the same detectors
// at one (or several) generated .html files so the agent can verify its own
// output before reporting "done" — turning the pre-save checklist from
// "enforced by me" into "enforced by a tool".
//
//   node scripts/lint-artifact.mjs ~/Reports/2026-06-10-my-thing.html
//   node scripts/lint-artifact.mjs --longform a.html b.html   # enforce 30KB floor
//   node scripts/lint-artifact.mjs --json out.html            # machine-readable
//
// Exit 0 = all hard checks pass. Exit 1 = at least one FAIL. Warnings never fail.
// stdlib only, no dependencies.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from 'node:crypto';
import { checkImage, checkPair, checkPodcast, PairError, scanSensitive } from './lib/publication.mjs';
import vm from "node:vm";
import { metadata } from "./lib/html-checks.mjs";
import { REQUIRED_META, FEATURES, SHAPE_FEATURES, EXTERNAL_RESOURCE, hasMeta, attrValue, hasAccessibleName } from "./lib/html-checks.mjs";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SHAPE_REGISTRY = JSON.parse(fs.readFileSync(path.join(REPO, "contracts/shapes.json"), "utf8"));
const SHAPE_BY_ID = Object.fromEntries(SHAPE_REGISTRY.shapes.map((s) => [s.id, s]));
const FEATURE_DETECTORS = { ...FEATURES, ...SHAPE_FEATURES };

const LONGFORM_FLOOR = 30_000;

function parseArgs(argv) {
  const opts = {
    longform: false,
    reference: false,
    custom: false,
    json: false,
    published: false,
    against: null,
    allowDroppedIds: new Set(),
    allowDroppedKeys: new Set(),
    allowSensitive: new Set(),
    files: [],
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--longform") opts.longform = true;
    else if (a === "--reference") opts.reference = true;
    else if (a === "--custom") opts.custom = true;
    else if (a === "--json") opts.json = true;
    else if (a === "--published") opts.published = true;
    else if (a === "--against") {
      // An empty or flag-like value (an unset shell variable) must not switch the guard off.
      const prior = argv[++i];
      if (!prior || prior.startsWith("-")) return { exit: 2 };
      opts.against = prior;
    }
    else if (a === "--allow-dropped-id") opts.allowDroppedIds.add(argv[++i]);
    else if (a === "--allow-dropped-key") {
      const key = argv[++i];
      if (!key || key.startsWith("--")) return { exit: 2 };
      opts.allowDroppedKeys.add(key);
    }
    else if (a === "--allow-sensitive") {
      const kind = argv[++i];
      if (!kind || kind.startsWith("-")) return { exit: 2 };
      opts.allowSensitive.add(kind.trim().toLowerCase());
    }
    else if (a === "-h" || a === "--help") return { exit: 0 };
    else opts.files.push(a);
  }
  if (!opts.files.length || (opts.against === undefined)) return { exit: 2 };
  return { opts };
}

function usage() {
  process.stderr.write(
    "usage: node scripts/lint-artifact.mjs [--longform] [--reference] [--custom] [--published] [--json] [--against prior.html] [--allow-dropped-id id] [--allow-dropped-key key] [--allow-sensitive kind] <file.html> [more.html ...]\n" +
    "  --reference            single-primitive reference pages: skip the >=3 HTML-native feature floor (all other checks still run)\n" +
    "  --custom               intentional hand-authored artifact: skip the data-builder=\"render-as-html\" provenance requirement (tokens and all other checks still run)\n" +
    "  --against prior.html   require a distinct file (no aliases); fail on dropped ids, copy-as-prompt, or all inline scripts\n" +
    "  --allow-dropped-id     permit one dropped id when the rename is the point of the update; repeat as needed\n" +
    "  --allow-dropped-key    permit one removed localStorage key under --against; repeat as needed\n" +
    "  --allow-sensitive kind allow one sensitivity category under --published (e.g. 'local path', 'private network'); repeat as needed\n",
  );
}

// One read per candidate: --against compares the same bytes that were linted.
const sources = new WeakMap();

function lintOne(file, opts) {
  const result = lintSource(file, opts);
  if (result.html !== undefined) sources.set(result, result.html);
  delete result.html;
  return result;
}

function lintSource(file, opts) {
  const fails = [];
  const warns = [];
  let html;
  try {
    html = fs.readFileSync(file, "utf8");
  } catch (e) {
    return { file, ok: false, fails: [`cannot read file: ${e.message}`], warns: [], features: [], bytes: 0 };
  }
  const bytes = Buffer.byteLength(html, "utf8");

  // --- self-containment (publish + file:// invariant) ---
  for (const rx of EXTERNAL_RESOURCE) {
    const m = html.match(rx);
    if (m) fails.push(`loads an external resource (no CDN/fonts/analytics by default)`);
  }

  // --- head hygiene ---
  if (!/<html\b[^>]*\blang=["'][a-z-]+["']/i.test(html)) fails.push('missing <html lang="…">');
  if (!hasMeta(html, "name", "viewport")) fails.push("missing viewport meta (mobile is a hard requirement)");
  if (!/<link\b[^>]*\brel=["']icon["'][^>]*\bhref=["']data:,["'][^>]*>/i.test(html))
    fails.push('missing blank data favicon <link rel="icon" href="data:,">');
  for (const [attr, value] of REQUIRED_META) {
    if (!hasMeta(html, attr, value)) fails.push(`missing social-card meta: ${value}`);
  }
  // image-card metadata. When --published, og:image is REQUIRED (the sibling
  // card IS hosted beside the page — bin/og-card.mjs writes <stem>.og.png and
  // --inject points both tags at that filename; report-portal publish rewrites
  // them to og-card.<ext> in the public copy).
  // Otherwise it's optional but flagged (a bare file:// has no hosted sibling).
  const hasImageCard = /\bog:image\b|\btwitter:image\b|summary_large_image/i.test(html);
  if (opts.published) {
    const head = html.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1] || '';
    const tags = metadata(head);
    const scan = scanSensitive(html, opts.allowSensitive);
    for (const issue of scan.fails) fails.push(issue);
    for (const notice of scan.warns) warns.push(notice);
    if (opts.allowSensitive.size) warns.push(`sensitivity override active: ${[...opts.allowSensitive].sort().join(", ")}`);
    for (const key of ['og:image','twitter:image','twitter:card']) {
      const matches = tags.filter(t => attrValue(t, key === 'og:image' ? 'property' : 'name').toLowerCase() === key);
      const value = attrValue(matches[0] || '', 'content').trim();
      if (matches.length !== 1 || !value) fails.push('Expected one nonempty ' + key);
      else if (key === 'twitter:card') {
        if (value !== 'summary_large_image') fails.push('Expected summary_large_image');
      } else {
        try { checkImage(file, value); }
        catch { fails.push(key + ': missing or invalid sibling image or URL'); }
      }
    }
    // Optional freshness stamp: SHA-256 of this file with the stamp tag removed.
    const stamps = tags.filter(t => attrValue(t, 'name').toLowerCase() === 'og-card-source');
    if (stamps.length) {
      const stamp = attrValue(stamps[0], 'content').trim().toLowerCase();
      const digest = createHash('sha256').update(html.replace(stamps[0], '')).digest('hex');
      if (stamps.length !== 1 || !/^sha256:[0-9a-f]{64}$/.test(stamp))
        fails.push('og-card-source: expected one <meta name="og-card-source" content="sha256:<64 hex>">');
      else if (stamp !== 'sha256:' + digest)
        fails.push('og-card-source does not match this page: the card image was made from different content. Make the card again.');
    }
    try { checkPodcast(file, html, opts.allowSensitive); }
    catch (error) {
      fails.push('Private podcast data or invalid public pair: ' + (error instanceof PairError
        ? error.message : 'verify --public, matching payloads, links and chapter anchors.'));
    }
  } else {
    try { checkPair(file, html); }
    catch (error) {
      fails.push('Podcast pair: ' + (error instanceof PairError ? error.message : 'the sibling page could not be read.'));
    }
  }
  if (!opts.published && hasImageCard) {
    warns.push("image-card metadata present — valid only if the sibling card image (<stem>.og.png) is hosted beside the page (publish path); breaks file:// self-containment otherwise. Lint with --published once hosted.");
  }

  // --- HTML-native feature floor (the load-bearing 'is this an artifact' test) ---
  // --reference skips ONLY this check: single-primitive reference pages
  // legitimately showcase one feature in isolation.
  const features = Object.entries(FEATURES).filter(([, rx]) => rx.test(html)).map(([k]) => k);
  if (!opts.reference && features.length < 3)
    fails.push(`only ${features.length} HTML-native feature(s) detected (${features.join(", ") || "none"}); need ≥3 — this reads as styled prose, not an artifact`);

  // --- declared shape (read <html data-shape> only, never gallery-card attrs) ---
  if (!opts.reference) {
    const htmlTag = html.match(/<html\b[^>]*>/i)?.[0] || "";
    const declared = attrValue(htmlTag, "data-shape");
    if (!declared) {
      fails.push('missing <html data-shape="…"> — set it to a contracts/shapes.json id');
    } else if (!SHAPE_BY_ID[declared]) {
      fails.push(`data-shape="${declared}" is not a contracts/shapes.json id`);
    } else {
      for (const key of SHAPE_BY_ID[declared].requiredFeatures || []) {
        const rx = FEATURE_DETECTORS[key];
        if (!rx) fails.push(`data-shape="${declared}" requires unknown feature ${key}`);
        else if (!rx.test(html)) fails.push(`data-shape="${declared}" is missing required feature ${key}`);
      }
      if (!opts.custom) {
        const builder = attrValue(htmlTag, "data-builder");
        if (builder !== "render-as-html") {
          fails.push(`data-shape="${declared}" is missing data-builder="render-as-html" — generate it with \`render-as-html build --shape ${declared} --spec <spec.json> --out <out.html>\` or pass --custom for an intentional hand-built page`);
        }
      }
    }
    const cssSource = [...html.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/gi)]
      .map((m) => m[1])
      .join("\n")
      .replace(/\/\*[\s\S]*?\*\//g, "");
    const missingTokens = ["--paper", "--ink", "--accent"].filter(
      (token) => !new RegExp(`${token}\\s*:`).test(cssSource),
    );
    if (missingTokens.length) {
      fails.push(
        `missing render-as-html design tokens (${missingTokens.join(", ")}) — use \`render-as-html build --shape ${declared || "<shape>"}\` or the DESIGN.md palette tokens`,
      );
    }
  }

  // --- clipboard guard ---
  if (/navigator\.clipboard\.writeText/.test(html)) {
    const hasHelper = /(?:const|function|let|var)\s+writeClipboard\b/.test(html);
    if (!hasHelper) fails.push("navigator.clipboard.writeText appears without a writeClipboard helper in the same file");
    const guarded = /navigator\.clipboard\s*&&\s*navigator\.clipboard\.writeText|navigator\.clipboard\?\.writeText/.test(html);
    if (!guarded) fails.push("navigator.clipboard.writeText called without guarding navigator.clipboard first");
  }

  // --- content-discipline / format smells ---
  if (/<(?:button|a)\b[^>]*>[^<]*copy as markdown/i.test(html))
    fails.push('"copy as markdown" control implies another canonical format — prefer copy-as-prompt / copy-section');
  for (const m of html.matchAll(/<svg\b[^>]*\b(?:height|width)=["']auto["'][^>]*>/gi))
    fails.push(`SVG has width/height="auto" (invalid attribute value); size responsively via CSS — ${m[0].slice(0, 50)}`);

  // --- accessible names on interactive controls ---
  for (const m of html.matchAll(/<input\b[^>]*\btype=["']search["'][^>]*>/gi))
    if (!hasAccessibleName(html, m[0])) warns.push("a search input has no accessible label (aria-label or <label for>)");
  for (const m of html.matchAll(/<textarea\b[^>]*readonly[^>]*>/gi))
    if (!hasAccessibleName(html, m[0])) warns.push("a readonly textarea has no accessible label");

  // --- dead-script guard: every inline <script> must PARSE ---
  // A single stray brace is a SyntaxError → the WHOLE script never runs →
  // every toggle/search/copy button is silently dead. (2026-07-04: shipped 3×.)
  const scripts = inlineScripts(html);
  let scriptSrc = "";
  scripts.forEach((src, i) => {
    if (!src.trim()) return;
    scriptSrc += "\n" + src;
    try {
      new vm.Script(src, { filename: `script-${i}.js` }); // parses, does not execute
    } catch (e) {
      fails.push(`inline <script> #${i + 1} has a JS syntax error → the whole script is dead (all interactivity fails): ${e.message}`);
    }
  });

  // --- dead-control guard: every getElementById/querySelector('#id') must resolve ---
  // Covers querySelectorAll and compound selectors whose LEADING token is an id
  // (no closing-quote anchor, so '#chart .bar' still yields `chart`).
  // Dynamic ids — getElementById(varName) — remain unverifiable by a static scan.
  checkMarkup(html, fails, warns);
  checkPrompt(html, scriptSrc, file, fails);
  feedbackIds(html, fails);
  const idAttrs = collectIds(html);
  const referenced = new Set();
  for (const m of scriptSrc.matchAll(/getElementById\(\s*['"]([^'"]+)['"]\s*\)/g)) referenced.add(m[1]);
  for (const m of scriptSrc.matchAll(/querySelector(?:All)?\(\s*['"]#([A-Za-z][\w-]*)/g)) referenced.add(m[1]);
  for (const id of referenced)
    if (!idAttrs.has(id)) fails.push(`JS references #${id} but no element has id="${id}" → that control is wired to nothing (dead)`);

  // --- size floor (only when caller asserts this is long-form) ---
  if (opts.longform && bytes < LONGFORM_FLOOR)
    fails.push(`${bytes} bytes < ${LONGFORM_FLOOR}B long-form floor — likely rendered off a summary / skipped features`);

  const docShape = attrValue(html.match(/<html\b[^>]*>/i)?.[0] || '', 'data-shape');
  if (!opts.reference && docShape === 'document' && /<h2\b/i.test(html) && !/<iframe\b/i.test(html) && !hasCopyPrompt(html, scriptSrc))
    warns.push('document artifact with <h2> sections has no copy-as-prompt control');

  return { file, ok: fails.length === 0, fails, warns, features, bytes, html };
}

// Only identity-bearing feedback controls, never graph labels or other data-id uses.
function feedbackIds(html, fails = []) {
  const shape = attrValue(html.match(/<html\b[^>]*>/i)?.[0] || '', 'data-shape');
  const classes = new Map([['editorial','claim-card'], ['document','checklist-item'], ['triage-board','card']]);
  const ids = new Set();
  const watch = shape === 'last30days';
  if (!watch && !classes.has(shape)) return ids;
  const markup = html.replace(/<!--[\s\S]*?-->|<(script|style|textarea)\b[^>]*>[\s\S]*?<\/\1>/gi, '');
  const scope = watch ? markup.match(/<ul\b[^>]*\sid=["']watch-list["'][^>]*>([\s\S]*?)<\/ul>/i)?.[1] || '' : markup;
  const key = shape === 'editorial' ? 'data-claim-id' : 'data-id';
  for (const [tag] of scope.matchAll(/<(?:li|div|article|section)\b(?:"[^"]*"|'[^']*'|[^'"<>])*>/gi)) {
    if (watch ? !/^<li\b/i.test(tag) : !attrValue(tag, 'class').split(/\s+/).includes(classes.get(shape))) continue;
    const id = attrValue(tag, key);
    if (!id.trim() || (shape === 'editorial' && !/^[\w-]+$/.test(id))) fails.push('missing or invalid feedback ' + key);
    else if (ids.has(id)) fails.push('duplicate feedback ' + key + ': ' + id);
    else ids.add(id);
  }
  return ids;
}

function collectIds(html) {
  // Keep start tags in template strings too: controls can be built via innerHTML.
  // Ignore unrelated attributes (including data-id) and their quoted contents.
  const markup = html.replace(/<!--[\s\S]*?-->|<(style|textarea)\b([^>]*)>[\s\S]*?<\/\1>/gi,
    (_, tag, attrs) => tag ? `<${tag}${attrs}>` : '');
  const ids = new Set();
  for (const [tag] of markup.matchAll(/<[a-z][\w:-]*(?:"[^"]*"|'[^']*'|[^'"<>])*>/gi)) {
    for (const match of tag.matchAll(/"[^"]*"|'[^']*'|\sid\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s>]+))/gi)) {
      const id = match[1] || match[2] || match[3];
      if (id) ids.add(id);
    }
  }
  return ids;
}

function inlineScripts(html) {
  return [...html.replace(/<!--[\s\S]*?-->/g, '').matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
    .filter(m => !/\bsrc=/i.test(m[1]) && !/type\s*=\s*["']application\/(json|ld\+json)["']/i.test(m[1]))
    .map(m => m[2]);
}

function hasCopyPrompt(html, src = inlineScripts(html).join('\n')) {
  // Include buttons generated by inline scripts, but not prose or code samples.
  const buttons = html.replace(/<!--[\s\S]*?-->/g, '').match(/<button\b[^>]*>[\s\S]*?<\/button>/gi) || [];
  return buttons.some(button => /copy(?:[ -]as)?[ -](?:prompt|recommendation)|copy snapshot/i.test(button))
    || /\b(?:copyAsPrompt|copyPrompt|copyRecommendation|generateStuckPrompt)\s*\(/i.test(src)
    || /<textarea\b[^>]*\sid\s*=\s*["']prompt-output["']/i.test(html);
}

function checkPrompt(html, src, file, fails) {
  if (!hasCopyPrompt(html, src)) return;
  const code = src.replace(/^\s*\/\/.*$|\/\*[\s\S]*?\*\//gm, '');
  if (/<artifact\.html>/.test(code))
    fails.push("copy-as-prompt names the placeholder <artifact.html> instead of the real file path");
  if (!code.includes("BEGIN ARTIFACT STATE DATA") || !code.includes("END ARTIFACT STATE DATA"))
    fails.push("copy-as-prompt output must delimit collected state with BEGIN/END ARTIFACT STATE DATA");

  // Inspect the known build-time declarations and direct literal prompt forms.
  // Never execute artifact code or infer an identity from a hosted URL.
  const expected = path.basename(file);
  const targets = new Set();
  for (const m of code.matchAll(/\b(?:const|let|var)\s+ARTIFACT(?:_PATH)?\s*=\s*(['"`])([^'"`$\n]+)\1/g))
    targets.add(m[2]);
  for (const m of code.matchAll(/(?:['"`]|^|\\n)(?:In |Update |I am working through the runbook at )([^'"`$\n]+?\.html)(?=[,\s])/gm))
    targets.add(m[1]);
  for (const target of targets)
    if (target !== expected) fails.push(`copy-as-prompt target "${target}" must be the filename "${expected}"`);
}

// Static fragments live in markup, not in JS examples, comments or CSS strings.
function decodeAttribute(value) {
  const named = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };
  return value.replace(/&(amp|lt|gt|quot|apos|#\d+|#x[\da-f]+);/gi, (raw, name) => {
    if (name[0] !== '#') return named[name.toLowerCase()];
    const n = name[1].toLowerCase() === 'x' ? parseInt(name.slice(2), 16) : Number(name.slice(1));
    return n <= 0x10ffff ? String.fromCodePoint(n) : raw;
  });
}

function checkMarkup(html, fails, warns) {
  const targets = new Set(), anchors = new Set(), styles = [];
  const markup = html.replace(/<!--[\s\S]*?-->|(<(style|script|textarea|title)\b[^>]*>)([\s\S]*?)<\/\2\s*>/gi,
    (_, open, tag, body) => {
      if (tag?.toLowerCase() === 'style') styles.push(body);
      return open || '';
    });
  for (const [tag] of markup.matchAll(/<[a-z][\w:-]*(?:"[^"]*"|'[^']*'|[^"'<>])*>/gi)) {
    const id = attrValue(tag, 'id');
    if (id) targets.add(decodeAttribute(id));
    const style = attrValue(tag, 'style');
    if (style) styles.push((id ? '#' + id : tag.match(/^<[\w:-]+/)[0].slice(1)) + '{' + style + '}');
    if (!/^<(?:a|area)(?=[\s>])/i.test(tag)) continue;
    const name = attrValue(tag, 'name');
    if (name) targets.add(decodeAttribute(name));
    const href = decodeAttribute(attrValue(tag, 'href')).trim();
    if (href.startsWith('#') && href.length > 1) anchors.add(href);
  }
  for (const href of anchors) {
    const raw = href.slice(1).split(':~:')[0];
    if (!raw || targets.has(raw)) continue;
    try {
      const decoded = decodeURIComponent(raw);
      if (targets.has(decoded) || decoded.toLowerCase() === 'top') continue;
    } catch { /* malformed escapes with no literal target */ }
    fails.push('local anchor ' + href + ' has no target');
  }
  checkFocusAndAccent(styles.join('\n'), fails, warns);
  checkTableFilterSize(html, fails);
}

function checkTableFilterSize(html, fails) {
  const body = html.replace(/<!--[\s\S]*?-->|<(?:script|style|textarea)\b[^>]*>[\s\S]*?<\/(?:script|style|textarea)>/gi, '');
  const hasTableFilter = /<input\b[^>]*(?:id|class)=["'][^"']*(?:tbl-filter|table-filter|tableFilter)[^"']*["'][^>]*>/i.test(body);
  if (!hasTableFilter) return;
  const tbodies = [...body.matchAll(/<tbody\b[^>]*>([\s\S]*?)<\/tbody>/gi)];
  if (!tbodies.length) return;
  const staticCounts = tbodies.map(m => (m[1].match(/<tr\b/gi) || []).length).filter(n => n > 0);
  if (staticCounts.length && Math.max(...staticCounts) < 6) {
    fails.push(`table filter input guards a small table (${Math.max(...staticCounts)} rows < 6); prefer cards or real domain interaction`);
  }
}

function checkFocusAndAccent(css, fails, warns) {
  const hidden = new Map(), visible = new Set();
  const reset = /(?:^|;)\s*outline(?:-style)?\s*:\s*(?:none|0(?:px)?(?:\s+none)?)\s*(?:!important\s*)?(?:;|$)/i;
  const accent = /(?:^|;)\s*color\s*:\s*(?:var\(\s*--accent-2\s*[,)]|#c2901a\b)/i;
  const zeroOpacity = /(?:^|;)\s*opacity\s*:\s*0(?:\.0+)?\s*(?:!important\s*)?(?:;|$)/i;
  const indicator = /(?:^|;)\s*(?:outline(?:-style)?|box-shadow|background(?:-color)?|border(?:-color)?|text-decoration)\s*:\s*(?!(?:none|transparent|0(?:px)?(?:\s+none)?)\s*(?:!important\s*)?(?:;|$))\S/i;
  let warnAccent = false;
  let hiddenCopy = false;
  const source = css.replace(/\/\*[\s\S]*?\*\//g, '');
  for (const [, selectors, body] of source.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    for (const selector of selectors.split(',').map(s => s.trim())) {
      const base = selector.replace(/:(?:hover|focus-visible|focus)(?![\w-])/gi, '').trim() || '*';
      if (reset.test(body)) hidden.set(base, /(?:^|;)\s*display\s*:\s*none\b/i.test(body));
      if (/:focus(?:-visible)?(?![\w-])/i.test(selector) && indicator.test(body)) visible.add(base);
      if (accent.test(body) && !/(?:^|[.#-])star(?:s|-btn|-button|-icon)?(?=[:[.\s]|$)/i.test(selector))
        warnAccent = true;
      if (zeroOpacity.test(body) && !/:(?:hover|focus)/i.test(selector) && /\.(?:copy-section-btn|copy-prompt|copy-as-prompt)\b/i.test(selector))
        hiddenCopy = true;
    }
  }
  for (const [selector, initiallyHidden] of hidden) {
    if (visible.has(selector) || visible.has('*')) continue;
    const issue = selector + ' removes the outline without a visible focus treatment. Add :focus-visible styling.';
    (initiallyHidden ? warns : fails).push(issue);
  }
  if (warnAccent) warns.push('color: var(--accent-2) on non-star text may have insufficient contrast');
  if (hiddenCopy) fails.push('copy-as-prompt button rests at opacity: 0 (hover-only); keep copy-as-prompt visibly discoverable');
}

// Only compare static localStorage keys. Comments, string examples, dynamic
// concatenations and computed expressions must not become migration promises.
function storageKeys(html) {
  const keys = new Set(), constants = new Map();
  const token = /\/\/[^\r\n]*|\/\*[\s\S]*?\*\/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\x60(?:\\.|[^\x60\\])*\x60|[\w$]+|\?\.|[^\s]/g;
  const literal = s => {
    if (!s || !/^['"\x60]/.test(s) || (s[0] === '\x60' && s.includes('${'))) return;
    return s.slice(1, -1).replace(/\\(['"\\\x60])/g, '$1');
  };
  for (const script of inlineScripts(html)) {
    const tokens = (script.match(token) || []).filter(s => !s.startsWith('//') && !s.startsWith('/*'));
    for (let i = 0; i < tokens.length; i++) {
      const name = tokens[i];
      if (tokens[i + 1] === '=' && /^[\w$]+$/.test(name)) {
        const value = literal(tokens[i + 2]);
        if (value !== undefined && tokens[i + 3] !== '+') constants.set(name, value);
        else constants.delete(name);
      }
      if (name !== 'localStorage') continue;
      const bracket = tokens[i + 1] === '[';
      if (!bracket && !(['.', '?.'].includes(tokens[i + 1]) &&
          ['getItem', 'setItem'].includes(tokens[i + 2]) && tokens[i + 3] === '(')) continue;
      const pos = i + (bracket ? 2 : 4);
      if (bracket ? tokens[pos + 1] !== ']' : ![',', ')'].includes(tokens[pos + 1])) continue;
      const key = literal(tokens[pos]) ?? constants.get(tokens[pos]);
      if (key !== undefined) keys.add(key);
    }
  }
  return keys;
}

function againstFails(priorHtml, nextHtml, opts) {
  const fails = [];
  const shape = html => attrValue(html.replace(/<!--[\s\S]*?-->/g, '').match(/<html\b[^>]*>/i)?.[0] || '', 'data-shape');
  const before = shape(priorHtml), after = shape(nextHtml);
  if (before && before !== after) fails.push('update changed data-shape from ' + before + ' to ' + (after || '(missing)'));
  const builder = html => attrValue(html.replace(/<!--[\s\S]*?-->/g, '').match(/<html\b[^>]*>/i)?.[0] || '', 'data-builder');
  if (builder(priorHtml) === 'render-as-html' && builder(nextHtml) !== 'render-as-html') {
    fails.push('update dropped data-builder="render-as-html"');
  }
  const kept = storageKeys(nextHtml);
  for (const key of storageKeys(priorHtml)) {
    if (!kept.has(key) && !opts.allowDroppedKeys.has(key)) fails.push('dropped localStorage key: ' + key);
  }
  const feedback = feedbackIds(nextHtml);
  for (const id of feedbackIds(priorHtml)) {
    if (!feedback.has(id) && !opts.allowDroppedIds.has(id)) fails.push('dropped feedback id: ' + id);
  }
  const nextIds = collectIds(nextHtml);
  const dropped = [...collectIds(priorHtml)].filter(
    (id) => !nextIds.has(id) && !opts.allowDroppedIds.has(id),
  );
  if (dropped.length) fails.push(`dropped ids: ${dropped.join(", ")}`);
  if (inlineScripts(priorHtml).length > 0 && inlineScripts(nextHtml).length === 0) {
    fails.push("update deleted every inline script");
  }
  if (hasCopyPrompt(priorHtml) && !hasCopyPrompt(nextHtml)) {
    fails.push("update dropped copy-as-prompt");
  }
  return fails;
}

export function runLint(argv) {
  const parsed = parseArgs(argv);
  if (parsed.exit !== undefined) {
    usage();
    return parsed.exit;
  }
  const { opts } = parsed;
  const results = opts.files.map(file => lintOne(file, opts));
  if (opts.against) {
    let priorHtml, priorStat;
    try {
      priorStat = fs.statSync(opts.against, { bigint: true });
      priorHtml = fs.readFileSync(opts.against, "utf8");
    } catch (e) {
      console.error(`cannot read --against file: ${e.message}`);
      return 2;
    }
    for (const r of results) {
      const nextHtml = sources.get(r);
      let nextStat;
      try {
        if (nextHtml === undefined) throw Error("the candidate could not be read");
        nextStat = fs.statSync(r.file, { bigint: true });
      } catch (e) {
        r.ok = false;
        r.fails.push(`cannot compare candidate: ${e.message}`);
        continue;
      }
      const extra = priorStat.dev === nextStat.dev && priorStat.ino === nextStat.ino
        ? ["--against requires a distinct prior copy, not the same physical file"]
        : againstFails(priorHtml, nextHtml, opts);
      r.fails.push(...extra);
      if (extra.length) r.ok = false;
    }
  }

  if (opts.json) {
    console.log(JSON.stringify({ results, ok: results.every((r) => r.ok) }, null, 2));
    return results.every((r) => r.ok) ? 0 : 1;
  }

  let anyFail = false;
  for (const r of results) {
    const tag = r.ok ? "PASS" : "FAIL";
    console.log(`\n${tag}  ${r.file}  (${(r.bytes / 1024).toFixed(1)} KB · ${r.features.length} HTML-native: ${r.features.join(", ") || "none"})`);
    for (const f of r.fails) console.log(`  ✗ ${f}`);
    for (const w of r.warns) console.log(`  ⚠ ${w}`);
    if (!r.ok) anyFail = true;
  }
  console.log(
    `\n${results.length} file(s) · ${results.filter((r) => r.ok).length} pass · ${results.filter((r) => !r.ok).length} fail`,
  );
  return anyFail ? 1 : 0;
}

const isMain = (() => {
  if (!process.argv[1]) return false;
  try {
    return fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
})();

if (isMain) process.exit(runLint(process.argv.slice(2)));
