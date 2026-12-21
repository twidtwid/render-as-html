// Only generated card frames may load before the publication preflight.
// Keep candidate HTML and PNGs private until every file passes every size.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { buildCardHtml, injectCardMetadata } from '../../bin/og-card.mjs';
import { checkPages } from '../phone-check.mjs';
import { checkDirectory, completePng, install, outputStat, readRegular, verifyUnchanged } from './local-files.mjs';

export async function validateWithCards(files, flags, phone, reserved, unchanged) {
  const snapshots = new Map();
  const dirs = new Map();
  const outputs = new Set(reserved);
  const jobs = [...files].map(file => {
    const target = checkDirectory(file);
    const dir = path.dirname(target);
    if (!dirs.has(dir)) dirs.set(dir, String(dirs.size));
    const name = path.basename(file);
    if (!/\.html?$/i.test(name)) throw Error('Card injection needs an HTML file');
    const card = name.replace(/\.html?$/i, '.og.png');
    const output = path.join(dir, card);
    if (outputs.has(output)) throw Error('Card outputs must differ from other outputs and all inputs');
    outputs.add(output);
    const prior = outputStat(target);
    const source = readRegular(target, 'utf8');
    const html = injectCardMetadata(source, card, true);
    snapshots.set(file, html);
    return { target, prior, source, name, html, output, card, previous: outputStat(output, true), group: dirs.get(dir) };
  });
  unchanged();
  async function prepare(profile, capture) {
    const start = performance.now();
    const staged = [];
    for (const job of jobs) {
      const dir = path.join(profile, job.group);
      fs.mkdirSync(dir, { recursive: true });
      job.png = await capture(buildCardHtml(job.source));
      if (!completePng(job.png) || job.png.readUInt32BE(16) !== 1200 || job.png.readUInt32BE(20) !== 630)
        throw Error('Chrome produced an invalid social card');
      fs.writeFileSync(path.join(dir, job.card), job.png, { flag: 'wx' });
      const candidate = path.join(dir, job.name);
      fs.writeFileSync(candidate, job.html, { flag: 'wx' });
      staged.push(candidate);
    }
    console.log(`OG capture ${(performance.now() - start).toFixed(3)} ms`);
    const lint = fileURLToPath(new URL('../lint-artifact.mjs', import.meta.url));
    const run = spawnSync(process.execPath, [lint, ...flags, ...staged], { stdio: 'inherit' });
    if (run.status !== 0) throw Object.assign(Error('Card validation failed'), { status: run.status ?? 2 });
  }
  await checkPages([...files, ...phone], { snapshots, prepare });
  if (process.exitCode) return;
  unchanged();
  for (const job of jobs) verifyUnchanged(job.target, job.prior);
  for (const job of jobs) {
    install(job.output, job.png, job.previous);
    if (job.source !== job.html) install(job.target, job.html, job.prior);
    console.log('wrote ' + job.output);
  }
}
