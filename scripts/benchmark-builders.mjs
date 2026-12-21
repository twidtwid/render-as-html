#!/usr/bin/env node
// Opt-in wall clock benchmark. Compare identical inputs and viewport budgets.
// Pass a checkout as the second argument to measure the original CLI pair.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const runs = Number(process.argv[2] ?? 3);
if (!Number.isSafeInteger(runs) || runs < 1) throw Error('Expected a positive run count');
const baseline = path.resolve(process.argv[3] ?? root);
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'benchmark-builders-'));
const flags = ['--published', '--sizes', '1440x900,375x812,594x368'];
const samples = {};
function timed(key, action) {
  const start = process.hrtime.bigint();
  action();
  (samples[key] ??= []).push(Number(process.hrtime.bigint() - start) / 1e6);
}
function run(cwd, ...args) {
  execFileSync(process.execPath, args, { cwd, stdio: ['ignore', 'pipe', 'inherit'] });
}

try {
  for (let i = 0; i < runs; i++) {
    const dir = path.join(tmp, String(i));
    fs.mkdirSync(dir);
    for (const shape of ['dashboard', 'comparison', 'editorial', 'document']) {
      timed(shape, () => run(root, 'scripts/build-artifact.mjs', '--shape', shape,
        `tests/fixtures/${shape}.json`, path.join(dir, shape + '.html')));
    }
    const orig = path.join(dir, 'dashboard.html');
    const copy = path.join(dir, 'copy', 'dashboard.html');
    fs.mkdirSync(path.dirname(copy));
    fs.copyFileSync(orig, copy);
    const separate = () => timed('separate', () => {
      timed('og', () => run(baseline, 'bin/og-card.mjs', orig, '--inject'));
      timed('validation', () => run(baseline, 'scripts/validate.mjs', ...flags, orig));
    });
    const combined = () => timed('combined', () =>
      run(root, 'scripts/validate.mjs', '--inject-og', ...flags, copy));
    // Alternate launch order to reduce cache and startup bias.
    for (const method of i % 2 ? [combined, separate] : [separate, combined]) method();
    if (!fs.readFileSync(orig).equals(fs.readFileSync(copy))) throw Error('Injected HTML differs');
    timed('endToEnd', () => run(root, 'scripts/build-artifact.mjs', '--shape', 'dashboard',
      '--validate', '--inject-og', '--published', 'tests/fixtures/dashboard.json', path.join(dir, 'report.html')));
  }
  const median = values => {
    const sorted = values.slice().sort((a, b) => a - b);
    return (sorted[Math.floor((runs - 1) / 2)] + sorted[Math.floor(runs / 2)]) / 2;
  };
  const medianMs = Object.fromEntries(Object.entries(samples).map(([key, times]) => [key, median(times)]));
  console.log(JSON.stringify({ samplesMs: samples, medianMs, speedup: medianMs.separate / medianMs.combined }, null, 2));
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
