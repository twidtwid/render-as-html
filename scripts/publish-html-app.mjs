#!/usr/bin/env node
// Explicit public upload of one self-contained page and its sibling card.
// API contract: https://ht-ml.app/llms.txt
import { createHash } from 'node:crypto';
import path from 'node:path';
import { attrValue, metadata } from './lib/html-checks.mjs';
import { completePng, readRegular } from './lib/local-files.mjs';
import { scanSensitive } from './lib/publication.mjs';

const sites = 'https://api.ht-ml.app/v1/sites';
const usage = 'Usage: node scripts/publish-html-app.mjs [--dry-run] <artifact.html>';
class PublishError extends Error {}
function fail(message) { throw new PublishError(message); }

function scan(html) {
  const { fails, warns } = scanSensitive(html);
  if (fails.length) fail(fails.join('\n'));
  return warns;
}

// Escape one interior ASCII digit in long citation IDs. Escaping the first
// digit would leave the two digits of %3x adjacent to the rest of the ID.
// Preserve the authority, fragments, entities, existing escapes and link text.
function citation(url) {
  return url.replace(/^(https?:\/\/[^/?#\s]+)([^#\s]*)/i, (_, host, rest) =>
    host + rest.replace(/%[\da-f]{2}|\d+/gi, run => {
      if (run.startsWith('%') || run.length < 13 || run.length > 19) return run;
      return run.slice(0, 8) + '%3' + run.slice(8);
    }));
}

// Visit actual start tags, skipping comments and raw text. Consume whole
// attributes so strings such as title='href="..."' are never rewritten.
const tags = /<!--[\s\S]*?-->|<(script|style|title|textarea)\b(?:"[^"]*"|'[^']*'|[^"'<>])*>[\s\S]*?<\/\1\s*>|<\/?[a-z](?:"[^"]*"|'[^']*'|[^"'<>])*>/gi;
const attributes = /\s+([^\s"'<>/=]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>\x60]+))/g;
const managed = new Set(['og:url', 'og:image', 'og:image:url', 'og:image:secure_url',
  'og:image:width', 'og:image:height', 'og:image:type', 'twitter:card',
  'twitter:image', 'twitter:image:src', 'og-card-source']);

function prepare(html, name, png) {
  let inHead = false, ready = false;
  const clean = html.replace(tags, tag => {
    if (/^<head(?:\s|>)/i.test(tag)) inHead = true;
    if (inHead && /^<\/head\s*>/i.test(tag)) {
      if (ready) fail('Expected one head.');
      ready = true;
      inHead = false;
      return '<link rel="image_src" href="' + name + '">\n' + tag;
    }
    if (inHead && /^<base\b/i.test(tag)) fail('Remove the base element before publishing.');
    if (inHead && /^<link\b/i.test(tag) && /\bimage_src\b/i.test(attrValue(tag, 'rel'))) return '';
    if (inHead && /^<meta\b/i.test(tag)) {
      const key = attrValue(tag, 'property') || attrValue(tag, 'name');
      if (managed.has(key.trim().toLowerCase())) return '';
    }
    if (!/^<(?:a|area)\s/i.test(tag)) return tag;
    return tag.replace(attributes, (attr, key, double, single, bare) => {
      if (key.toLowerCase() !== 'href') return attr;
      const url = double ?? single ?? bare;
      return attr.replace(url, () => citation(url));
    });
  });
  if (!ready) fail('Expected an HTML page with a head.');
  const marker = '<link rel="image_src" href="' + name + '">';
  const at = clean.indexOf(marker);
  if (at !== clean.lastIndexOf(marker)) fail('Ambiguous image link.');
  return (url = '') => {
    const image = url + name;
    const meta = [
      '<meta property="og:image" content="' + image + '">',
      '<meta property="og:image:width" content="' + png.readUInt32BE(16) + '">',
      '<meta property="og:image:height" content="' + png.readUInt32BE(20) + '">',
      '<meta name="twitter:card" content="summary_large_image">',
      '<meta name="twitter:image" content="' + image + '">',
    ];
    if (url) meta.push('<meta property="og:url" content="' + url + '">');
    return clean.slice(0, at) + meta.join('\n') + '\n' + clean.slice(at);
  };
}

function preflight(file) {
  let html, png;
  try { html = readRegular(file, 'utf8'); }
  catch { fail('Cannot read the HTML. Use a regular file.'); }
  const warnings = scan(html);
  const name = path.basename(file).replace(/\.html?$/i, '.og.png');
  if (!/^[\w-][\w.-]*\.og\.png$/.test(name)) fail('Use a simple filename such as brief.html.');
  if (/episode-data|data-shape\s*=\s*["']podcast["']/i.test(html))
    fail('Publish podcast pairs together on a multi-file host.');
  const stamps = metadata(html).filter(tag => attrValue(tag, 'name').toLowerCase() === 'og-card-source');
  if (stamps.length) {
    const hash = createHash('sha256').update(html.replace(stamps[0], '')).digest('hex');
    if (stamps.length !== 1 || attrValue(stamps[0], 'content') !== 'sha256:' + hash)
      fail('Page changed since card capture. Run validation with --inject-og again.');
  }
  try { png = readRegular(path.join(path.dirname(file), name)); }
  catch { fail('Missing regular sibling .og.png. Run validation with --inject-og first.'); }
  if (!completePng(png)) fail('Invalid sibling PNG. Regenerate the card.');
  const render = prepare(html, name, png);
  const initial = render();
  for (const notice of new Set([...warnings, ...scan(initial)])) console.error('Warning: ' + notice);
  return { name, png, render, initial };
}

// Only fixed diagnostics reach the CLI. Never print request objects, exception
// details or response bodies, even on malformed responses or HTTP errors.
async function request(step, url, options, read) {
  try {
    const response = await fetch(url, { ...options, redirect: 'manual', signal: AbortSignal.timeout(30_000) });
    if (options.method ? !response.ok : response.status !== 200)
      fail(step + ' failed (HTTP ' + response.status + ').');
    if (read) return await read(response);
    await response.body?.cancel();
  } catch (err) {
    if (err instanceof PublishError) throw err;
    fail(step + ' failed. Check connectivity or the service response.');
  }
}

function page(html, headers = {}) {
  return { headers: { ...headers, 'Content-Type': 'application/json' }, body: JSON.stringify({ html_content: html }) };
}

async function publish({ name, png, render, initial }) {
  console.error('Publishing a public page and image. Anyone can read or index them.');
  const created = await request('Create site', sites, { method: 'POST', ...page(initial) }, r => r.json());
  const { site_id: id, url, update_key: key } = created ?? {};
  if (typeof id !== 'string' || !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(id)
      || url !== 'https://' + id + '.ht-ml.app/' || typeof key !== 'string' || !/^[!-~]+$/.test(key)
      || url.includes(key)) fail('Invalid site response. A public page may already exist.');
  const api = sites + '/' + id;
  const headers = { Authorization: 'Bearer ' + key };
  const image = url + name;
  try {
    const form = new FormData();
    form.set('file', new Blob([png], { type: 'image/png' }), name);
    await request('Upload card', api + '/assets?relative_path=' + encodeURIComponent(name),
      { method: 'POST', headers, body: form });
    await request('Update metadata', api, { method: 'PUT', ...page(render(url), headers) });
    await request('Verify page', url, {}, async response => {
      const live = metadata(await response.text());
      for (const [property, value] of [['og:url', url], ['og:image', image], ['twitter:image', image]]) {
        const matches = live.filter(t => attrValue(t, property === 'twitter:image' ? 'name' : 'property') === property);
        if (matches.length !== 1 || attrValue(matches[0], 'content') !== value)
          fail('Verify page failed. Missing or stale social metadata.');
      }
    });
    await request('Verify card', image, {}, async response => {
      if (!/^image\/png(?:;|$)/i.test(response.headers.get('content-type') || '')
          || !png.equals(Buffer.from(await response.arrayBuffer())))
        fail('Verify card failed. Expected the uploaded PNG.');
    });
  } catch (err) {
    console.error('Site created at ' + url + ' but publication is incomplete.');
    throw err;
  }
  console.log(url + '\n' + image);
}

async function main(args) {
  if (args.length === 1 && ['--help', '-h'].includes(args[0])) return console.log(usage);
  const dry = args.includes('--dry-run');
  const files = args.filter(arg => arg !== '--dry-run');
  if (args.length !== (dry ? 2 : 1) || files.length !== 1 || files[0].startsWith('-') || !/\.html?$/i.test(files[0]))
    fail(usage);
  const checked = preflight(files[0]);
  if (dry) return console.log('Dry run passed. HTML and sibling PNG checked. Nothing uploaded.');
  await publish(checked);
}

main(process.argv.slice(2)).catch(err => {
  console.error(err instanceof PublishError ? err.message : 'Unable to publish this artifact.');
  process.exitCode = 1;
});
