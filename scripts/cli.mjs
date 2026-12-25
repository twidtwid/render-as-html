// CWD-independent unified CLI for render-as-html (stdlib only).
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { getShape, listShapes, minimalSpec, planIntent, suggestShape } from './route.mjs';

const SCRIPTS_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_DIR = path.resolve(SCRIPTS_DIR, '..');
const PKG_VERSION = JSON.parse(fs.readFileSync(path.join(REPO_DIR, 'package.json'), 'utf8')).version;

const HELP = `render-as-html v${PKG_VERSION} — cwd-independent CLI for self-contained HTML artifacts

Usage:
  render-as-html plan --intent "<description>" [--json]
  render-as-html schema <shape>
  render-as-html build --shape <shape> --spec <file|-> --out <out.html> [--hero <img-file>] [--hero-alt <text>] [--hero-caption <text>] [--validate] [--inject-og] [--published] [--sizes WxH,...] [--longform] [--allow-sensitive KIND] [--no-illo]
  render-as-html validate [--against <prior.html>] [--custom] [--published] [--inject-og] [--sizes WxH,...] [--screenshot <out.png>] [--longform] [--allow-dropped-id ID] [--allow-dropped-key KEY] [--allow-sensitive KIND] <file.html ...>

Aliases:
  route   same as plan

Examples:
  render-as-html plan --intent "security assessment with findings and recommendations" --json
  render-as-html schema editorial > spec.json
  render-as-html build --shape editorial --spec spec.json --out report.html --hero hero.jpg --validate
  render-as-html validate report.html
`;

function resolveUserPath(value) {
  if (!value || value === '-' || /^data:/i.test(value)) return value;
  return path.resolve(process.cwd(), value);
}

function runScript(scriptName, args) {
  const scriptPath = path.join(SCRIPTS_DIR, scriptName);
  const result = spawnSync(process.execPath, [scriptPath, ...args], {
    cwd: process.cwd(),
    stdio: 'inherit',
  });
  if (result.error) {
    console.error(`render-as-html: ${result.error.message}`);
    return 1;
  }
  return result.status ?? 1;
}

function cmdPlan(args) {
  let intentParts = [];
  let asJson = false;
  let override;
  let task;
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--json') asJson = true;
    else if (a === '--intent') {
      const val = args[++i];
      if (!val) {
        console.error('render-as-html plan: --intent requires text');
        return 2;
      }
      intentParts.push(val);
    } else if (a === '--override') {
      override = args[++i];
    } else if (a === '--task') {
      task = args[++i];
    } else if (a === '-h' || a === '--help') {
      console.log('usage: render-as-html plan --intent "<description>" [--json]');
      return 0;
    } else if (a.startsWith('-')) {
      console.error(`render-as-html plan: unknown option ${a}`);
      return 2;
    } else {
      intentParts.push(a);
    }
  }
  const intent = intentParts.join(' ').trim();
  if (!intent && !override && !task) {
    console.error('usage: render-as-html plan --intent "<description>" [--json]');
    return 2;
  }
  const plan = planIntent(intent, { override, task });
  if (asJson) {
    console.log(JSON.stringify(plan, null, 2));
  } else if (!plan.shape) {
    console.log(plan.rationale);
    console.log('Available shapes: ' + listShapes().map(s => s.id).join(', '));
  } else {
    console.log(`Shape:        ${plan.shape} (${plan.register} · ${plan.task})`);
    console.log(`Rationale:    ${plan.rationale}`);
    console.log(`Interactions: ${plan.interactions.join(', ')}`);
    console.log(`Hero rule:    ${plan.heroRule}`);
    console.log(`Command:      ${plan.command}`);
    if (plan.commandWithHero && plan.commandWithHero !== plan.command) {
      console.log(`With hero:    ${plan.commandWithHero}`);
    }
    console.log(`Schema:       ${plan.builder === path.join(REPO_DIR, 'bin', 'render-as-html') ? `${plan.builder} schema ${plan.shape}` : `render-as-html schema ${plan.shape}`}`);
  }
  return plan.shape ? 0 : 1;
}

function cmdSchema(args) {
  if (!args.length || args.includes('-h') || args.includes('--help')) {
    console.log('usage: render-as-html schema <shape>');
    console.log('shapes: ' + listShapes().map(s => s.id).join(', '));
    return args.length ? 0 : 2;
  }
  const id = args[0];
  const shape = getShape(id);
  if (!shape) {
    const suggested = suggestShape(id);
    const hint = suggested ? ` Did you mean "${suggested}"?` : '';
    console.error(`render-as-html schema: unknown shape "${id}".${hint} Run: render-as-html plan --intent "${id}"`);
    return 2;
  }
  console.log(JSON.stringify(minimalSpec(id), null, 2));
  return 0;
}

function cmdBuild(args) {
  const forwarded = [];
  const PATH_FLAGS = new Set(['--spec', '--out', '--hero']);
  const VALUE_FLAGS = new Set(['--shape', '--hero-alt', '--hero-caption', '--sizes', '--allow-sensitive']);
  const positionals = [];
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (PATH_FLAGS.has(a)) {
      const val = args[++i];
      if (val === undefined) {
        console.error(`render-as-html build: ${a} requires a value`);
        return 2;
      }
      forwarded.push(a, resolveUserPath(val));
    } else if (VALUE_FLAGS.has(a)) {
      const val = args[++i];
      if (val === undefined) {
        console.error(`render-as-html build: ${a} requires a value`);
        return 2;
      }
      forwarded.push(a, val);
    } else if (a.startsWith('-') && a !== '-') {
      forwarded.push(a);
    } else {
      positionals.push(resolveUserPath(a));
    }
  }
  return runScript('build-artifact.mjs', [...forwarded, ...positionals]);
}

function cmdValidate(args) {
  const forwarded = [];
  const PATH_FLAGS = new Set(['--against', '--screenshot']);
  const VALUE_FLAGS = new Set(['--sizes', '--allow-dropped-id', '--allow-dropped-key', '--allow-sensitive']);
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (PATH_FLAGS.has(a)) {
      const val = args[++i];
      if (val === undefined) {
        console.error(`render-as-html validate: ${a} requires a value`);
        return 2;
      }
      forwarded.push(a, resolveUserPath(val));
    } else if (VALUE_FLAGS.has(a)) {
      const val = args[++i];
      if (val === undefined) {
        console.error(`render-as-html validate: ${a} requires a value`);
        return 2;
      }
      forwarded.push(a, val);
    } else if (a.startsWith('-')) {
      forwarded.push(a);
    } else {
      forwarded.push(resolveUserPath(a));
    }
  }
  return runScript('validate.mjs', forwarded);
}

export function main(argv) {
  const [sub, ...rest] = argv;
  if (!sub || sub === '-h' || sub === '--help') {
    console.log(HELP);
    return 0;
  }
  if (sub === '-v' || sub === '--version') {
    console.log(PKG_VERSION);
    return 0;
  }
  if (sub === 'plan' || sub === 'route') return cmdPlan(rest);
  if (sub === 'schema') return cmdSchema(rest);
  if (sub === 'build') return cmdBuild(rest);
  if (sub === 'validate') return cmdValidate(rest);
  console.error(`render-as-html: unknown subcommand "${sub}". Run: render-as-html --help`);
  return 2;
}
