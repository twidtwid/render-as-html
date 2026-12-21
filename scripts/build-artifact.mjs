#!/usr/bin/env node
// A first render, optionally followed by the same validation CLI in-process.
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { checkDirectory, readRegular } from './lib/local-files.mjs';

const shapes = ['dashboard', 'document', 'editorial', 'comparison',
  'timeline', 'runbook', 'triage-board', 'developer', 'execution-log',
  'network-map', 'calculator', 'itinerary', 'deck-review', 'visual-compare', 'last30days'];
const usage = 'usage: node scripts/build-artifact.mjs --shape ' + shapes.join('|') +
  ' [--validate] [--inject-og] [--published] [--sizes WxH,...] [--longform] [--allow-sensitive KIND] [--no-illo] spec.json|- new.html';

try {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: {
    shape: { type: 'string' }, validate: { type: 'boolean' }, 'inject-og': { type: 'boolean' },
    published: { type: 'boolean' }, sizes: { type: 'string' }, longform: { type: 'boolean' },
    'allow-sensitive': { type: 'string', multiple: true },
    'no-illo': { type: 'boolean' }, help: { type: 'boolean' },
  } });
  if (values.help) { console.log(usage); process.exit(0); }
  if (!shapes.includes(values.shape) || positionals.length !== 2) throw Error(usage);
  const inject = values['inject-og'] || values.published;
  const runValidate = values.validate || inject;
  const allowSensitive = values['allow-sensitive'] ?? [];
  if (!runValidate && (values.sizes !== undefined || values.longform || allowSensitive.length)) {
    throw Error('--sizes, --longform and --allow-sensitive require --validate, --inject-og or --published');
  }
  if (values.sizes !== undefined && (!values.sizes.trim() || values.sizes.startsWith('-'))) throw Error(usage);
  if (allowSensitive.some(kind => !kind.trim() || kind.startsWith('-'))) throw Error(usage);
  const [src, dest] = positionals;
  if (values['no-illo']) process.env.RENDER_AS_HTML_ILLO = '0';
  const start = performance.now();
  if (values.shape === 'last30days') {
    const script = fileURLToPath(new URL('./build-last30days.py', import.meta.url));
    const target = checkDirectory(dest);
    if (!/^[\w][\w .-]*\.html$/.test(path.basename(target))) throw Error('Use a plain .html basename');
    // The Python builder owns exclusive creation and embeds the final basename.
    const input = src === '-' ? { stdio: 'inherit' } :
      { input: readRegular(src), stdio: ['pipe', 'inherit', 'inherit'] };
    const result = spawnSync('python3', [script, '-', target], input);
    if (result.error) throw result.error;
    if (result.status !== 0) process.exit(result.status ?? 1);
  } else {
    process.argv.splice(2, Infinity, src, dest);
    await import(`./build-${values.shape}.mjs`);
    if (process.exitCode) process.exit(process.exitCode);
  }
  const built = performance.now();
  if (runValidate) {
    const args = ['--sizes', values.sizes ?? '1440x900,375x812,594x368'];
    if (inject) args.push('--inject-og');
    if (values.published) args.push('--published');
    if (values.longform) args.push('--longform');
    for (const kind of allowSensitive) args.push('--allow-sensitive', kind);
    process.argv.splice(2, Infinity, ...args, path.resolve(dest));
    await import('./validate.mjs');
    if (process.exitCode) process.exit(process.exitCode);
    const end = performance.now();
    console.log(`Build ${(built - start).toFixed(3)} ms · ${inject ? 'OG + ' : ''}validation ${(end - built).toFixed(3)} ms · total ${(end - start).toFixed(3)} ms`);
    console.log('HTML ' + path.resolve(dest));
    if (inject) console.log('OG ' + path.resolve(dest).replace(/\.html$/, '.og.png'));
  }
} catch (error) {
  console.error('build-artifact: ' + error.message);
  process.exitCode = 2;
}
