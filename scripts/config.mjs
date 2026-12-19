#!/usr/bin/env node
// config.mjs — user preferences for render-as-html (publish destination & illo defaults).
//
// Stored outside the repo at:
//   $RENDER_AS_HTML_CONFIG  or  ${XDG_CONFIG_HOME:-~/.config}/render-as-html/config.json
//
// Environment overrides (take precedence over config file):
//   RENDER_AS_HTML_DESTINATION     one of the 7 built-in publish destinations
//   RENDER_AS_HTML_ILLO            0/false/off/no (disable) or 1/true/on/yes (enable; default true)
//   RENDER_AS_HTML_ILLO_CHARACTER  illo character pack name (default "cadence")
//
// Usage:
//   node scripts/config.mjs show [--json]
//   node scripts/config.mjs path
//   node scripts/config.mjs init [--destination <id>] [--output-dir <dir>] [--illo <true|false>]
//                                [--character <name>] [--theme <auto|light|dark>]
//                                [--base-url <url>] [--serve-dir <dir>] [--project <name>]
//                                [--visibility <private|public>]
//   node scripts/config.mjs set <key> <value>

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const DESTINATIONS = Object.freeze({
  local: {
    id: 'local',
    label: 'Local folder',
    visibility: 'private',
    summary: 'Save to output_dir (default ~/Reports) and open locally in the browser.',
  },
  'tailscale-internal': {
    id: 'tailscale-internal',
    label: 'Tailscale (internal / tailnet-only)',
    visibility: 'private',
    summary: 'Serve over tailnet-only HTTPS via `tailscale serve` (never public Funnel).',
  },
  'tailscale-funnel': {
    id: 'tailscale-funnel',
    label: 'Tailscale Funnel (public)',
    visibility: 'public',
    summary: 'Publish over public HTTPS via `tailscale funnel`; requires --published scan + OG card.',
  },
  'ht-ml.app': {
    id: 'ht-ml.app',
    label: 'ht-ml.app (public)',
    visibility: 'public',
    summary: 'Publish to a public URL via `ht-ml` CLI; requires --published scan + OG card.',
  },
  'fly-sprite': {
    id: 'fly-sprite',
    label: 'Fly.io Sprite',
    visibility: 'public',
    summary: 'Host on a Fly.io Sprite microVM (supports private or public URL; public requires --published scan + OG card).',
  },
  'cloudflare-pages': {
    id: 'cloudflare-pages',
    label: 'Cloudflare Pages (public)',
    visibility: 'public',
    summary: 'Deploy static artifact folder via `wrangler pages deploy`; requires --published scan + OG card.',
  },
  'github-pages': {
    id: 'github-pages',
    label: 'GitHub Pages (public)',
    visibility: 'public',
    summary: 'Publish to a GitHub Pages repo/branch; requires --published scan + OG card.',
  },
});

export const VALID_DESTINATIONS = Object.freeze(Object.keys(DESTINATIONS));
export const VALID_THEMES = Object.freeze(['auto', 'light', 'dark']);
export const VALID_VISIBILITIES = Object.freeze(['private', 'public']);

const CHARACTER_RE = /^[a-z0-9][a-z0-9_-]{0,47}$/i;

export function parseBool(value, label = 'value') {
  if (typeof value === 'boolean') return value;
  const s = String(value ?? '').trim().toLowerCase();
  if (['1', 'true', 'yes', 'on'].includes(s)) return true;
  if (['0', 'false', 'no', 'off'].includes(s)) return false;
  throw new Error(`Invalid boolean for ${label}: ${JSON.stringify(value)} (use true/false or 1/0)`);
}

export function validateDestination(value) {
  const id = String(value ?? '').trim().toLowerCase();
  if (!Object.hasOwn(DESTINATIONS, id)) {
    throw new Error(`Unknown destination "${value}". Choose one of: ${VALID_DESTINATIONS.join(', ')}`);
  }
  return id;
}

export function validateCharacter(value) {
  const name = String(value ?? '').trim();
  if (!CHARACTER_RE.test(name)) {
    throw new Error(`Invalid illo character "${value}" (expected alphanumeric/hyphen/underscore, 1–48 chars)`);
  }
  return name.toLowerCase();
}

export function validateTheme(value) {
  const t = String(value ?? '').trim().toLowerCase();
  if (!VALID_THEMES.includes(t)) {
    throw new Error(`Invalid theme "${value}". Choose one of: ${VALID_THEMES.join(', ')}`);
  }
  return t;
}

export function validateVisibility(value) {
  const v = String(value ?? '').trim().toLowerCase();
  if (!VALID_VISIBILITIES.includes(v)) {
    throw new Error(`Invalid visibility "${value}". Choose one of: ${VALID_VISIBILITIES.join(', ')}`);
  }
  return v;
}

export function defaultConfigPath(env = process.env) {
  if (env.RENDER_AS_HTML_CONFIG && env.RENDER_AS_HTML_CONFIG.trim()) {
    return path.resolve(env.RENDER_AS_HTML_CONFIG.trim());
  }
  const xdg = env.XDG_CONFIG_HOME && env.XDG_CONFIG_HOME.trim()
    ? env.XDG_CONFIG_HOME.trim()
    : path.join(os.homedir(), '.config');
  return path.join(xdg, 'render-as-html', 'config.json');
}

