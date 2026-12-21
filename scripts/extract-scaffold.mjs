#!/usr/bin/env node
// extract-scaffold.mjs — print the reusable CSS / base-JS regions of a shape
// example, so a build script never slices examples/<shape>.html by line number.
//
// Usage:
//   node scripts/extract-scaffold.mjs <shape> --part <name>   # one part, then a newline
//   node scripts/extract-scaffold.mjs <shape> --json          # every part, exact strings
//
// A part is the text between two marker comments in examples/<shape>.html:
//   /* scaffold:<name>:begin */
//   ...
//   /* scaffold:<name>:end */
// Each marker sits alone on its line. Text after begin|end and before the
// closing */ is a free note. The part is every line strictly between the two
// marker lines, joined with "\n", with no trailing newline. Marker lines never
// appear in the output. `/* */` is a comment in both CSS and JS, so the markers
// change neither rendering nor behaviour.
//
// Shapes opt in independently. Dashboard, comparison and editorial share their
// marked parts with the first-render builders. Use --json to list them.
// Parts in the `document` shape:
//   css      everything inside <style>
//   demo-css demo scorer and table styles, contained in css; omit for plain prose
//   js-head  clipboard helper, ARTIFACT_PATH + data delimiters, footer
//            timestamp, scroll-spy TOC, per-section copy-as-prompt
//   js-foot  footnote-ref scroll + flash handler
// The script between js-head and js-foot is the example's own demo widgets
// (flatten-test scorer, sortable table). They bind to element ids that exist
// only in the example body, so a builder leaves them out.
//
// Exit codes: 0 ok · 1 marker problem (missing, unpaired, duplicated) ·
// 2 usage or unknown shape. Errors go to stderr and name what is available.
//
// --examples-dir <dir>: read <dir>/<shape>.html instead of the repo examples/.
// For tests; not part of the builder contract.

import fs from 'node:fs';
import { readRegular } from './lib/local-files.mjs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { readParts } from './lib/scaffold.mjs';

const USAGE = 'usage: extract-scaffold.mjs <shape> (--part <name> | --json)';

function fail(code, msg) {
  console.error('extract-scaffold: ' + msg);
  process.exit(code);
}

function parseArgs(argv) {
  const opts = { shape: null, part: null, json: false, examplesDir: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--json') opts.json = true;
    else if (a === '--part' || a === '--examples-dir') {
      const v = argv[++i];
      if (v === undefined || v.startsWith('--')) fail(2, `${a} needs a value\n${USAGE}`);
      if (a === '--part') opts.part = v; else opts.examplesDir = v;
    } else if (a.startsWith('--')) fail(2, `unknown option ${a}\n${USAGE}`);
    else if (opts.shape === null) opts.shape = a;
    else fail(2, `unexpected argument ${a}\n${USAGE}`);
  }
  if (!opts.shape || opts.json === Boolean(opts.part)) fail(2, USAGE);
  return opts;
}

const opts = parseArgs(process.argv.slice(2));
const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const examplesDir = opts.examplesDir ? path.resolve(opts.examplesDir) : path.join(repo, 'examples');
const shapesOnDisk = () => {
  try {
    return fs.readdirSync(examplesDir).filter(f => f.endsWith('.html')).map(f => f.slice(0, -5)).sort();
  } catch { return []; }
};

// The shape is a bare name, never a path: no reads outside the examples dir.
const file = path.join(examplesDir, `${opts.shape}.html`);
if (!/^[a-z0-9][a-z0-9-]*$/.test(opts.shape) || !fs.lstatSync(file, { throwIfNoEntry: false })?.isFile()) {
  fail(2, `unknown shape "${opts.shape}": no ${opts.shape}.html in ${examplesDir}\n  shapes: ${shapesOnDisk().join(', ') || '(none)'}`);
}

const rel = path.relative(process.cwd(), file);
const label = rel && !rel.startsWith('..') ? rel : file;
let parts;
try { parts = readParts(readRegular(file, 'utf8'), label); }
catch (error) { fail(1, error.message); }
if (parts.size === 0) {
  fail(1, `${label} has no scaffold markers (this shape has not opted in). Add /* scaffold:<part>:begin */ … /* scaffold:<part>:end */ comments to it.`);
}

if (opts.json) {
  process.stdout.write(JSON.stringify({ shape: opts.shape, parts: Object.fromEntries(parts) }, null, 2) + '\n');
} else {
  if (!parts.has(opts.part)) {
    fail(1, `${label} has no marker scaffold:${opts.part}:begin\n  parts: ${[...parts.keys()].join(', ')}`);
  }
  process.stdout.write(parts.get(opts.part) + '\n');
}
