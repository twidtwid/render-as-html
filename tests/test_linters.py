"""Tests for the two Node companion linters that cover surfaces the Python
perf harness can't:

  - scripts/check-tokens.mjs  — palette drift between DESIGN.md / SKILL.md / index.html
  - scripts/lint-artifact.mjs — mechanical pre-save checklist against a generated artifact

Run from the repo root:
    uv run --with pytest pytest tests/test_linters.py -v

Node is required (the repo already ships scripts/review-contracts.mjs); the tests
skip cleanly if node is unavailable.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [NODE, *args],
        cwd=REPO,
        capture_output=True,
        text=True,
    )


def test_deck_payload_and_storage_recovery():
    """Exercise the shipped encrypted fixture and storage code without a browser."""
    r = _run("-e", r"""
const assert = require('node:assert/strict');
const crypto = require('node:crypto').webcrypto;
const source = require('node:fs').readFileSync('examples/deck-review.html', 'utf8')
  .split('<script>')[1].split('</script>')[0];
const records = new Map();
let blocked = true;
const storage = {
  getItem: key => records.get(key) ?? null,
  setItem(key, text) {
    if (blocked) throw Error('denied');
    records.set(key, text);
  }
};
const run = new Function('crypto', 'localStorage', 'document', source + `
  return async (payload, edit) => {
    DATA = payload || await decrypt('demo');
    slides = DATA.slides;
    loadNotes();
    if (edit) {
      Object.assign(notes, edit);
      saveNotes();
    }
    buildExport();
    return { DATA, notes, saveStatus, key: storeKey(), count: noteCount(),
             text: $('exportbox').value, raw: $('previous').value };
  };`);
function open(payload, edit) {
  const elements = new Map();
  return run(crypto, storage, {
    addEventListener() {},
    getElementById(id) {
      if (!elements.has(id)) elements.set(id, {value:'', classList:{toggle() {}}});
      return elements.get(id);
    }
  })(payload, edit);
}
(async () => {
  const {DATA, key} = await open();
  assert.ok(DATA.deck.id);
  const ids = DATA.slides.map(s => s.id);
  assert.ok(ids.every(Boolean));
  assert.equal(new Set(ids).size, ids.length);
  const [a,b] = ids;
  const edit = {[a]:'first note', [b]:'second note'};
  const failed = await open(DATA, edit);
  assert.match(failed.saveStatus, /Session only/);
  assert.equal(failed.count, 2);
  for (const note of Object.values(edit)) assert.equal(failed.text.split(note).length, 2);
  assert.equal(records.size, 0);
  blocked = false;
  const legacy = 'render-as-html.deck-review.notes.' + DATA.deck.title.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  records.set(legacy, '{"n1":"unknown"}');
  const saved = await open(DATA, edit);
  assert.equal(saved.raw, records.get(legacy));
  assert.doesNotMatch(saved.text, /unknown/);
  assert.match(saved.saveStatus, /Saved/);
  DATA.slides.reverse();
  assert.equal((await open(DATA)).notes[a], edit[a]);
  assert.equal((await open({...DATA, deck:{...DATA.deck, id:'other'}})).count, 0);
  for (const bad of ['{', 'null', '[]', '{"id":3}']) {
    records.set(key, bad);
    const session = await open(DATA, edit);
    assert.equal(records.get(key), bad);
    assert.equal(session.count, 2);
    assert.match(session.saveStatus, /Session only/);
  }
  assert.equal(records.get(legacy), '{"n1":"unknown"}');
})().catch(err => { console.error(err); process.exitCode = 1; });
""")
    assert r.returncode == 0, r.stdout + r.stderr


# --- check-tokens.mjs ---------------------------------------------------------

def test_check_tokens_clean():
    """DESIGN.md is the canonical source; SKILL.md §Color must match it exactly.
    A clean tree exits 0."""
    r = _run("scripts/check-tokens.mjs")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SKILL.md §Color matches DESIGN.md exactly" in r.stdout


def test_design_and_skill_share_canonical_palette():
    """The property check-tokens.mjs enforces: every canonical hex in DESIGN.md's
    frontmatter also lives in SKILL.md's §Color block."""
    import re

    design = (REPO / "DESIGN.md").read_text()
    fm = design.split("---", 2)[1]
    canonical = set(re.findall(r"#[0-9a-fA-F]{6}", fm))
    skill = (REPO / "SKILL.md").read_text()
    color_block = skill.split("\n### Color", 1)[1].split("\n### ", 1)[0]
    skill_hexes = set(re.findall(r"#[0-9a-fA-F]{6}", color_block))
    assert canonical and canonical == skill_hexes


# --- lint-artifact.mjs --------------------------------------------------------

