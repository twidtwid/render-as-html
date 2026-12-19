"""Regression tests for browser-side theme and interactive artifact state machines (#34, #35, #36)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")


def _run_node(script: str, timeout: int = 45) -> dict:
    proc = subprocess.run(
        [NODE, "--input-type=module", "-e", script],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    assert proc.returncode == 0, f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout)


# ── #34: Unified 3-way theme state machine (Node unit + Chrome file:// proof) ─

def test_theme_head_and_body_agree_on_empty_key_and_legacy_storage():
    """M6-1 & M6-2: head and body both use saved === null, and storage listens for l30-theme."""
    script = """
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync('scripts/shared/theme.js', 'utf8');
const [headJs, bodyJs] = src.split('// theme:toggle\\n');

const store = new Map([['render-as-html.theme', ''], ['l30-theme', 'dark']]);
const attrs = {};
const listeners = { storage: [], themechange: [] };
const btn = { innerHTML: '', attrs: {}, title: '', setAttribute(k, v) { this.attrs[k] = v; }, addEventListener() {} };
const sandbox = {
  localStorage: {
    getItem: k => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: k => store.delete(k),
  },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  document: {
    documentElement: { setAttribute(k, v) { attrs[k] = v; }, getAttribute: k => attrs[k] ?? null },
    getElementById: () => btn,
    dispatchEvent(e) { listeners.themechange.push(e); },
  },
  CustomEvent: class CustomEvent { constructor(t, init) { this.type = t; this.detail = init?.detail; } },
  addEventListener(type, fn) { if (listeners[type]) listeners[type].push(fn); },
};
sandbox.window = sandbox;
vm.runInNewContext(headJs, sandbox);
const afterHead = { ...attrs };
vm.runInNewContext(bodyJs, sandbox);
const afterBody = { ...attrs };

// Now remove primary KEY so legacy l30-theme takes effect via cross-tab storage event.
store.delete('render-as-html.theme');
store.set('l30-theme', 'dark');
for (const fn of listeners.storage) fn({ key: 'l30-theme', newValue: 'dark' });
const afterLegacyStorageEvent = { ...attrs };

console.log(JSON.stringify({ afterHead, afterBody, afterLegacyStorageEvent }));
"""
    res = _run_node(script)
    assert res["afterHead"]["data-theme"] == "light"
    assert res["afterBody"]["data-theme"] == "light"
    assert res["afterBody"]["data-theme-mode"] == "auto"
    assert res["afterLegacyStorageEvent"]["data-theme"] == "dark"
    assert res["afterLegacyStorageEvent"]["data-theme-mode"] == "dark"


def test_primitives_all_ten_have_theme_data_attr_and_postmessage_bridge():
    """M6-4 static contract: every registered primitive supports :root[data-theme] and postMessage."""
    expected = len(json.loads((REPO / "contracts" / "primitives.json").read_text("utf-8"))["primitives"])
    prim_dir = REPO / "examples" / "primitives"
    files = sorted(prim_dir.glob("*.html"))
    assert len(files) == expected >= 15
    for fp in files:
        text = fp.read_text("utf-8")
        assert ':root:not([data-theme="light"])' in text, fp.name
        assert ':root[data-theme="dark"]' in text, fp.name
        assert "render-as-html:theme" in text, fp.name
        assert "e.source !== window.parent" in text, fp.name


def test_editorial_uses_shared_theme_blocks():
    """M6-3 static contract: editorial.html is synced with shared:theme-head and shared:theme."""
    text = (REPO / "examples" / "editorial.html").read_text("utf-8")
    assert "/* shared:theme-head:begin */" in text
    assert "/* shared:theme:begin */" in text
    assert "buildSearchTargets" not in text
    assert "searchTargets" not in text


# ── #35: deck-review.html WebCrypto + storage hardening (Node WebCrypto VM) ──

def test_deck_review_atomic_validation_cross_tab_merge_and_corrupt_recovery():
    """M7-1a/b/c/d: duplicate ID validation, cross-tab merge, corrupt recovery, unlock lock."""
    script = """