export function loadConfigFile(filePath) {
  if (!fs.existsSync(filePath)) return {};
  const raw = fs.readFileSync(filePath, 'utf8');
  const parsed = JSON.parse(raw);
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error(`Config file must contain a JSON object: ${filePath}`);
  }
  return parsed;
}

export function saveConfigFile(filePath, data) {
  const dir = path.dirname(filePath);
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  const tmp = `${filePath}.tmp-${process.pid}-${Date.now()}`;
  fs.writeFileSync(tmp, JSON.stringify(data, null, 2) + '\n', { mode: 0o600 });
  fs.renameSync(tmp, filePath);
}

export function resolveConfig({ env = process.env, configPath = null } = {}) {
  const filePath = configPath ? path.resolve(configPath) : defaultConfigPath(env);
  const exists = fs.existsSync(filePath);
  const fileCfg = exists ? loadConfigFile(filePath) : {};

  const sources = {};

  // 1. Publish destination
  let destination = 'local';
  sources.destination = 'default';
  if (fileCfg.destination !== undefined) {
    destination = validateDestination(fileCfg.destination);
    sources.destination = 'config';
  }
  if (env.RENDER_AS_HTML_DESTINATION !== undefined && env.RENDER_AS_HTML_DESTINATION.trim() !== '') {
    destination = validateDestination(env.RENDER_AS_HTML_DESTINATION);
    sources.destination = 'env';
  }

  // 2. Output directory
  const output_dir = typeof fileCfg.output_dir === 'string' && fileCfg.output_dir.trim()
    ? fileCfg.output_dir.trim()
    : '~/Reports';
  sources.output_dir = fileCfg.output_dir ? 'config' : 'default';

  // 3. Theme
  const theme = fileCfg.theme !== undefined ? validateTheme(fileCfg.theme) : 'auto';
  sources.theme = fileCfg.theme !== undefined ? 'config' : 'default';

  // 4. Illo defaults (enabled: true, character: "cadence") + env modifiers
  const fileIllo = (fileCfg.illo && typeof fileCfg.illo === 'object') ? fileCfg.illo : {};
  let illoEnabled = true;
  sources['illo.enabled'] = 'default';
  if (fileIllo.enabled !== undefined) {
    illoEnabled = parseBool(fileIllo.enabled, 'illo.enabled');
    sources['illo.enabled'] = 'config';
  }
  if (env.RENDER_AS_HTML_ILLO !== undefined && env.RENDER_AS_HTML_ILLO.trim() !== '') {
    illoEnabled = parseBool(env.RENDER_AS_HTML_ILLO, 'RENDER_AS_HTML_ILLO');
    sources['illo.enabled'] = 'env';
  }

  let illoCharacter = 'cadence';
  sources['illo.character'] = 'default';
  if (fileIllo.character !== undefined) {
    illoCharacter = validateCharacter(fileIllo.character);
    sources['illo.character'] = 'config';
  }
  if (env.RENDER_AS_HTML_ILLO_CHARACTER !== undefined && env.RENDER_AS_HTML_ILLO_CHARACTER.trim() !== '') {
    illoCharacter = validateCharacter(env.RENDER_AS_HTML_ILLO_CHARACTER);
    sources['illo.character'] = 'env';
  }

  // 5. Per-destination settings (e.g. base_url, serve_dir, project, visibility)
  const destMap = (fileCfg.destinations && typeof fileCfg.destinations === 'object' && !Array.isArray(fileCfg.destinations))
    ? { ...fileCfg.destinations }
    : {};
  const activeDestSettings = (destMap[destination] && typeof destMap[destination] === 'object')
    ? { ...destMap[destination] }
    : {};
  const baseVisibility = DESTINATIONS[destination].visibility;
  const visibility = destination === 'fly-sprite' && activeDestSettings.visibility
    ? validateVisibility(activeDestSettings.visibility)
    : baseVisibility;

  return {
    config_path: filePath,
    config_exists: exists,
    destination,
    destination_meta: { ...DESTINATIONS[destination], visibility },
    destination_settings: activeDestSettings,
    requires_public_scan: visibility === 'public',
    output_dir,
    theme,
    illo: {
      enabled: illoEnabled,
      character: illoCharacter,
    },
    destinations: destMap,
    sources,
  };
}