def test_lint_artifact_passes_on_example():
    r = _run("scripts/lint-artifact.mjs", "examples/dashboard.html")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASS" in r.stdout


def test_lint_artifact_passes_on_scatter_primitive():
    r = _run("scripts/lint-artifact.mjs", "--reference", "examples/primitives/10-scatter.html")
    assert r.returncode == 0, r.stdout + r.stderr


def test_lint_artifact_fails_on_external_resource(tmp_path):
    bad = tmp_path / "bad.html"
    bad.write_text(
        '<!doctype html><html lang="en"><head>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="data:,">'
        '<meta name="description" content="x">'
        '<meta property="og:title" content="x">'
        '<meta property="og:description" content="x">'
        '<meta property="og:type" content="article">'
        '<meta property="og:site_name" content="x">'
        '<meta name="twitter:card" content="summary">'
        '<script src="https://cdn.example.com/x.js"></script>'
        '</head><body><svg></svg><input type="search"><table></table></body></html>'
    )
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    assert "external resource" in r.stdout


def test_lint_artifact_fails_on_missing_meta_and_features(tmp_path):
    bad = tmp_path / "thin.html"
    bad.write_text('<!doctype html><html lang="en"><head><title>t</title></head><body><p>hi</p></body></html>')
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    out = r.stdout
    assert "social-card meta" in out
    assert "HTML-native feature" in out
    assert "favicon" in out


def test_lint_artifact_flags_placeholder_path(tmp_path):
    bad = tmp_path / "ph.html"
    bad.write_text(
        '<!doctype html><html lang="en"><head>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="data:,">'
        '<meta name="description" content="x">'
        '<meta property="og:title" content="x">'
        '<meta property="og:description" content="x">'
        '<meta property="og:type" content="article">'
        '<meta property="og:site_name" content="x">'
        '<meta name="twitter:card" content="summary">'
        '</head><body><svg></svg><input type="search"><table></table>'
        '<textarea id="prompt-output"></textarea>'
        '<script>const p="In <artifact.html>, do x"; BEGIN ARTIFACT STATE DATA</script>'
        '</body></html>'
    )
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    assert "<artifact.html>" in r.stdout


def test_lint_artifact_longform_floor(tmp_path):
    small = tmp_path / "small.html"
    small.write_text(
        '<!doctype html><html lang="en" data-shape="document"><head>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="data:,">'
        '<meta name="description" content="x">'
        '<meta property="og:title" content="x">'
        '<meta property="og:description" content="x">'
        '<meta property="og:type" content="article">'
        '<meta property="og:site_name" content="x">'
        '<meta name="twitter:card" content="summary">'
        '</head><body><button id="theme-toggle">Theme</button><svg></svg><input type="search"><table></table></body></html>'
    )
    ok = _run("scripts/lint-artifact.mjs", str(small))
    assert ok.returncode == 0  # passes without --longform
    flagged = _run("scripts/lint-artifact.mjs", "--longform", str(small))
    assert flagged.returncode == 1
    assert "long-form floor" in flagged.stdout


# --- check-versions.mjs -------------------------------------------------------

def test_check_versions_clean():
    """SKILL.md frontmatter is the canonical version; every release surface
    (README, index.html, gallery + podcast example footers, bin/render-podcast)
    must carry the same string."""
    r = _run("scripts/check-versions.mjs")
    assert r.returncode == 0, r.stdout + r.stderr


def test_check_versions_covers_newest_examples():
    r = _run("scripts/check-versions.mjs")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK    examples/execution-log.html" in r.stdout
    assert "OK    examples/deck-review.html" in r.stdout


def test_reader_routes():
    import json
    shapes = json.loads((REPO / "contracts/shapes.json").read_text())["shapes"]
    cases = [({"task": row["task"]}, row["id"]) for row in shapes] + [
        ({"override": "timeline", "schema": "podcast-transformer/package-v1"}, "timeline"),
        ({"schema_version": "podcast-transformer/package-v1", "task": "filter records"}, "podcast"),
        ({"researchComplete": True, "task": "consult prose"}, "last30days"),
        ({"task": "filter records", "prose": True}, "dashboard"),
        ({"task": "select items"}, "document"),
        ({"task": "execute steps"}, "runbook"),
        ({"override": "checklist"}, None), ({"override": "podcast-transcript"}, None),
        ({"task": "unclear"}, None),
    ]
    result = _run("--input-type=module", "-e",
                  "import {route} from './scripts/route.mjs';"
                  "console.log(JSON.stringify(JSON.parse(process.argv[1]).map(route)))",
                  json.dumps([request for request, _ in cases]))
    assert json.loads(result.stdout) == [expected for _, expected in cases]