import fs from 'node:fs';
import vm from 'node:vm';
import { webcrypto } from 'node:crypto';

const html = fs.readFileSync('examples/deck-review.html', 'utf8');
const scripts = [...html.matchAll(/<script(?:[^>]*)>([\\s\\S]*?)<\\/script>/g)].map(m => m[1]);
const mainScript = scripts.find(s => s.includes('async function unlock('));
if (!mainScript) throw new Error('main script not found');

async function encryptPayload(payload, pass) {
  const enc = new TextEncoder();
  const salt = new Uint8Array(16).fill(7);
  const iv = new Uint8Array(12).fill(3);
  const base = await webcrypto.subtle.importKey('raw', enc.encode(pass), 'PBKDF2', false, ['deriveKey']);
  const key = await webcrypto.subtle.deriveKey(
    { name: 'PBKDF2', salt, iterations: 1000, hash: 'SHA-256' },
    base, { name: 'AES-GCM', length: 256 }, false, ['encrypt']
  );
  const ct = new Uint8Array(await webcrypto.subtle.encrypt(
    { name: 'AES-GCM', iv }, key, enc.encode(JSON.stringify(payload))
  ));
  const b64 = u8 => Buffer.from(u8).toString('base64');
  return { salt: b64(salt), iv: b64(iv), iters: 1000, ct: b64(ct) };
}

function makeEnv(sharedStore, encObj) {
  const els = new Map();
  const getEl = id => {
    if (!els.has(id)) {
      els.set(id, {
        id, value: '', textContent: '', innerHTML: '', disabled: false, hidden: true,
        href: '', dataset: {}, classList: {
          set: new Set(),
          add(c) { this.set.add(c); },
          remove(c) { this.set.delete(c); },
          toggle(c, f) { if (f === undefined) this.set.has(c) ? this.set.delete(c) : this.set.add(c); else f ? this.set.add(c) : this.set.delete(c); },
        },
        listeners: {},
        addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); },
        setAttribute() {},
        focus() {}, select() {}, replaceChildren() {},
      });
    }
    return els.get(id);
  };
  const winListeners = {};
  const patched = mainScript.replace(
    /const ENC = \\{[\\s\\S]*?\\};/,
    'const ENC = ' + JSON.stringify(encObj) + ';'
  );
  const sandbox = {
    crypto: webcrypto,
    TextEncoder, TextDecoder, atob: s => Buffer.from(s, 'base64').toString('binary'),
    confirm: () => true,
    navigator: { clipboard: { writeText: async () => {} } },
    localStorage: {
      getItem: k => (sharedStore.has(k) ? sharedStore.get(k) : null),
      setItem: (k, v) => sharedStore.set(k, String(v)),
      removeItem: k => sharedStore.delete(k),
    },
    sessionStorage: { getItem: () => null, setItem() {} },
    Node: { TEXT_NODE: 3 },
    document: {
      activeElement: null,
      body: { classList: { remove() {} } },
      getElementById: getEl,
      querySelectorAll: () => [],
      createElement: () => ({ innerHTML: '', content: { childNodes: [] }, append() {}, setAttribute() {} }),
      createDocumentFragment: () => ({ append() {} }),
      createTextNode: s => s,
      addEventListener() {},
    },
    scrollTo() {},
    addEventListener(t, fn) { (winListeners[t] ||= []).push(fn); },
    console,
  };
  sandbox.window = sandbox;
  vm.runInNewContext(patched + '; globalThis.__api = { unlock, go, getState: () => ({ booted, DATA, slides, writable, notes }) };', sandbox);
  return { api: sandbox.__api, getEl, winListeners };
}

// 1. Duplicate slide IDs must NOT leave DATA or slides mutated.
const dupEnc = await encryptPayload({
  deck: { id: 'dup-deck', title: 'Dup', subtitle: '', version: 'v1', recipient: 'r', ownerEmail: 'a@b.c' },
  statusHtml: '<p>ok</p>',
  slides: [{ id: 's1', title: 'A', kicker: '', headline: '', body: '', lines: [] }, { id: 's1', title: 'B', kicker: '', headline: '', body: '', lines: [] }],
}, 'pw');
const envDup = makeEnv(new Map(), dupEnc);
await envDup.api.unlock('pw');
const dupState = envDup.api.getState();

