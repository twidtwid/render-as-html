#!/usr/bin/env node
// A first render, optionally followed by the same validation CLI in-process.
import path from 'node:path';
import { parseArgs } from 'node:util';

const shapes = ['dashboard', 'document', 'editorial', 'comparison'];
const usage = 'usage: node scripts/build-artifact.mjs --shape ' + shapes.join('|') +
  ' [--validate] [--inject-og] [--published] [--no-illo] spec.json|- new.html';

try {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: {
    shape: { type: 'string' }, validate: { type: 'boolean' }, 'inject-og': { type: 'boolean' },
    published: { type: 'boolean' }, 'no-illo': { type: 'boolean' }, help: { type: 'boolean' },
  } });
  if (values.help) { console.log(usage); process.exit(0); }
  if (!shapes.includes(values.shape) || positionals.length !== 2) throw Error(usage);
  const [src, dest] = positionals;
  if (values['no-illo']) process.env.RENDER_AS_HTML_ILLO = '0';
  const start = performance.now();
  process.argv.splice(2, Infinity, src, dest);
  await import(`./build-${values.shape}.mjs`);
  if (process.exitCode) process.exit(process.exitCode);
  const built = performance.now();
  const inject = values['inject-og'] || values.published;
  if (values.validate || inject) {
    const args = ['--sizes', '1440x900,375x812,594x368'];
    if (inject) args.push('--inject-og');
    if (values.published) args.push('--published');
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