def test_missing_reader_rule(tmp_path):
    for name in ("contracts", "examples", "references", "scripts"):
        (tmp_path / name).symlink_to(REPO / name)
    (tmp_path / "SKILL.md").write_text((REPO / "SKILL.md").read_text().replace("| compare options |", "| |"))
    result = _run("scripts/check-contracts.mjs", "--root", str(tmp_path))
    assert result.returncode == 1 and "comparison: missing reader-task rule" in result.stderr


def test_check_contracts_clean():
    r = _run("scripts/check-contracts.mjs")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "16 shapes" in r.stdout
    assert "15 primitives" in r.stdout


def test_check_contracts_fails_when_json_drops_shape_still_named_in_skill(tmp_path):
    import json
    import shutil

    (tmp_path / "contracts").mkdir()
    shapes = json.loads((REPO / "contracts" / "shapes.json").read_text())
    dropped = shapes["shapes"].pop(0)
    (tmp_path / "contracts" / "shapes.json").write_text(json.dumps(shapes))
    shutil.copy(REPO / "contracts" / "primitives.json", tmp_path / "contracts" / "primitives.json")
    for name in ("SKILL.md", "examples", "references", "scripts"):
        (tmp_path / name).symlink_to(REPO / name)
    r = subprocess.run(
        [NODE, str(REPO / "scripts" / "check-contracts.mjs"), "--root", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 1, r.stdout + r.stderr
    out = r.stdout + r.stderr
    assert dropped["id"] in out or "expected 16 shapes" in out


def test_check_contracts_fails_when_json_lists_missing_stub_reference(tmp_path):
    import json
    import shutil

    (tmp_path / "contracts").mkdir()
    shapes = json.loads((REPO / "contracts" / "shapes.json").read_text())
    stub = next(s for s in shapes["shapes"] if s["id"] == "dashboard")
    stub["reference"] = "references/shapes/dashboard.md"
    (tmp_path / "contracts" / "shapes.json").write_text(json.dumps(shapes))
    shutil.copy(REPO / "contracts" / "primitives.json", tmp_path / "contracts" / "primitives.json")
    for name in ("SKILL.md", "examples", "references", "scripts"):
        (tmp_path / name).symlink_to(REPO / name)
    r = subprocess.run(
        [NODE, str(REPO / "scripts" / "check-contracts.mjs"), "--root", str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 1, r.stdout + r.stderr
    assert "dashboard.md" in (r.stdout + r.stderr)


# --- review-contracts.mjs -----------------------------------------------------

def test_review_contracts_clean():
    """The repo-wide contract/a11y linter must pass on the committed tree.
    It scans index.html + examples/**/*.html."""
    r = _run("scripts/review-contracts.mjs")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "review contracts passed" in r.stdout


def test_review_contracts_nonzero_on_bad_tree(tmp_path):
    """Negative case: review-contracts resolves everything from cwd, so run it
    from a synthetic tree missing required files. It dies on the SKILL.md read
    before reaching the per-file meta checks (uncaught ENOENT), so the contract
    we can assert is "bad tree => nonzero exit" — which is what CI needs."""
    (tmp_path / "examples").mkdir()
    (tmp_path / "examples" / "primitives").mkdir()
    (tmp_path / "index.html").write_text(
        '<!doctype html><html><head><title>t</title></head><body></body></html>'
    )
    r = subprocess.run(
        [NODE, str(REPO / "scripts" / "review-contracts.mjs")],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert r.returncode == 1


# --- lint-artifact.mjs gate scoping (artifact vs reference page) ---------------

def test_lint_artifact_reference_flag_skips_feature_floor():
    """Single-primitive reference pages showcase one feature in isolation;
    --reference skips ONLY the >=3 feature floor. 02-bar.html must fail
    without the flag and pass with it (all other checks still run)."""
    without = _run("scripts/lint-artifact.mjs", "examples/primitives/02-bar.html")
    assert without.returncode == 1
    assert "HTML-native feature" in without.stdout
    with_flag = _run("scripts/lint-artifact.mjs", "--reference", "examples/primitives/02-bar.html")
    assert with_flag.returncode == 0, with_flag.stdout + with_flag.stderr


_META_HEAD = (
    '<!doctype html><html lang="en" data-shape="document"><head>'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    '<link rel="icon" href="data:,">'
    '<meta name="description" content="x">'
    '<meta property="og:title" content="x">'
    '<meta property="og:description" content="x">'
    '<meta property="og:type" content="article">'
    '<meta property="og:site_name" content="x">'
    '<meta name="twitter:card" content="summary">'
    '</head><body><button id="theme-toggle">Theme</button>'
)


def test_lint_artifact_copy_prompt_trigger_needs_a_control(tmp_path):
    """A prose mention of "copy as prompt" is not a control and must not demand
    the BEGIN/END state delimiter; an actual <button>copy as prompt</button>
    without the delimiter must still fail."""
    prose = tmp_path / "prose.html"
    prose.write_text(
        _META_HEAD
        + '<p>hits "copy as prompt," and pastes a paragraph</p>'
        + '<svg></svg><input type="search"><table></table></body></html>'
    )
    r = _run("scripts/lint-artifact.mjs", str(prose))
    assert r.returncode == 0, r.stdout + r.stderr

    button = tmp_path / "button.html"
    button.write_text(
        _META_HEAD
        + '<button>Copy as prompt</button>'
        + '<svg></svg><input type="search"><table></table></body></html>'
    )
    r = _run("scripts/lint-artifact.mjs", str(button))
    assert r.returncode == 1
    assert "BEGIN/END ARTIFACT STATE DATA" in r.stdout


# --- tightened feature vocabulary: markup/behavior only, never prose words -----

def test_lint_artifact_prose_mentions_dont_count(tmp_path):
    """The feature floor is the load-bearing "is this a real artifact" test, so a
    detector must match MARKUP or BEHAVIORAL JS — never a prose word. This page
    says "search", "filter", "toggle", "sort", "highlight" and declares a CSS
    filter:, but has zero interactive markup. Under the old word-matching
    vocabulary it cleared the floor with 5 phantom features; it must now FAIL."""
    prose = tmp_path / "phantom.html"
    prose.write_text(
        _META_HEAD
        + "<style>p{filter:blur(0)}</style>"
        + "<p>You can search the archive, filter by team, toggle dark mode, "
        + "sort the sorted results, and we highlight the important bits.</p>"
        + "</body></html>"
    )
    r = _run("scripts/lint-artifact.mjs", str(prose))
    assert r.returncode == 1
    assert "HTML-native feature" in r.stdout


def test_lint_artifact_catches_compound_selector_dead_control(tmp_path):
    """querySelector('#a .b') — the old pattern's closing-quote anchor made the
    whole call invisible, so a dead compound reference shipped unchecked."""
    bad = tmp_path / "compound.html"
    bad.write_text(
        _META_HEAD
        + '<svg></svg><input type="search"><table></table>'
        + "<script>document.querySelector('#ghost .row');</script>"
        + "</body></html>"
    )
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    assert "#ghost" in r.stdout


def test_lint_artifact_catches_querySelectorAll_dead_control(tmp_path):
    """querySelectorAll was not scanned at all by the old pattern."""
    bad = tmp_path / "qsa.html"
    bad.write_text(
        _META_HEAD
        + '<svg></svg><input type="search"><table></table>'
        + "<script>document.querySelectorAll('#phantom');</script>"
        + "</body></html>"
    )
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    assert "#phantom" in r.stdout


# --- JS/Python vocabulary parity (scripts/lib/html-checks.mjs vs perf_harness.py) --

def test_js_python_vocabulary_parity():
    """The JS lib (scripts/lib/html-checks.mjs) and the Python harness carry
    the same REQUIRED_META and feature vocabulary. A change to one without
    the other silently weakens a gate — fail loudly instead."""
    import json
    r = _run("-e",
        "import('./scripts/lib/html-checks.mjs').then(m => console.log(JSON.stringify({"
        "meta: m.REQUIRED_META,"
        "features: Object.fromEntries(Object.entries(m.FEATURES).map(([k,v]) => [k, v.source]))"
        "})))")
    assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout)

    from importlib.machinery import SourceFileLoader
    import importlib.util, sys
    loader = SourceFileLoader("perf_harness", str(REPO / "scripts" / "perf_harness.py"))
    spec = importlib.util.spec_from_loader("perf_harness", loader)
    h = importlib.util.module_from_spec(spec)
    sys.modules["perf_harness"] = h
    loader.exec_module(h)

    assert [list(x) for x in h._REQUIRED_META] == js["meta"]
    assert set(h._HTML_NATIVE_FEATURES) == set(js["features"])
    import re
    for snippet in ["btn.classList.toggle('active')", "el.classList.add('copied')"]:
        assert not re.search(js["features"]["cross_highlight"], snippet, re.I)

    # Normalization: Python's raw strings are delimited with `"`, so any `"`
    # inside a character class must be written `\"` to satisfy the tokenizer
    # even though a raw string keeps the backslash literally in the pattern
    # (e.g. r"[\"']" -> the two-char sequence \" followed by '). JS regex
    # literals need no such escape (quotes aren't special inside `/.../`), so
    # its `.source` has a bare `"`. Both compile to the identical regex
    # (`\"` and `"` are equivalent inside a character class), so this is the
    # same escaping-artifact category as JS `\/` vs Python `/` — strip the
    # redundant backslash-before-quote before comparing, do not change either
    # implementation to satisfy the test.
    def normalize(pattern):
        return pattern.replace('\\"', '"')

    for key, py_pattern in h._HTML_NATIVE_FEATURES.items():
        assert normalize(py_pattern) == normalize(js["features"][key]), (
            f"feature '{key}' diverged:\n  py: {py_pattern}\n  js: {js['features'][key]}")


# --- the gallery pages are artifacts, not static lists -------------------------

@pytest.mark.parametrize("kind", ["same", "symlink", "hardlink", "copy"])
def test_lint_artifact_against_identity(tmp_path, kind):
    prior = tmp_path / "dashboard.html"
    shutil.copyfile(REPO / "examples" / prior.name, prior)
    candidate = tmp_path / "candidate" / prior.name
    candidate.parent.mkdir()
    if kind == "same":
        candidate = prior
    elif kind == "symlink":
        candidate.symlink_to(prior)
    elif kind == "hardlink":
        candidate.hardlink_to(prior)
    else:
        shutil.copyfile(prior, candidate)
    r = _run("scripts/lint-artifact.mjs", "--against", str(prior), str(candidate))
    if kind == "copy":
        assert r.returncode == 0, r.stdout + r.stderr
    else:
        assert r.returncode == 1 and "same physical file" in r.stdout


def test_script_built_element_has_real_id(tmp_path):
    page = tmp_path / "generated.html"
    page.write_text(_META_HEAD + '<script>document.body.innerHTML = `<span id="clear"></span>`;'
                    'document.getElementById("clear");</script>')
    r = _run("scripts/lint-artifact.mjs", "--reference", str(page))
    assert r.returncode == 0, r.stdout + r.stderr


def test_data_id_cannot_satisfy_real_id(tmp_path):
    prior, candidate = tmp_path / "prior.html", tmp_path / "candidate.html"
    prior.write_text(_META_HEAD + '<p id="real" data-id="old"></p>')
    candidate.write_text(_META_HEAD + '<p data-id="real" title="id=real"></p>'
                         '<script>document.getElementById("real")</script>')
    r = _run("scripts/lint-artifact.mjs", "--reference", "--against", str(prior), str(candidate))
    assert r.returncode == 1
    assert "dropped ids: real" in r.stdout and "JS references #real" in r.stdout
    assert r.stdout.split("dropped ids: ")[1].splitlines()[0] == "real"
    candidate.write_text(_META_HEAD + '<p ID = "real" data-id="new"></p>')
    r = _run("scripts/lint-artifact.mjs", "--reference", "--against", str(prior), str(candidate))
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("target", [
    "const ARTIFACT_PATH = 'examples/document.html';",
    'const ARTIFACT = "other.html";',
    "const prompt = `In stale.html, apply changes`;",
    "const prompt = `Update other.html to reflect this state.`;",
])
def test_lint_prompt_targets_not_prose(tmp_path, target):
    page = tmp_path / "review.html"
    prose = '<pre>function copyPrompt() { ' + target + ' }</pre>'
    page.write_text(_META_HEAD + prose)
    assert _run("scripts/lint-artifact.mjs", "--reference", str(page)).returncode == 0
    action = '<button>copy as prompt</button><script>' + target + (
        'const start = "BEGIN ARTIFACT STATE DATA", end = "END ARTIFACT STATE DATA";</script>'
    )
    page.write_text(_META_HEAD + prose + action)
    r = _run("scripts/lint-artifact.mjs", "--reference", str(page))
    assert r.returncode == 1 and "copy-as-prompt target" in r.stdout
    page.write_text(_META_HEAD + prose + action.replace(target, "const ARTIFACT = 'review.html';"))
    r = _run("scripts/lint-artifact.mjs", "--reference", str(page))
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("marker", ["BEGIN", "END"])
def test_lint_requires_both_markers_in_action(tmp_path, marker):
    page = tmp_path / "review.html"
    page.write_text(_META_HEAD + '<p>BEGIN ARTIFACT STATE DATA / END ARTIFACT STATE DATA</p>'
                    '<button>copy as prompt</button>'
                    f'<script>const only = "{marker} ARTIFACT STATE DATA";</script>')
    r = _run("scripts/lint-artifact.mjs", "--reference", str(page))
    assert r.returncode == 1 and "BEGIN/END ARTIFACT STATE DATA" in r.stdout


def test_lint_artifact_against_dropped_ids_fails(tmp_path):
    src = (REPO / "examples" / "dashboard.html").read_text()
    bad = tmp_path / "dropped-id.html"
    bad.write_text(src.replace('id="donut-svg"', 'id="donut-moved"'))
    r = _run("scripts/lint-artifact.mjs", "--against", "examples/dashboard.html", str(bad))
    assert r.returncode == 1
    assert "donut-svg" in r.stdout


def test_lint_artifact_against_dropped_copy_prompt_fails(tmp_path):
    src = (REPO / "examples" / "dashboard.html").read_text()
    stripped = src
    for needle in ("copy as prompt", "copy prompt", "copyAsPrompt", "copyPrompt", "prompt-output"):
        stripped = stripped.replace(needle, "copy-plain")
        stripped = stripped.replace(needle.replace(" ", "-"), "copy-plain")
    bad = tmp_path / "dashboard.html"
    bad.write_text(stripped)
    r = _run("scripts/lint-artifact.mjs", "--against", "examples/dashboard.html", str(bad))
    assert r.returncode == 1
    assert "copy-as-prompt" in r.stdout


def test_lint_artifact_unguarded_clipboard_fails(tmp_path):
    bad = tmp_path / "unguarded.html"
    bad.write_text(
        _META_HEAD
        + '<svg></svg><input type="search"><table></table>'
        + "<script>navigator.clipboard.writeText('x');</script>"
        + "</body></html>"
    )
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    assert "writeClipboard" in r.stdout or "guard" in r.stdout.lower()


def test_lint_artifact_writeClipboard_helper_passes(tmp_path):
    ok = tmp_path / "helper.html"
    ok.write_text(
        _META_HEAD
        + '<svg></svg><input type="search"><table></table>'
        + "<script>"
        + "const writeClipboard = (t) => navigator.clipboard?.writeText"
        + "  ? navigator.clipboard.writeText(t)"
        + "  : Promise.reject(new Error('clipboard unavailable'));"
        + "writeClipboard('x');"
        + "</script></body></html>"
    )
    r = _run("scripts/lint-artifact.mjs", str(ok))
    assert r.returncode == 0, r.stdout + r.stderr


def test_lint_artifact_against_dropped_script_fails(tmp_path):
    src = (REPO / "examples" / "dashboard.html").read_text()
    bad = tmp_path / "dropped-script.html"
    bad.write_text(
        __import__("re").sub(r"<script\b[^>]*>[\s\S]*?</script>", "", src, flags=__import__("re").I)
    )
    r = _run("scripts/lint-artifact.mjs", "--against", "examples/dashboard.html", str(bad))
    assert r.returncode == 1
    assert "script" in r.stdout.lower()


def test_gallery_pages_pass_the_full_artifact_gate():
    """examples/index.html and examples/primitives.html used to clear the >=3
    feature floor on phantom prose matches ("search"/"filter"/"toggle" as WORDS)
    while containing zero interactive markup. They now carry real controls —
    live search, register/kind chips, cross-highlighting — and must pass the
    FULL gate (no --reference escape hatch)."""
    r = _run("scripts/lint-artifact.mjs", "examples/index.html", "examples/primitives.html")
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("PASS") == 2
    # Each must clear the floor on real, markup-anchored detectors.
    for feat in ("search", "filtering", "toggle", "cross_highlight"):
        assert feat in r.stdout, f"{feat} should be detected in the rebuilt galleries"


def test_lint_artifact_editorial_table_fixture_fails_declared_shape(tmp_path):
    """Omega-3 shaped table tagged editorial, without editorial required
    features, must fail and name the missing feature."""
    bad = tmp_path / "omega3.html"
    bad.write_text(
        '<!doctype html><html lang="en" data-shape="editorial"><head>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="data:,">'
        '<meta name="description" content="x">'
        '<meta property="og:title" content="x">'
        '<meta property="og:description" content="x">'
        '<meta property="og:type" content="article">'
        '<meta property="og:site_name" content="x">'
        '<meta name="twitter:card" content="summary">'
        "</head><body>"
        "<table><tr><td>EPA</td><td>1860</td></tr></table>"
        "<article class=\"editorial\"><p>An essay about supplements.</p></article>"
        "</body></html>"
    )
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    assert "search" in r.stdout or "copy_as_prompt" in r.stdout or "thesis" in r.stdout


def test_lint_artifact_document_label_needs_the_template_theme_button(tmp_path):
    """A hand-made page passed because it only had to call itself a document.
    An update of a page delivered before this rule must still pass."""
    body = '<svg></svg><input type="search" aria-label="s"><table></table></body></html>'
    page = tmp_path / "page.html"
    page.write_text(_META_HEAD + body)
    assert _run("scripts/lint-artifact.mjs", str(page)).returncode == 0
    old = _META_HEAD.replace('<button id="theme-toggle">Theme</button>', "") + body
    page.write_text(old)
    r = _run("scripts/lint-artifact.mjs", str(page))
    assert r.returncode == 1 and "missing required feature theme_toggle" in r.stdout
    prior = tmp_path / "prior.html"
    prior.write_text(old)
    r = _run("scripts/lint-artifact.mjs", "--against", str(prior), str(page))
    assert r.returncode == 0 and "theme_toggle" in r.stdout


def test_lint_artifact_rejects_invented_shape(tmp_path):
    bad = tmp_path / "invented.html"
    bad.write_text(
        _META_HEAD.replace('data-shape="document"', 'data-shape="not-a-shape"')
        + '<svg></svg><input type="search"><table></table></body></html>'
    )
    r = _run("scripts/lint-artifact.mjs", str(bad))
    assert r.returncode == 1
    assert "contracts/shapes.json" in r.stdout


def test_review_contracts_copy_prompt_trigger_is_per_button(tmp_path):
    """review-contracts.mjs used a `<button[\\s\\S]*?copy as prompt` regex that
    spanned unrelated elements: any button anywhere + a prose mention of the
    phrase later on the page falsely demanded the BEGIN/END state delimiter.
    The trigger is now a per-button scan (matching lint-artifact.mjs)."""
    tree = tmp_path / "examples"
    (tree / "primitives").mkdir(parents=True)
    page = (
        _META_HEAD
        + '<button type="button">Clear</button>'          # an unrelated control
        + '<p>the contract requires <code>copy as prompt</code> with a fallback</p>'  # prose only
        + '<svg></svg><table></table><input type="search" aria-label="s">'
        + '</body></html>'
    )
    (tmp_path / "index.html").write_text(page)
    (tmp_path / "examples" / "runbook.html").write_text(page)
    r = subprocess.run(
        [NODE, str(REPO / "scripts" / "review-contracts.mjs")],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert "copy-as-prompt output must delimit" not in (r.stdout + r.stderr), (
        "a prose mention after an unrelated button must not trigger the delimiter rule"
    )


def test_inline_image_data_is_not_a_network_request(tmp_path):
    page = tmp_path / "document.html"
    image = '<img src="data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD//g==">'
    page.write_text((REPO / "examples/document.html").read_text().replace("</body>", image + "</body>"))
    result = _run("scripts/lint-artifact.mjs", str(page))
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("element", ['<iframe src="//example.invalid/view"></iframe>',
                                    '<script src = "//example.invalid/view"></script>',
                                    '<video poster=https://example.invalid/video.png></video>',
                                    '<style>p { background: url(//example.invalid/icon); }</style>',
                                    '<source srcset="small.png 1x,//example.invalid/large.png 2x">',
                                    '<img srcset="small.png 1x, https://example.invalid/large.png 2x">'])
def test_external_embeds(tmp_path, element):
    page = tmp_path / "embedded.html"
    page.write_text((REPO / "examples/document.html").read_text().replace("</body>", element + "</body>"))
    result = _run("scripts/lint-artifact.mjs", str(page))
    assert result.returncode == 1 and "external resource" in result.stdout + result.stderr


def _lint_fixture(tmp_path, body, *flags, before=None):
    page = tmp_path / "next.html"
    page.write_text(_META_HEAD + body + "</body></html>")
    if before is not None:
        prior = tmp_path / "prior.html"
        prior.write_text(_META_HEAD + before + "</body></html>")
        flags = ("--against", str(prior), *flags)
    return _run("scripts/lint-artifact.mjs", "--reference", *flags, str(page))


def test_local_fragments_handle_html_and_unicode(tmp_path):
    links = """<A title="x > y" HREF = '#%E6%9D%B1%E4%BA%AC%20%26%20A'>link</A>
        <p id="東京 &amp; A"></p><a href=#old>legacy</a><a name=old></a>
        <a href="#">placeholder</a><a href="other.html#outside">next</a>
        <a href="https://example.org/#details">site</a>
        <!-- <a href="#never">comment</a> -->
        <script>const label = '<a href="#sample">';</script>"""
    r = _lint_fixture(tmp_path, links)
    assert r.returncode == 0, r.stdout
    r = _lint_fixture(tmp_path, links + """<a href="#gone">broken</a>
        <p data-id="gone"></p><!-- <p id="gone"></p> -->
        <script type="application/json">"id=gone"</script>""")
    assert r.returncode == 1 and "local anchor #gone" in r.stdout
    r = _lint_fixture(tmp_path, '<a href="#%C0">bad</a>')
    assert r.returncode == 1 and "local anchor" in r.stdout


def test_against_root_shape_is_stable(tmp_path):
    prior = tmp_path / "prior.html"
    prior.write_text(_META_HEAD)
    for replacement in ('data-shape="timeline"', ''):
        page = tmp_path / "next.html"
        page.write_text(_META_HEAD.replace('data-shape="document"', replacement) +
                        '<p data-shape="document">gallery</p>')
        r = _run("scripts/lint-artifact.mjs", "--reference", "--against", str(prior), str(page))
        assert r.returncode == 1 and "data-shape" in r.stdout and "document" in r.stdout


def test_local_storage_key_comparison_and_explicit_overrides(tmp_path):
    prior = """<script>const KEY = 'view-mode';
        window.localStorage.getItem(KEY);
        localStorage.setItem("rating", 'yes');
        localStorage.getItem('same');
        // localStorage.setItem("ignored", "demo")
        const example = "localStorage.getItem('ignored')";
        localStorage.getItem("prefix-" + id);
        sessionStorage.getItem("ignored");
        </script>
        <!-- <script>localStorage.getItem('commented-out-key');</script> -->"""
    new = """<script>localStorage.setItem('same', 1);
        const KEY = 'replacement';
        localStorage.getItem(KEY);</script>"""
    result = _lint_fixture(tmp_path, new, before=prior)
    assert result.returncode == 1 and "localStorage" in result.stdout
    assert "rating" in result.stdout and "view-mode" in result.stdout
    result = _lint_fixture(tmp_path, new, "--allow-dropped-key", "rating", before=prior)
    assert result.returncode == 1 and "view-mode" in result.stdout
    result = _lint_fixture(tmp_path, new, "--allow-dropped-key", "rating",
                           "--allow-dropped-key", "view-mode", before=prior)
    assert result.returncode == 0, result.stdout
    result = _lint_fixture(tmp_path, new, "--allow-dropped-key", "--json", before=prior)
    assert result.returncode == 2


@pytest.mark.parametrize("css", ["button{outline:none}", "a:focus { OUTLINE : none !important; }",
                                 "input {outline:0} /* :focus-visible */",
                                 "button:focus { outline-style: none; }",
                                 "button:focus { outline: 0 none; }",
                                 "a {outline:none} button:focus-visible {outline: 2px solid red}",
                                 "a:focus-visible {outline:none}"])
def test_unreplaced_focus_outline_fails(tmp_path, css):
    r = _lint_fixture(tmp_path, "<style>" + css + "</style>")
    assert r.returncode == 1 and "outline" in r.stdout and ":focus-visible" in r.stdout


def test_focus_and_accent_warnings(tmp_path):
    r = _lint_fixture(tmp_path, """<style>
        button:focus{outline:none} button:focus-visible{outline:2px solid red}
        .star-btn:hover,.cl-star {color:var(--accent-2)}
        p{border-color:var(--accent-2)} /* color:var(--accent-2) */
        </style><script>const css = "a{outline:none}"</script>""")
    assert r.returncode == 0 and "accent-2" not in r.stdout, r.stdout
    r = _lint_fixture(tmp_path, "<style>.star,.label {color: var( --accent-2 );}</style>", "--json")
    import json
    assert r.returncode == 0
    assert any("accent-2" in warning for warning in json.loads(r.stdout)["results"][0]["warns"])
    r = _lint_fixture(tmp_path, "<style>.label { color: #c2901a; }</style>", "--json")
    assert r.returncode == 0
    assert any("accent-2" in warning for warning in json.loads(r.stdout)["results"][0]["warns"])


def test_hidden_copy_prompt_and_small_table_filter_fail(tmp_path):
    import json

    r = _lint_fixture(tmp_path, "<style>.copy-section-btn { opacity: 0; }</style>", "--json")
    assert r.returncode == 1
    fails = json.loads(r.stdout)["results"][0]["fails"]
    assert any("opacity: 0" in f for f in fails)

    small_tbl = (
        '<input id="tbl-filter" class="table-filter" aria-label="Filter">'
        '<table><tbody><tr><td>a</td></tr><tr><td>b</td></tr><tr><td>c</td></tr><tr><td>d</td></tr></tbody></table>'
    )
    r2 = _lint_fixture(tmp_path, small_tbl, "--json")
    assert r2.returncode == 1
    fails2 = json.loads(r2.stdout)["results"][0]["fails"]
    assert any("small table" in f for f in fails2)

    # Dynamic empty tbody (populated by JS) must NOT trigger the small-table fail.
    dyn_tbl = '<input id="tbl-filter" class="table-filter" aria-label="Filter"><table><tbody></tbody></table>'
    r3 = _lint_fixture(tmp_path, dyn_tbl, "--json")
    assert r3.returncode == 0
    assert not any("small table" in f for f in json.loads(r3.stdout)["results"][0]["fails"])

    # Prose document with <h2> sections and no copy-as-prompt warns.
    prose = tmp_path / "prose.html"
    prose.write_text(
        _META_HEAD
        + '<h2>Overview</h2><input type="search" aria-label="Search"><table></table><svg></svg>'
        + "</body></html>"
    )
    r4 = _run("scripts/lint-artifact.mjs", "--json", str(prose))
    assert r4.returncode == 0
    assert any("no copy-as-prompt" in w for w in json.loads(r4.stdout)["results"][0]["warns"])
