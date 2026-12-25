#!/usr/bin/env node
// Trusted local candidates only: lint the entire set before executing any scripts.
import path from 'node:path';
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { checkDirectory, outputStat, readRegular } from './lib/local-files.mjs';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { pair } from './lib/publication.mjs';
import { resolveConfig } from './config.mjs';
import { attrValue } from './lib/html-checks.mjs';
import { runLint } from './lint-artifact.mjs';

const usage = 'usage: node scripts/validate.mjs [--against prior.html] [--allow-dropped-id ID] [--allow-dropped-key KEY] [--sizes 375x812,594x368] [--screenshot out.png] [--allow-sensitive KIND] [--longform] [--custom] [--published] [--inject-og] candidate.html [more.html ...]';
const files = new Set();
const flags = [];
const phone = [];
let screenshot, sizes, inject = false;
const args = process.argv.slice(2);
let prior;
function invalid() {
  console.error(usage);
  process.exit(2);
}
while (args.length) {
  const arg = args.shift();
  if (arg === '--help') { console.log(usage); process.exit(0); }
  if (arg === '--published' || arg === '--longform' || arg === '--custom') flags.push(arg);
  else if (arg === '--inject-og') inject = true;
  else if (arg === '--screenshot' || arg === '--sizes') {
    if (!args[0] || args[0].startsWith('--')) invalid();
    if (arg === '--screenshot') {
      if (screenshot) invalid();
      screenshot = path.resolve(args.shift());
    } else {
      if (sizes) invalid();
      sizes = args.shift();
      phone.push('--sizes', sizes);
    }
  } else if (['--against', '--allow-dropped-id', '--allow-dropped-key', '--allow-sensitive'].includes(arg)) {
    if (!args[0] || args[0].startsWith('--')) invalid();
    if (arg === '--against') {
      if (prior) invalid();
      prior = path.resolve(args.shift());
    } else flags.push(arg, args.shift());
  } else if (arg.startsWith('-')) invalid();
  else files.add(path.resolve(arg));
}
if (!files.size || (prior && files.size !== 1)) invalid();
const first = [...files][0];
const isPair = pair.includes(path.basename(first));
if (prior && isPair && path.basename(prior) !== path.basename(first)) invalid();
for (const file of [...files]) {
  if (pair.includes(path.basename(file))) {
    for (const name of pair) files.add(path.join(path.dirname(file), name));
  }
}

const baselineFor = file => file === first ? prior : path.join(path.dirname(prior), path.basename(file));
const inputs = new Set(files);
if (prior) for (const file of files) inputs.add(baselineFor(file));
try {
  if (screenshot) {
    screenshot = checkDirectory(screenshot);
    outputStat(screenshot, true);
    phone.push('--screenshot', screenshot);
  }
  for (const file of inputs) {
    const target = checkDirectory(file);
    if (!fs.lstatSync(target).isFile()) throw Error('Expected regular files for all candidates and priors');
    if (screenshot && fs.existsSync(screenshot) && fs.realpathSync.native(target) === fs.realpathSync.native(screenshot))
      throw Error('Screenshot output must differ from every candidate and prior');
  }
} catch (error) {
  console.error('validate: ' + error.message);
  process.exit(2);
}

// Lint and the phone check each read the candidate by path. Record what was on
// disk before the first read and confirm it after the last one, so exit 0 means
// that both steps saw the same bytes.
const digest = file => createHash('sha256').update(readRegular(file)).digest('hex');
const digests = new Map();
try {
  for (const file of files) digests.set(file, digest(file));
} catch (error) {
  console.error('validate: ' + error.message);
  process.exit(2);
}
function unchanged() {
  for (const [file, before] of digests) {
    let after;
    try { after = digest(file); } catch { /* missing or no longer a regular file */ }
    if (after !== before) {
      console.error('validate: ' + path.basename(file) + ' changed during validation; run validate again');
      process.exit(2);
    }
  }
}

// A signal goes to the running step, which removes its own Chrome and profile.
// validate exits only after that step has ended.
let current, stopped = 0, inBrowser = false;
for (const [signal, code] of [['SIGINT', 130], ['SIGTERM', 143]]) {
  process.on(signal, () => {
    stopped ||= code;
    if (current) current.kill(signal);
    else if (!inBrowser) process.exit(stopped);
  });
}
function run(script, args) {
  const src = fileURLToPath(new URL(script, import.meta.url));
  return new Promise(resolve => {
    current = spawn(process.execPath, [src, ...args], { stdio: 'inherit' });
    current.on('error', () => process.exit(2));
    current.on('close', status => {
      current = undefined;
      if (stopped) process.exit(stopped);
      if (status !== 0) process.exit(status ?? 2);
      resolve();
    });
  });
}
// Check the original paths first (including --against identity). The card
// path then lints the final bytes with the actual PNG before executing them.
const preflight = inject ? flags.filter(flag => flag !== '--published') : flags;
function lintInProcess(lintArgs) {
  const status = runLint(lintArgs);
  if (stopped) process.exit(stopped);
  if (status !== 0) process.exit(status);
}
if (prior) {
  for (const file of files) {
    lintInProcess([...preflight, '--against', baselineFor(file), file]);
  }
} else lintInProcess([...preflight, ...files]);
if (inject) {
  const { validateWithCards } = await import('./lib/validate-og.mjs');
  if (!sizes) phone.push('--sizes', '1440x900,375x812,594x368');
  inBrowser = true; // checkPages owns signal cleanup until Chrome exits.
  try {
    const reserved = [...inputs].map(checkDirectory);
    if (screenshot) reserved.push(screenshot);
    await validateWithCards(files, flags, phone, reserved, unchanged);
  } catch (error) {
    console.error('validate: ' + error.message);
    process.exitCode = error.status ?? 2;
  }
  if (stopped || process.exitCode) process.exit(stopped || process.exitCode);
} else {
  await run('phone-check.mjs', [...files, ...phone]);
  unchanged();
}

// Non-blocking reminder when illo is enabled in user config/env and a reading/hybrid
// artifact has no embedded raster hero illustration yet.
try {
  const cfg = resolveConfig();
  if (cfg.illo?.enabled) {
    const ILLO_SHAPES = new Set(['editorial', 'document', 'podcast', 'last30days', 'timeline']);
    const RASTER_RE = /data:image\/(?:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]{4000,}/i;
    for (const file of files) {
      if (path.basename(file) === 'annotated-transcript.html') continue;
      const html = fs.readFileSync(file, 'utf8');
      const shape = attrValue(html.replace(/<!--[\s\S]*?-->/g, '').match(/<html\b[^>]*>/i)?.[0] || '', 'data-shape').toLowerCase();
      if (ILLO_SHAPES.has(shape) && !RASTER_RE.test(html)) {
        console.log(
          `NOTE  ${path.basename(file)}: illo is enabled (character: ${cfg.illo.character}) but no embedded raster illustration was found — add a hero illo or set RENDER_AS_HTML_ILLO=0.`
        );
      }
    }
  }
} catch { /* never fail validation on optional user config read */ }
