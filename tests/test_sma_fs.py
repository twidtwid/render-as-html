"""Production CLI regressions for interrupted builds and generated document events."""
import resource
import signal
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = ["node", "scripts/build-document.mjs", "tests/fixtures/document.json"]
BRIEF = [sys.executable, "scripts/build-last30days.py", "examples/last30days.spec.json"]


@pytest.mark.parametrize("cmd", [DOCUMENT, BRIEF])
def test_short_write_never_claims_final_name(tmp_path, cmd):
    def cap():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (128, 128))

    page = tmp_path / "test.html"
    failed = subprocess.run([*cmd, page], cwd=ROOT, preexec_fn=cap, capture_output=True)
    assert failed.returncode != 0
    assert not list(tmp_path.iterdir())
    subprocess.run([*cmd, page], cwd=ROOT, check=True)
    assert page.read_text().rstrip().endswith("</html>")
    page.write_text("hand edit")
    assert subprocess.run([*cmd, page], cwd=ROOT).returncode != 0
    assert page.read_text() == "hand edit"


@pytest.fixture
def generated(tmp_path):
    page = tmp_path / "test.html"
    subprocess.run([*DOCUMENT, page], cwd=ROOT, check=True)
    return page


def test_filter_preserves_user_open_details_and_handles_missing_target(generated):
    script = """
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync(process.argv[1], 'utf8');
const handlers = {};
const query = { value: '', addEventListener(k, f) { handlers[k] = f; } };
const details = { open: true, dataset: {}, querySelector: () => null };
const section = { querySelectorAll: () => [], querySelector: () => details };
const nav = [{ hash: '#missing', closest: () => null }];
global.document = {
  getElementById: id => ({ query, clear: { addEventListener() {} }, matches: {} })[id] || null,
  addEventListener() {},
  querySelectorAll: s => s === '.section' ? [section] : nav,
};
eval(html.slice(html.indexOf('(function filterSections'), html.indexOf('})();', html.indexOf('(function filterSections')) + 5));
handlers.input();
assert.equal(details.open, true);
details.open = false;
details.querySelector = () => ({});
query.value = 'hit';
handlers.input();
assert.equal(details.open, true);
assert.ok('searchOpened' in details.dataset);
details.querySelector = () => null;
query.value = '';
handlers.input();
assert.equal(details.open, false);
assert.ok(!('searchOpened' in details.dataset));
"""
    subprocess.run(["node", "-e", script, generated], cwd=ROOT, check=True)


def test_copy_prompt_ignores_late_rejection(generated):
    script = """
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync(process.argv[1], 'utf8');
const start = html.lastIndexOf('(function () {', html.indexOf("const btn = document.getElementById('copy-doc-prompt')"));
const status = {}, fb = { focus(){}, select(){} };
const note = {value: 'old', addEventListener(){}};
let click, rejectOld;
const nodes = {'doc-copy-status': status, 'doc-prompt-fallback': fb, 'doc-feedback-note': note,
  'copy-doc-prompt': {addEventListener(k,f){click = f;}}};
const document = {getElementById: id => nodes[id], querySelectorAll: () => []};
const ARTIFACT_PATH = 'x', stateJSON = JSON.stringify;
const writeClipboard = () => rejectOld ? Promise.resolve() : new Promise((_, reject) => {rejectOld = reject;});
eval(html.slice(start,html.indexOf('})();',start)+5));
(async () => {
  const first = click();
  note.value = 'new';
  await click();
  rejectOld(Error());
  await first;
  assert.equal(fb.hidden, true);
  assert.match(status.textContent, /Copied/);
  assert.match(fb.value, /new/);
})();
"""
    subprocess.run(["node", "-e", script, generated], cwd=ROOT, check=True)


def test_copy_prompt_note_edit_invalidates_pending_copy(generated):
    script = """
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync(process.argv[1], 'utf8');
const start = html.lastIndexOf('(function () {', html.indexOf("const btn = document.getElementById('copy-doc-prompt')"));
const status = {textContent: ''}, fb = {hidden: false, focus(){}, select(){}};
let click, onInput, resolveCopy;
const note = {value: 'old', addEventListener(k, f){ if (k === 'input') onInput = f; }};
const nodes = {'doc-copy-status': status, 'doc-prompt-fallback': fb, 'doc-feedback-note': note,
  'copy-doc-prompt': {addEventListener(k,f){click = f;}}};
const document = {getElementById: id => nodes[id], querySelectorAll: () => []};
const ARTIFACT_PATH = 'x', stateJSON = JSON.stringify;
const writeClipboard = () => new Promise(resolve => { resolveCopy = resolve; });
eval(html.slice(start,html.indexOf('})();',start)+5));
(async () => {
  const pending = click();
  note.value = 'edited';
  onInput();
  resolveCopy();
  await pending;
  assert.equal(fb.hidden, true);
  assert.equal(status.textContent, '');
})();
"""
    subprocess.run(["node", "-e", script, generated], cwd=ROOT, check=True)
