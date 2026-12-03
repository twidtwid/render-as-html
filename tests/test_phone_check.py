"""Tests for scripts/phone-check.mjs — the true-375px viewport check.

`chrome --window-size=375` clamps to ~500px, so a page that overflows at phone
width used to pass a screenshot check. phone-check.mjs frames the artifact in a
375px iframe and measures inside it.

Run from the repo root:
    uv run --with pytest pytest tests/test_phone_check.py -v
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
REAL_CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
SCRIPT = str(REPO / "scripts" / "phone-check.mjs")

pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")
needs_chrome = pytest.mark.skipif(not REAL_CHROME.exists(), reason="real Chrome not installed")

_HEAD = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1"><title>t</title></head><body>'
)


def _run(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    import os

    return subprocess.run(
        [NODE, SCRIPT, *args], cwd=REPO, capture_output=True, text=True,
        env={**os.environ, **(env or {})},
    )


@needs_chrome
def test_example_document_fits_a_375px_viewport():
    r = _run("examples/document.html", "--json")
    assert r.returncode == 0, r.stdout + r.stderr
    report = json.loads(r.stdout)
    assert report["viewport"] == 375
    assert report["overflow"] is False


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
