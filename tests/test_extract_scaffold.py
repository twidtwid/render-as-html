"""Tests for scripts/extract-scaffold.mjs — prints the marked CSS / base-JS
regions of a shape example so build scripts never slice it by line number.

Run from the repo root:
    uv run --with pytest pytest tests/test_extract_scaffold.py -v

Node is required; tests skip cleanly if node is unavailable.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")

FIXTURE = """<!doctype html>
<html lang="en"><head>
<style>
  /* scaffold:css:begin (a free note) */
  :root { --ink: #111; }

  p { color: var(--ink); }
  /* scaffold:css:end */
</style>
</head><body>
<script>
  /* scaffold:js-head:begin */
const a = 1;

  /* scaffold:js-head:end */
  const demoOnly = document.getElementById('demo');
  /* scaffold:js-foot:begin */
  (function() { return a; })();
  /* scaffold:js-foot:end */
</script>
</body></html>
"""

FIXTURE_PARTS = {
    "css": "  :root { --ink: #111; }\n\n  p { color: var(--ink); }",
    "js-head": "const a = 1;\n",
    "js-foot": "  (function() { return a; })();",
}


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [NODE, "scripts/extract-scaffold.mjs", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
    )


def _examples(tmp_path: Path, text: str = FIXTURE) -> str:
    (tmp_path / "fixture.html").write_text(text, encoding="utf-8")
    return str(tmp_path)


@pytest.mark.parametrize("part", sorted(FIXTURE_PARTS))
def test_part_prints_the_lines_between_its_markers(tmp_path, part):
    r = _run("fixture", "--part", part, "--examples-dir", _examples(tmp_path))
    assert r.returncode == 0, r.stderr
    # Exact text between the marker lines, plus one terminating newline.
    assert r.stdout == FIXTURE_PARTS[part] + "\n"


def test_json_returns_every_part_exactly(tmp_path):
    r = _run("fixture", "--json", "--examples-dir", _examples(tmp_path))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"shape": "fixture", "parts": FIXTURE_PARTS}


def test_renamed_document_copy_action(tmp_path):
    result = _run("document", "--part", "js-head")
    assert result.returncode == 0, result.stderr
    output = tmp_path / "review.html"
    stamp = "const ARTIFACT_PATH = 'document.html';"
    assert result.stdout.count(stamp) == 1
    script = result.stdout.replace(stamp, f"const ARTIFACT_PATH = {json.dumps(output.name)};")
    # Run the actual handler with a denied clipboard, not a regex on its source.
    r = subprocess.run([NODE, "-e", """
const fallback = {classList:{add(){}}, focus(){}, select(){}};
const section = {
  querySelector: () => ({textContent: 'Heading'}),
  cloneNode: () => ({querySelectorAll: () => [], innerText: 'Context'})
};
const document = {
  querySelectorAll: () => [],
  getElementById: id => id === 'review' ? section : fallback
};
const action = new Function('navigator', 'document', 'setTimeout', process.argv[1] + ';return copySection');
const navigatorStub = {clipboard: {writeText(text) {
  require('node:assert/strict').equal(fallback.value, text);
  return Promise.reject(Error('denied'));
}}};
action(navigatorStub, document, () => {})('review', {classList:{add(){}}});
setImmediate(() => console.log(fallback.value));
""", script], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("In review.html, revise the section #review ")
    assert "document.html" not in r.stdout and "examples/" not in r.stdout
    assert "BEGIN ARTIFACT STATE DATA" in r.stdout and "END ARTIFACT STATE DATA" in r.stdout


def test_document_example_carries_all_parts():
    """The shipped document shape has opted in; builders depend on these parts."""
    r = _run("document", "--json")
    assert r.returncode == 0, r.stderr
    parts = json.loads(r.stdout)["parts"]
    assert set(parts) == {"css", "demo-css", "js-head", "js-foot"}
    assert parts["css"].lstrip().startswith("/* ── Tokens") and ":root {" in parts["css"]
    assert "const writeClipboard" in parts["js-head"] and "ARTIFACT_PATH" in parts["js-head"]
    assert parts["js-foot"].lstrip().startswith("/* ── Footnote ref")
    for text in parts.values():
        # No marker lines and no enclosing tags.
        assert "scaffold:" not in text
        assert "<style" not in text and "<script" not in text and "</" not in text
    # The example's own demo widgets sit between js-head and js-foot.
    assert "Live flatten-test" not in parts["js-head"] + parts["js-foot"]


@pytest.mark.parametrize(
    ("text", "args", "needle"),
    [
        # asked-for part has no marker; the message lists the parts that exist
        (FIXTURE, ("--part", "body"), "scaffold:body:begin"),
        # begin with no end
        (FIXTURE.replace("  /* scaffold:css:end */\n", ""), ("--part", "css"), "scaffold:css:end"),
        # shape that has not opted in
        ("<!doctype html><style>p{}</style>\n", ("--json",), "no scaffold markers"),
    ],
)
def test_missing_marker_fails(tmp_path, text, args, needle):
    r = _run("fixture", *args, "--examples-dir", _examples(tmp_path, text))
    assert r.returncode == 1
    assert r.stdout == ""
    assert needle in r.stderr
    assert "at file://" not in r.stderr  # a message, not a stack trace


def test_unknown_shape_fails():
    r = _run("no-such-shape", "--part", "css")
    assert r.returncode == 2
    assert r.stdout == ""
    assert 'unknown shape "no-such-shape"' in r.stderr
    assert "document" in r.stderr  # lists the shapes that do exist


def test_dashboard_example_carries_scaffold_parts():
    r = _run("dashboard", "--json")
    assert r.returncode == 0, r.stderr
    parts = json.loads(r.stdout)["parts"]
    assert set(parts) == {"css", "js-clipboard"}
    assert ":root {" in parts["css"]
    assert "const writeClipboard" in parts["js-clipboard"]
    for text in parts.values():
        assert "scaffold:" not in text

