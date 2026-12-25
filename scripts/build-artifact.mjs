#!/usr/bin/env node
// A first render, optionally followed by the same validation CLI in-process.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { checkDirectory, readRegular } from './lib/local-files.mjs';
import { loadHeroDataUri, setHeroOverride } from './lib/build-shape.mjs';
import { suggestShape } from './route.mjs';

const shapes = ['dashboard', 'document', 'editorial', 'comparison',
  'timeline', 'runbook', 'triage-board', 'developer', 'execution-log',
  'network-map', 'calculator', 'itinerary', 'deck-review', 'visual-compare', 'last30days'];
const usage = 'usage: node scripts/build-artifact.mjs --shape ' + shapes.join('|') +
  ' [--spec spec.json|-] [--out new.html] [--hero image] [--hero-alt text] [--hero-caption text]' +
  ' [--validate] [--inject-og] [--published] [--sizes WxH,...] [--longform] [--allow-sensitive KIND] [--no-illo] [spec.json|- new.html]';

try {
  const { values, positionals } = parseArgs({ allowPositionals: true, options: {
    shape: { type: 'string' },
    spec: { type: 'string' },
    out: { type: 'string' },
    hero: { type: 'string' },
    'hero-alt': { type: 'string' },
    'hero-caption': { type: 'string' },
    validate: { type: 'boolean' },
    'inject-og': { type: 'boolean' },
    published: { type: 'boolean' },
    sizes: { type: 'string' },
    longform: { type: 'boolean' },
    'allow-sensitive': { type: 'string', multiple: true },
    'no-illo': { type: 'boolean' },
    help: { type: 'boolean' },
  } });
  if (values.help) { console.log(usage); process.exit(0); }
  if (!values.shape) throw Error(usage);
  if (!shapes.includes(values.shape)) {
    const suggested = suggestShape(values.shape);
    const hint = suggested && shapes.includes(suggested)
      ? `Unknown shape "${values.shape}". Did you mean --shape ${suggested}? Run: render-as-html plan --intent "${values.shape}"`
      : `Unknown shape "${values.shape}". Valid shapes: ${shapes.join(', ')}. Run: render-as-html plan --intent "<your task>"`;
    throw Error(hint);
  }
  let src, dest;
  if (values.spec !== undefined || values.out !== undefined) {
    if (values.spec === undefined || values.out === undefined || positionals.length !== 0) {
      throw Error('Use either (--spec <file|-> --out <new.html>) or two positional arguments (<spec.json|-> <new.html>)');
    }
    src = values.spec;
    dest = values.out;
  } else {
    if (positionals.length !== 2) throw Error(usage);
    [src, dest] = positionals;
  }
  const inject = values['inject-og'] || values.published;
  const runValidate = values.validate || inject;
  const allowSensitive = values['allow-sensitive'] ?? [];
  if (!runValidate && (values.sizes !== undefined || values.longform || allowSensitive.length)) {
    throw Error('--sizes, --longform and --allow-sensitive require --validate, --inject-og or --published');
  }
  if (values.sizes !== undefined && (!values.sizes.trim() || values.sizes.startsWith('-'))) throw Error(usage);
  if (allowSensitive.some(kind => !kind.trim() || kind.startsWith('-'))) throw Error(usage);
  if (values['no-illo']) process.env.RENDER_AS_HTML_ILLO = '0';
  const hasHeroFlags = values.hero !== undefined || values['hero-alt'] !== undefined || values['hero-caption'] !== undefined;
  const start = performance.now();
  if (values.shape === 'last30days') {
    const script = fileURLToPath(new URL('./build-last30days.py', import.meta.url));
    const target = checkDirectory(dest);
    if (!/^[\w][\w .-]*\.html$/.test(path.basename(target))) throw Error('Use a plain .html basename');
    // The Python builder owns exclusive creation and embeds the final basename.
    let input;
    if (hasHeroFlags) {
      const raw = src === '-' ? fs.readFileSync(0, 'utf8') : readRegular(src, 'utf8');
      const spec = JSON.parse(raw);
      if (values.hero !== undefined) spec.heroImage = loadHeroDataUri(values.hero, process.cwd());
      if (values['hero-alt'] !== undefined) spec.heroAlt = values['hero-alt'];
      if (values['hero-caption'] !== undefined) spec.heroCaption = values['hero-caption'];
      input = { input: JSON.stringify(spec), stdio: ['pipe', 'inherit', 'inherit'] };
    } else if (src === '-') {
      input = { stdio: 'inherit' };
    } else {
      const raw = readRegular(src, 'utf8');
      const spec = JSON.parse(raw);
      const ref = spec.heroImage ?? spec.hero_image;
      if (typeof ref === 'string' && ref.trim() && !/^(?:data:|https?:)/i.test(ref)) {
        const uri = loadHeroDataUri(ref, path.dirname(path.resolve(src)));
        if ('heroImage' in spec) spec.heroImage = uri;
        if ('hero_image' in spec) spec.hero_image = uri;
        input = { input: JSON.stringify(spec), stdio: ['pipe', 'inherit', 'inherit'] };
      } else {
        input = { input: raw, stdio: ['pipe', 'inherit', 'inherit'] };
      }
    }
    const result = spawnSync('python3', [script, '-', target], input);
    if (result.error) throw result.error;
    if (result.status !== 0) process.exit(result.status ?? 1);
  } else {
    if (hasHeroFlags) {
      setHeroOverride({
        heroImage: values.hero,
        heroAlt: values['hero-alt'],
        heroCaption: values['hero-caption'],
        baseDir: process.cwd(),
      });
    }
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