// 2. Cross-tab lost update prevented via per-slide merge + storage listener.
const okEnc = await encryptPayload({
  deck: { id: 'ok-deck', title: 'OK', subtitle: '', version: 'v1', recipient: 'r', ownerEmail: 'a@b.c' },
  statusHtml: '<p>ok</p>',
  slides: [
    { id: 's1', title: 'One', kicker: '', headline: '', body: '', lines: [] },
    { id: 's2', title: 'Two', kicker: '', headline: '', body: '', lines: [] },
  ],
}, 'pw');
const sharedStore = new Map();
const tabA = makeEnv(sharedStore, okEnc);
const tabB = makeEnv(sharedStore, okEnc);
await tabA.api.unlock('pw');
await tabB.api.unlock('pw');
tabA.api.go(1);
tabA.getEl('note').value = 'Note from Tab A';
tabA.getEl('note').listeners.input[0]({ target: tabA.getEl('note') });
tabB.api.go(2);
tabB.getEl('note').value = 'Note from Tab B';
tabB.getEl('note').listeners.input[0]({ target: tabB.getEl('note') });
const mergedStored = JSON.parse(sharedStore.get('render-as-html.deck-review.notes.v2.ok-deck'));

// Also verify storage event syncs Tab A.
for (const fn of tabA.winListeners.storage || []) {
  fn({ key: 'render-as-html.deck-review.notes.v2.ok-deck', newValue: JSON.stringify(mergedStored) });
}
const tabANotesAfterStorage = { ...tabA.api.getState().notes };

// 3. Corrupt storage: no leading newline in #previous, and #clearall recovers writable=true.
const corruptStore = new Map([['render-as-html.deck-review.notes.v2.ok-deck', '{corrupt']]);
const envCorrupt = makeEnv(corruptStore, okEnc);
await envCorrupt.api.unlock('pw');
const prevBeforeClear = envCorrupt.getEl('previous').value;
const writableBeforeClear = envCorrupt.api.getState().writable;
envCorrupt.getEl('clearall').listeners.click[0]();
const writableAfterClear = envCorrupt.api.getState().writable;
const storedAfterClear = corruptStore.get('render-as-html.deck-review.notes.v2.ok-deck') ?? null;

console.log(JSON.stringify({
  dupDataNull: dupState.DATA === null,
  dupSlidesLen: dupState.slides.length,
  dupBooted: dupState.booted,
  mergedStored,
  tabANotesAfterStorage,
  prevBeforeClear,
  writableBeforeClear,
  writableAfterClear,
  storedAfterClear,
}));
"""
    res = _run_node(script)
    assert res["dupDataNull"] is True
    assert res["dupSlidesLen"] == 0
    assert res["dupBooted"] is False
    assert res["mergedStored"] == {"s1": "Note from Tab A", "s2": "Note from Tab B"}
    assert res["tabANotesAfterStorage"] == {"s1": "Note from Tab A", "s2": "Note from Tab B"}
    assert res["prevBeforeClear"] == "{corrupt"
    assert res["writableBeforeClear"] is False
    assert res["writableAfterClear"] is True
    assert res["storedAfterClear"] is None


# ── Headless Chrome live proofs (#34 file:// primitives + #36 all M7 fixes) ──

@pytest.fixture(scope="module")
def chrome_suite() -> dict:
    script = """
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { setTimeout as delay } from 'node:timers/promises';
import { findChrome } from './scripts/phone-check.mjs';

const REPO = process.cwd();
const chrome = findChrome();

