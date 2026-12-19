"""Tests for scripts/phone-check.mjs — the true-375px viewport check.

`chrome --window-size=375` clamps to ~500px, so a page that overflows at phone
width used to pass a screenshot check. phone-check.mjs frames the artifact in a
375px iframe and measures inside it.

Run from the repo root:
    uv run --with pytest pytest tests/test_phone_check.py -v
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
REAL_CHROME = Path(os.environ.get("PHONE_CHECK_CHROME") or
                   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
SCRIPT = str(REPO / "scripts" / "phone-check.mjs")
BATCH = REPO / "scripts" / "browser-tasks.mjs"

pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")
needs_chrome = pytest.mark.skipif(not REAL_CHROME.exists(), reason="real Chrome not installed")

_HEAD = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1"><title>t</title></head><body>'
)


def _run(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [NODE, SCRIPT, *args], cwd=REPO, capture_output=True, text=True,
        env={**os.environ, **(env or {})},
    )


def test_instrument_preserves_head_and_script_order():
    result = subprocess.run([NODE, "--input-type=module", "-e", """
        import { instrument } from './scripts/phone-check.mjs';
        const page = '<!doctype html><html><head data-x="1"><script>boot()</script></head></html>';
        console.log(instrument(page));
    """], cwd=REPO, capture_output=True, text=True, check=True)
    assert result.stdout.startswith('<!doctype html><html><head data-x="1"><meta name="task-page">')
    assert result.stdout.index("unhandledrejection") < result.stdout.index("boot()")


@needs_chrome
def test_example_document_fits_a_375px_viewport():
    r = _run("examples/document.html", "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    report = json.loads(r.stdout)
    assert report["viewport"] == 375
    assert report["overflow"] is False


@needs_chrome
def test_validation_fails_on_runtime_errors(tmp_path):
    page = tmp_path / "document.html"
    source = (REPO / "examples/document.html").read_text()
    page.write_text(source.replace("</head>", """<script>Promise.reject("unhandled");
        throw Error("startup")</script></head>"""))
    result = subprocess.run([NODE, "scripts/validate.mjs", page], cwd=REPO, capture_output=True, text=True)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "startup" in result.stdout and "unhandled" in result.stdout


@needs_chrome
def test_fixed_width_block_fails_and_is_named(tmp_path):
    bad = tmp_path / "wide.html"
    bad.write_text(_HEAD + '<div class="fixed-block" style="width:600px;height:20px">x</div></body></html>')
    r = _run(str(bad))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "scrolls horizontally" in r.stdout
    assert "div.fixed-block" in r.stdout


@needs_chrome
def test_wide_table_inside_scroll_container_passes(tmp_path):
    ok = tmp_path / "scroll.html"
    ok.write_text(
        _HEAD + '<div style="overflow-x:auto"><table style="width:900px"><tr><td>x</td></tr></table></div></body></html>'
    )
    r = _run(str(ok))
    assert r.returncode == 0, r.stdout + r.stderr


@needs_chrome
def test_small_form_control_fails(tmp_path):
    bad = tmp_path / "input.html"
    bad.write_text(_HEAD + '<input id="q" style="font-size:12px"></body></html>')
    r = _run(str(bad))
    assert r.returncode == 1
    assert "input#q" in r.stdout


def test_missing_browser_exits_2(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(_HEAD + "</body></html>")
    r = _run(str(page), env={"PHONE_CHECK_CHROME": "/nonexistent/browser"})
    assert r.returncode == 2
    assert "no Chrome/Chromium found" in r.stderr

    batch = subprocess.run([NODE, BATCH], cwd=REPO, capture_output=True, text=True,
                           env={**os.environ, "PHONE_CHECK_CHROME": "/nonexistent/browser"})
    assert batch.returncode == 2
    assert "no Chrome/Chromium found" in batch.stderr


@needs_chrome
def test_explicit_viewport(tmp_path):
    page = tmp_path / "height.html"
    page.write_text(_HEAD + "</body></html>")
    r = _run(str(page), "--width", "951", "--height", "585", "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    report = json.loads(r.stdout)
    assert (report["viewport"], report["height"]) == (951, 585)


@needs_chrome
def test_screenshot_with_unicode_and_url_punctuation(tmp_path):
    page = tmp_path / "résumé #1 & 東京.html"
    page.write_text(_HEAD + "<p>text</p></body></html>")
    shot = tmp_path / "preview #1.png"
    result = _run(str(page), "--screenshot", str(shot), "--json")
    assert result.returncode == 0, result.stderr
    assert shot.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


@needs_chrome
def test_batch_geometry_and_events(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    for script in (SCRIPT, BATCH):
        shutil.copy(script, scripts)
    (scripts / "lib").mkdir()
    shutil.copy(BATCH.parent / "lib/local-files.mjs", scripts / "lib")
    (tmp_path / "examples/primitives").mkdir(parents=True)
    fixtures = {
        "index.html": '<div style="overflow:auto"><table style="width:1500px">'
                      '<tr><td align="right"><button>scroll</button></td></tr></table></div>',
        "examples/hidden.html": '<div style="width:20px;overflow:hidden"><button>hidden</button></div>',
        "examples/covered.html": '<button>covered</button><div style="position:fixed;inset:0"></div>',
        "examples/primitives/error.html": '<div style="height:2000px"></div>'
                                          '<script>onscroll=()=>{throw Error("fixture")}</script>',
    }
    for name, html in fixtures.items():
        (tmp_path / name).write_text(_HEAD + html + "</body></html>")
    cmd = [NODE, scripts / BATCH.name, "--fixtures", "--round-trip", "--json"]
    r = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 2 and "Required module missing" in r.stderr
    (scripts / "round-trip-tasks.mjs").write_text(
        "export async function roundTripTasks(open, check) {"
        "const win = await open('index.html', 382, 580);"
        "check(win.document.querySelector('button').textContent === 'scroll', 'fixture loaded');}"
    )
    r = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 1, r.stdout + r.stderr
    report = json.loads(r.stdout)
    assert report["roundTripChecks"] == 1
    assert report["cases"] == len(fixtures) * len(report["sizes"])
    failures = report["failures"]
    assert {f["file"] for f in failures} == fixtures.keys() - {"index.html"}
    for file, action in [("hidden", "clipped"), ("covered", "hit"), ("error", "JavaScript error")]:
        assert any(file in f["file"] and action in f["action"] for f in failures), failures
    assert all({"size", "actual", "expected"} <= f.keys() for f in failures)


def test_symlinked_cli_invocation_executes(tmp_path):
    link = tmp_path / "skill-link"
    link.symlink_to(REPO, target_is_directory=True)
    missing = tmp_path / "does-not-exist.html"
    r = subprocess.run([NODE, str(link / "scripts" / "phone-check.mjs"), str(missing)],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "no such file" in r.stderr.lower()