function setField(cfg, key, rawVal) {
  if (key === 'destination') {
    cfg.destination = validateDestination(rawVal);
    return;
  }
  if (key === 'output_dir') {
    const v = String(rawVal ?? '').trim();
    if (!v) throw new Error('output_dir cannot be empty');
    cfg.output_dir = v;
    return;
  }
  if (key === 'theme') {
    cfg.theme = validateTheme(rawVal);
    return;
  }
  if (key === 'illo.enabled') {
    cfg.illo = { ...(cfg.illo || {}), enabled: parseBool(rawVal, 'illo.enabled') };
    return;
  }
  if (key === 'illo.character') {
    cfg.illo = { ...(cfg.illo || {}), character: validateCharacter(rawVal) };
    return;
  }
  const destMatch = key.match(/^destinations\.([a-z0-9.-]+)\.(base_url|serve_dir|project|visibility)$/);
  if (destMatch) {
    const [, destId, field] = destMatch;
    const validDest = validateDestination(destId);
    let val = String(rawVal ?? '').trim();
    if (field === 'visibility') {
      if (validDest !== 'fly-sprite') {
        throw new Error(`visibility is fixed to "${DESTINATIONS[validDest].visibility}" for ${validDest}`);
      }
      val = validateVisibility(val);
    } else if (!val) {
      throw new Error(`${key} cannot be empty`);
    }
    cfg.destinations = { ...(cfg.destinations || {}) };
    cfg.destinations[validDest] = { ...(cfg.destinations[validDest] || {}), [field]: val };
    return;
  }
  throw new Error(
    `Unknown config key "${key}". Supported keys: destination, output_dir, theme, illo.enabled, illo.character, destinations.<id>.<base_url|serve_dir|project|visibility>`
  );
}

function printHuman(res) {
  console.log(`config:       ${res.config_path} (${res.config_exists ? 'present' : 'not created — using defaults'})`);
  console.log(`destination:  ${res.destination} [${res.destination_meta.visibility}] (${res.sources.destination})`);
  console.log(`public scan:  ${res.requires_public_scan ? 'required (--published + og-card)' : 'optional (private destination)'}`);
  console.log(`output_dir:   ${res.output_dir} (${res.sources.output_dir})`);
  console.log(`theme:        ${res.theme} (${res.sources.theme})`);
  console.log(`illo:         ${res.illo.enabled ? 'enabled' : 'disabled'} (${res.sources['illo.enabled']})`);
  console.log(`character:    ${res.illo.character} (${res.sources['illo.character']})`);
  const settings = res.destination_settings;
  if (Object.keys(settings).length) {
    console.log(`dest config:  ${JSON.stringify(settings)}`);
  }
  console.log(`destinations: ${VALID_DESTINATIONS.join(', ')}`);
}

function usage() {
  console.error(
    'usage:\n' +
    '  config.mjs show [--json]\n' +
    '  config.mjs path\n' +
    '  config.mjs set <key> <value>\n' +
    '  config.mjs init [--destination <id>] [--output-dir <dir>] [--illo <true|false>] [--character <name>] [--theme <auto|light|dark>] [--base-url <url>] [--serve-dir <dir>] [--project <name>] [--visibility <private|public>]'
  );
  process.exit(2);
}

function runCli() {
  const args = process.argv.slice(2);
  const cmd = args.shift() || 'show';

  try {
    if (cmd === 'path') {
      if (args.length) usage();
      console.log(defaultConfigPath());
      return;
    }

    if (cmd === 'show') {
      let json = false;
      while (args.length) {
        const a = args.shift();
        if (a === '--json') json = true;
        else usage();
      }
      const res = resolveConfig();
      if (json) console.log(JSON.stringify(res, null, 2));
      else printHuman(res);
      return;
    }

    if (cmd === 'set') {
      if (args.length !== 2) usage();
      const [key, val] = args;
      const filePath = defaultConfigPath();
      const cfg = fs.existsSync(filePath) ? loadConfigFile(filePath) : {};
      setField(cfg, key, val);
      saveConfigFile(filePath, cfg);
      console.log(`Updated ${key} in ${filePath}`);
      return;
    }

    if (cmd === 'init') {
      const filePath = defaultConfigPath();
      const cfg = fs.existsSync(filePath) ? loadConfigFile(filePath) : {};
      let dest = cfg.destination || 'local';
      const pendingDestOpts = {};
      while (args.length) {
        const a = args.shift();
        const next = () => { if (!args.length) usage(); return args.shift(); };
        if (a === '--destination') { dest = validateDestination(next()); cfg.destination = dest; }
        else if (a === '--output-dir') setField(cfg, 'output_dir', next());
        else if (a === '--theme') setField(cfg, 'theme', next());
        else if (a === '--illo') setField(cfg, 'illo.enabled', next());
        else if (a === '--character') setField(cfg, 'illo.character', next());
        else if (a === '--base-url') pendingDestOpts.base_url = next();
        else if (a === '--serve-dir') pendingDestOpts.serve_dir = next();
        else if (a === '--project') pendingDestOpts.project = next();
        else if (a === '--visibility') pendingDestOpts.visibility = next();
        else usage();
      }
      if (!cfg.destination) cfg.destination = dest;
      if (!cfg.illo) cfg.illo = { enabled: true, character: 'cadence' };
      for (const [k, v] of Object.entries(pendingDestOpts)) {
        setField(cfg, `destinations.${cfg.destination}.${k}`, v);
      }
      saveConfigFile(filePath, cfg);
      const res = resolveConfig({ configPath: filePath });
      printHuman(res);
      return;
    }

    usage();
  } catch (err) {
    console.error('config: ' + err.message);
    process.exit(2);
  }
}

const isMain = (() => {
  if (!process.argv[1]) return false;
  try {
    return fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
})();

if (isMain) runCli();