async function runHttpSuite() {
  let resolveDone;
  const done = new Promise(r => (resolveDone = r));
  const runnerHtml = `<!doctype html><html><body>
<iframe id="f" width="1280" height="900"></iframe>
<script>
const frame = document.getElementById('f');
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function openPage(p) {
  await new Promise((res, rej) => { frame.onload = res; frame.onerror = rej; frame.src = '/' + p; });
  await sleep(120);
  return frame.contentWindow;
}
(async () => {
  const results = {};
  const run = async (k, fn) => { try { results[k] = await fn(); } catch (e) { results[k] = { error: String(e?.stack || e) }; } };

  await run('triageBoard', async () => {
    const win = await openPage('examples/triage-board.html');
    const doc = win.document;
    Object.defineProperty(win.navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.reject(new Error('blocked')) } });
    const sel = doc.querySelector('.card-move-select');
    sel.value = 'next';
    sel.dispatchEvent(new win.Event('change', { bubbles: true }));
    await sleep(30);
    const copyBtn = doc.querySelector('button[onclick*="copyPrompt"]');
    const resetBtn = doc.querySelector('button[onclick*="resetBoard"]');
    copyBtn.click();
    await sleep(60);
    const visibleBeforeReset = doc.getElementById('prompt-out').classList.contains('visible');
    resetBtn.click();
    await sleep(30);
    const visibleAfterReset = doc.getElementById('prompt-out').classList.contains('visible');

    Object.defineProperty(win.navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.resolve() } });
    copyBtn.click();
    await sleep(80);
    copyBtn.click();
    await sleep(1700);
    return {
      visibleBeforeReset,
      visibleAfterReset,
      labelAfterDoubleClick: copyBtn.textContent.trim(),
    };
  });

  await run('runbook', async () => {
    const win = await openPage('examples/runbook.html');
    const doc = win.document;
    const cbs = doc.querySelectorAll('input[type="checkbox"]');
    cbs[0].click();
    await sleep(30);
    doc.getElementById('stuck-btn').click();
    await sleep(40);
    const taBefore = doc.getElementById('stuck-textarea').value;
    cbs[1].click();
    await sleep(40);
    const taAfter = doc.getElementById('stuck-textarea').value;
    const marker = doc.getElementById('branch-to-8');
    const count0 = doc.getElementById('step-counter').textContent;
    marker.click();
    await sleep(30);
    const count1 = doc.getElementById('step-counter').textContent;
    marker.click();
    await sleep(30);
    const count2 = doc.getElementById('step-counter').textContent;
    return {
      taRefreshedWhileOpen: taBefore !== taAfter && taAfter.includes('Step 2'),
      count0, count1, count2,
    };
  });

  await run('podcastTranscript', async () => {
    const win = await openPage('examples/podcast-transcript.html');
    const doc = win.document;
    const searchInput = doc.getElementById('t-search');
    searchInput.value = 'the';
    searchInput.dispatchEvent(new win.Event('input', { bubbles: true }));
    await sleep(40);
    const nonAll = [...doc.querySelectorAll('[data-speaker]')].find(b => b.dataset.speaker && b.dataset.speaker !== 'all');
    nonAll.click();
    await sleep(40);
    const afterFilter = doc.getElementById('t-count').textContent;
    doc.getElementById('t-prev').click();
    await sleep(40);
    const afterPrev = doc.getElementById('t-count').textContent;
    return { afterFilter, afterPrev };
  });

  await run('checklist', async () => {
    const win = await openPage('examples/checklist.html');
    const doc = win.document;
    Object.defineProperty(win.navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.reject(new Error('blocked')) } });
    const stars = doc.querySelectorAll('.star-btn');
    stars[0].click();
    await sleep(20);
    doc.getElementById('copy-btn').click();
    await sleep(60);
    const fbBefore = doc.getElementById('prompt-fallback').classList.contains('visible');
    stars[1].click();
    await sleep(20);
    const fbAfterStar = doc.getElementById('prompt-fallback').classList.contains('visible');
    // Remove 1 item to verify dynamic TOTAL
    doc.querySelectorAll('.checklist-item')[0].remove();
    win.updateCounts();
    const totalLabel = doc.getElementById('bar-total').textContent.trim();
    return { fbBefore, fbAfterStar, totalLabel };
  });

  await run('editorial', async () => {
    localStorage.setItem('render-as-html.theme', 'dark');
    const win = await openPage('examples/editorial.html');
    const doc = win.document;
    const themeFromStorage = doc.documentElement.getAttribute('data-theme');
    const themeMode = doc.documentElement.getAttribute('data-theme-mode');
    const radio = doc.querySelector('input[type="radio"]');
    radio.click();
    await sleep(20);
    const clearBtn = radio.closest('.poke-options').querySelector('.poke-clear');
    const clearVisibleAfterVote = !clearBtn.hidden;
    clearBtn.click();
    await sleep(20);
    const radioAfterClear = radio.checked;
    const clearHiddenAfterClear = clearBtn.hidden;
    return { themeFromStorage, themeMode, clearVisibleAfterVote, radioAfterClear, clearHiddenAfterClear };
  });

  await run('executionLog', async () => {
    const win = await openPage('examples/execution-log.html');
    const doc = win.document;
    Object.defineProperty(win.navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.resolve() } });
    doc.querySelector('tbody button.detail-btn').click();
    await sleep(30);
    const searchInput = doc.getElementById('search');
    searchInput.value = 'Fetched';
    searchInput.dispatchEvent(new win.Event('input', { bubbles: true }));
    await sleep(30);
    const expandedDuringSearch = doc.querySelectorAll('tbody tr.detail-row:not([hidden])').length;
    const clearVisible = !doc.getElementById('clear-filters').hidden;
    doc.getElementById('clear-filters').click();
    await sleep(30);
    const expandedAfterClear = doc.querySelectorAll('tbody tr.detail-row:not([hidden])').length;
    const statusBefore = doc.getElementById('statusline').textContent;
    doc.getElementById('copy').click();
    await sleep(40);
    const statusAfter = doc.getElementById('statusline').textContent;
    const copyStatus = doc.getElementById('copy-status').textContent;
    return { expandedDuringSearch, clearVisible, expandedAfterClear, statusPreserved: statusBefore === statusAfter, copyStatus };
  });

  await run('last30days', async () => {
    const win = await openPage('examples/last30days.html');
    const doc = win.document;
    Object.defineProperty(win.navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.reject(new Error('blocked')) } });
    doc.execCommand = () => false;
    const storyBtn = doc.querySelector('.story .copy-btn');
    storyBtn.click();
    await sleep(2700);
    const storyLabelAfterTimeout = storyBtn.textContent.trim();

    const watchCb = doc.querySelector('#watch-list input[type="checkbox"]');
    watchCb.click();
    await sleep(20);
    doc.getElementById('watch-copy').click();
    await sleep(50);
    const watchOutBeforeEdit = doc.getElementById('watch-out').classList.contains('visible');
    watchCb.click();
    await sleep(20);
    const watchOutAfterEdit = doc.getElementById('watch-out').classList.contains('visible');
    doc.getElementById('watch-copy').click();
    await sleep(50);
    Object.defineProperty(win.navigator, 'clipboard', { configurable: true, value: { writeText: () => Promise.resolve() } });
    doc.getElementById('watch-copy').click();
    await sleep(50);
    const watchOutAfterSuccess = doc.getElementById('watch-out').classList.contains('visible');

    const tFilter = doc.getElementById('t-filter');
    tFilter.value = 'zzzzzz_no_match';
    tFilter.dispatchEvent(new win.Event('input', { bubbles: true }));
    await sleep(20);
    const inlineHidden = [...doc.querySelectorAll('table tbody tr')].filter(r => r.style.display === 'none').length;
    const classHidden = [...doc.querySelectorAll('table tbody tr.q-out')].length;
    return { storyLabelAfterTimeout, watchOutBeforeEdit, watchOutAfterEdit, watchOutAfterSuccess, inlineHidden, classHidden };
  });

  await run('configHtml', async () => {
    const win = await openPage('references/config.html');
    const doc = win.document;
    let resolveClip;
    Object.defineProperty(win.navigator, 'clipboard', { configurable: true, value: { writeText: () => new Promise(r => (resolveClip = r)) } });
    const email = doc.querySelector('input[name="email"]');
    const digest = doc.querySelector('input[name="digest"]');
    const out = doc.querySelector('output');
    email.checked = true;
    digest.checked = true;
    email.dispatchEvent(new win.Event('input', { bubbles: true }));
    doc.querySelector('form').dispatchEvent(new win.Event('submit', { bubbles: true, cancelable: true }));
    await sleep(30);
    email.checked = false;
    email.dispatchEvent(new win.Event('input', { bubbles: true }));
    await sleep(30);
    resolveClip();
    await sleep(50);
    return { outputAfterLateResolve: out.textContent };
  });

  await fetch('/result', { method: 'POST', body: JSON.stringify(results) });
})();
</script></body></html>`;

  const server = http.createServer((req, res) => {
    if (req.url === '/__runner') {
      res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
      res.end(runnerHtml);
      return;
    }
    if (req.url === '/result' && req.method === 'POST') {
      let body = '';
      req.on('data', c => (body += c));
      req.on('end', () => { res.writeHead(200); res.end('ok'); resolveDone(JSON.parse(body)); });
      return;
    }
    const clean = decodeURIComponent(req.url.split('?')[0]).replace(/^\\/+/, '');
    const fp = path.join(REPO, clean);
    if (!fs.existsSync(fp) || fs.statSync(fp).isDirectory()) { res.writeHead(404); res.end('not found'); return; }
    const ct = fp.endsWith('.html') ? 'text/html; charset=utf-8' : fp.endsWith('.js') ? 'text/javascript' : 'text/plain';
    res.writeHead(200, { 'content-type': ct });
    fs.createReadStream(fp).pipe(res);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'rah-sma-http-'));
  const child = spawn(chrome, [
    '--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-gpu',
    `--user-data-dir=${profile}`, `http://127.0.0.1:${port}/__runner`
  ], { stdio: 'ignore' });
  const out = await Promise.race([done, delay(25000).then(() => ({ timeout: true }))]);
  child.kill('SIGTERM');
  await Promise.race([once(child, 'close'), delay(3000)]);
  server.close();
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
  return out;
}

