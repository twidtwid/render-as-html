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
import { checkImage, checkPodcast, scanSensitive } from './lib/publication.mjs';
import vm from "node:vm";
import { metadata } from "./lib/html-checks.mjs";
import { REQUIRED_META, FEATURES, SHAPE_FEATURES, EXTERNAL_RESOURCE, hasMeta, attrValue, hasAccessibleName } from "./lib/html-checks.mjs";

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SHAPE_REGISTRY = JSON.parse(fs.readFileSync(path.join(REPO, "contracts/shapes.json"), "utf8"));
const SHAPE_BY_ID = Object.fromEntries(SHAPE_REGISTRY.shapes.map((s) => [s.id, s]));
const FEATURE_DETECTORS = { ...FEATURES, ...SHAPE_FEATURES };

const argv = process.argv.slice(2);
const opts = {
  longform: false,
  reference: false,
  json: false,
  published: false,
  against: null,
  allowDroppedIds: new Set(),
  allowSensitive: new Set(),
  files: [],
};
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === "--longform") opts.longform = true;
  else if (a === "--reference") opts.reference = true;
  else if (a === "--json") opts.json = true;
  else if (a === "--published") opts.published = true;
  else if (a === "--against") opts.against = argv[++i];
  else if (a === "--allow-dropped-id") opts.allowDroppedIds.add(argv[++i]);
  else if (a === "--allow-sensitive") {
    const kind = argv[++i];
    if (!kind || kind.startsWith("-")) { usage(); process.exit(2); }
    opts.allowSensitive.add(kind.trim().toLowerCase());
  }
  else if (a === "-h" || a === "--help") { usage(); process.exit(0); }
  else opts.files.push(a);
}
if (!opts.files.length || (opts.against === undefined)) { usage(); process.exit(2); }

const LONGFORM_FLOOR = 30_000;

function usage() {
  process.stderr.write(
    "usage: node scripts/lint-artifact.mjs [--longform] [--reference] [--published] [--json] [--against prior.html] [--allow-dropped-id id] [--allow-sensitive kind] <file.html> [more.html ...]\n" +
    "  --reference            single-primitive reference pages: skip the >=3 HTML-native feature floor (all other checks still run)\n" +
    "  --against prior.html   require a distinct file (no aliases); fail on dropped ids, copy-as-prompt, or all inline scripts\n" +
    "  --allow-dropped-id     permit one dropped id when the rename is the point of the update; repeat as needed\n" +
    "  --allow-sensitive kind allow one sensitivity category under --published (e.g. 'local path', 'private network'); repeat as needed\n",
  );
}

function lintOne(file) {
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
    try { checkPodcast(file, html, opts.allowSensitive); }
    catch { fails.push('Private podcast data or invalid public pair: verify --public, matching payloads, links and chapter anchors.'); }
  } else if (hasImageCard) {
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

  return { file, ok: fails.length === 0, fails, warns, features, bytes };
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
  return [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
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

function againstFails(priorHtml, nextHtml) {
  const fails = [];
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

const results = opts.files.map(lintOne);
if (opts.against) {
  let priorHtml, priorStat;
  try {
    priorStat = fs.statSync(opts.against, { bigint: true });
    priorHtml = fs.readFileSync(opts.against, "utf8");
  } catch (e) {
    console.error(`cannot read --against file: ${e.message}`);
    process.exit(2);
  }
  for (const r of results) {
    let nextHtml, nextStat;
    try {
      nextStat = fs.statSync(r.file, { bigint: true });
      nextHtml = fs.readFileSync(r.file, "utf8");
    } catch (e) {
      r.ok = false;
      r.fails.push(`cannot compare candidate: ${e.message}`);
      continue;
    }
    const extra = priorStat.dev === nextStat.dev && priorStat.ino === nextStat.ino
      ? ["--against requires a distinct prior copy, not the same physical file"]
      : againstFails(priorHtml, nextHtml);
    r.fails.push(...extra);
    if (extra.length) r.ok = false;
  }
}

if (opts.json) {
  console.log(JSON.stringify({ results, ok: results.every((r) => r.ok) }, null, 2));
  process.exit(results.every((r) => r.ok) ? 0 : 1);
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
process.exit(anyFail ? 1 : 0);
