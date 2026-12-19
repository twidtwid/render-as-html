#!/usr/bin/env node
// Trusted local candidates only: lint the entire set before executing any scripts.
import path from 'node:path';
import fs from 'node:fs';
import { checkDirectory } from './lib/local-files.mjs';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { pair } from './lib/publication.mjs';

const usage = 'usage: node scripts/validate.mjs [--against prior.html] [--allow-dropped-id ID] [--allow-sensitive KIND] [--longform] [--published] candidate.html [more.html ...]';
const files = new Set();
const flags = [];
const args = process.argv.slice(2);
let prior;
function invalid() {
  console.error(usage);
  process.exit(2);
}
while (args.length) {
  const arg = args.shift();
  if (arg === '--help') { console.log(usage); process.exit(0); }
  if (arg === '--published' || arg === '--longform') flags.push(arg);
  else if (arg === '--against' || arg === '--allow-dropped-id' || arg === '--allow-sensitive') {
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
  for (const file of inputs) {
    const target = checkDirectory(file);
    if (!fs.lstatSync(target).isFile()) throw Error('Expected regular files for all candidates and priors');
  }
} catch (error) {
  console.error('validate: ' + error.message);
  process.exit(2);
}

function run(script, args) {
  const src = fileURLToPath(new URL(script, import.meta.url));
  const result = spawnSync(process.execPath, [src, ...args], { stdio: 'inherit' });
  if (result.status !== 0) process.exit(result.status ?? 2);
}
if (prior) {
  for (const file of files) {
    run('lint-artifact.mjs', [...flags, '--against', baselineFor(file), file]);
  }
} else run('lint-artifact.mjs', [...flags, ...files]);
for (const file of files) run('phone-check.mjs', [file]);