async function runPrimitivesFileOrigin() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'rah-sma-file-'));
  const child = spawn(chrome, [
    '--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-gpu',
    '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    `file://${REPO}/examples/primitives.html`
  ], { stdio: ['ignore', 'pipe', 'pipe'] });
  let wsUrl = null;
  await new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error('CDP timeout')), 10000);
    let buf = '';
    child.stderr.on('data', d => {
      buf += d.toString();
      const m = buf.match(/DevTools listening on (ws:\\/\\/[^\\s]+)/);
      if (m) { wsUrl = m[1]; clearTimeout(t); resolve(); }
    });
  });
  const port = new URL(wsUrl).port;
  const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  const pageTarget = targets.find(t => t.type === 'page' && t.url.includes('primitives.html'));
  const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
  await once(ws, 'open');
  let id = 1;
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const myId = id++;
    const handler = ev => {
      const msg = JSON.parse(ev.data);
      if (msg.id === myId) {
        ws.removeEventListener('message', handler);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    };
    ws.addEventListener('message', handler);
    ws.send(JSON.stringify({ id: myId, method, params }));
  });
  await delay(600);
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] });
  await delay(150);
  await send('Runtime.evaluate', {
    returnByValue: true,
    expression: `(() => {
      document.getElementById('theme-toggle').click();
      if (document.documentElement.getAttribute('data-theme') !== 'dark') {
        document.getElementById('theme-toggle').click();
      }
      return document.documentElement.getAttribute('data-theme');
    })()`
  });
  await delay(300);
  const tree = await send('Page.getFrameTree');
  const childFrame = tree.frameTree.childFrames[0];
  const world = await send('Page.createIsolatedWorld', { frameId: childFrame.frame.id, worldName: 'sma-check' });
  const childEval = await send('Runtime.evaluate', {
    contextId: world.executionContextId,
    returnByValue: true,
    expression: `({
      dataTheme: document.documentElement.getAttribute('data-theme'),
      bodyBg: getComputedStyle(document.body).backgroundColor,
    })`
  });
  ws.close();
  child.kill('SIGTERM');
  await Promise.race([once(child, 'close'), delay(3000)]);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
  return childEval.result.value;
}

const httpResults = await runHttpSuite();
const filePrimitives = await runPrimitivesFileOrigin();
console.log(JSON.stringify({ httpResults, filePrimitives }));
"""
    return _run_node(script, timeout=60)


def test_primitives_file_origin_dark_mode_syncs_via_postmessage(chrome_suite: dict):
    """M6-4: Under file://, toggling primitives.html dark updates child iframe via postMessage."""
    fp = chrome_suite["filePrimitives"]
    assert fp["dataTheme"] == "dark"
    assert fp["bodyBg"] == "rgb(26, 24, 21)"


def test_triage_board_double_click_and_reset_fallback(chrome_suite: dict):
    """M7-2a & M7-2b: double-click restores original label; reset hides stale fallback."""
    r = chrome_suite["httpResults"]["triageBoard"]
    assert r["visibleBeforeReset"] is True
    assert r["visibleAfterReset"] is False
    assert r["labelAfterDoubleClick"] == "copy as prompt"


def test_runbook_live_stuck_refresh_and_reversible_redesign(chrome_suite: dict):
    """M7-3a & M7-3b: stuck textarea refreshes while open; redesign branch toggles 10 <-> 11."""
    r = chrome_suite["httpResults"]["runbook"]
    assert r["taRefreshedWhileOpen"] is True
    assert "/ 10" in r["count0"]
    assert "/ 11" in r["count1"]
    assert "/ 10" in r["count2"]


def test_podcast_transcript_prev_wrap_after_speaker_filter(chrome_suite: dict):
    """M7-4a: clicking prev when at === -1 jumps to N of N (not N-1 of N)."""
    r = chrome_suite["httpResults"]["podcastTranscript"]
    assert r["afterFilter"] == "5 matches"
    assert r["afterPrev"] == "5 of 5"


def test_checklist_invalidation_and_dynamic_total(chrome_suite: dict):
    """M7-5a & M7-5b: toggling star hides stale fallback; TOTAL tracks DOM item count."""
    r = chrome_suite["httpResults"]["checklist"]
    assert r["fbBefore"] is True
    assert r["fbAfterStar"] is False
    assert r["totalLabel"] == "of 11 marked"


def test_editorial_shared_theme_and_claim_unvote(chrome_suite: dict):
    """M6-3 & M7-6b: editorial honors render-as-html.theme and allows clearing claim stance."""
    r = chrome_suite["httpResults"]["editorial"]
    assert r["themeFromStorage"] == "dark"
    assert r["themeMode"] == "dark"
    assert r["clearVisibleAfterVote"] is True
    assert r["radioAfterClear"] is False
    assert r["clearHiddenAfterClear"] is True


def test_execution_log_stable_expansion_and_separate_copy_status(chrome_suite: dict):
    """M7-7a & M7-7b: expanded row survives search/clear; copy status does not overwrite event count."""
    r = chrome_suite["httpResults"]["executionLog"]
    assert r["expandedDuringSearch"] == 1
    assert r["clearVisible"] is True
    assert r["expandedAfterClear"] == 1
    assert r["statusPreserved"] is True
    assert "Snapshot copied" in r["copyStatus"]


def test_last30days_story_reset_watch_invalidation_and_print_class(chrome_suite: dict):
    """M7-8a/b/c: story button resets from 'see below', watch fallback invalidates, no inline display:none."""
    r = chrome_suite["httpResults"]["last30days"]
    assert r["storyLabelAfterTimeout"] == "copy as prompt"
    assert r["watchOutBeforeEdit"] is True
    assert r["watchOutAfterEdit"] is False
    assert r["watchOutAfterSuccess"] is False
    assert r["inlineHidden"] == 0
    assert r["classHidden"] > 0


def test_config_html_late_clipboard_does_not_overwrite_error(chrome_suite: dict):
    """M7-9a: late clipboard resolution after invalidation never overwrites dependency error."""
    r = chrome_suite["httpResults"]["configHtml"]
    assert r["outputAfterLateResolve"] == "Friday digest requires email."
