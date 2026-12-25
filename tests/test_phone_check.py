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


@pytest.mark.parametrize("sizes", ["", "375", "375X812", "375x0", "239x812", "4097x300", "375x4097",
                                   "375x812,", "375x812,broken"])
def test_invalid_sizes_before_launch(sizes):
    r = _run("examples/document.html", "--sizes", sizes, env={"PHONE_CHECK_CHROME": "/missing"})
    assert r.returncode == 2 and "usage:" in r.stderr


@pytest.mark.parametrize("flag,value", [("--width", "400"), ("--height", "900"), ("--sizes", "400x900")])
def test_conflicting_sizes(flag, value):
    r = _run("examples/document.html", "--sizes", "375x812", flag, value)
    assert r.returncode == 2 and "usage:" in r.stderr


def chrome_probe(tmp_path):
    probe = tmp_path / "browser wrapper"
    probe.write_text('#!/bin/sh\nprintf "start\\n" >> "$PROBE_LOG"\nexec "$REAL_CHROME" "$@"\n')
    probe.chmod(0o700)
    log = tmp_path / "launches"
    return log, {"PHONE_CHECK_CHROME": str(probe), "REAL_CHROME": str(REAL_CHROME), "PROBE_LOG": str(log)}


@needs_chrome
def test_mixed_batch_one_browser_and_first_screenshot(tmp_path):
    a = tmp_path / "a" / "same #東京.html"
    b = tmp_path / "b" / a.name
    a.parent.mkdir()
    b.parent.mkdir()
    a.write_text(_HEAD + '<div style="height:900px;width:440px"></div>'
                 '<script>localStorage.setItem("seen","yes")</script></body></html>')
    b.write_text(_HEAD + '<script>if(localStorage.getItem("seen"))throw Error("leaked");'
                 'if(innerHeight===368)Promise.reject("short height")</script></body></html>')
    log, env = chrome_probe(tmp_path)
    shot = tmp_path / "batch.png"
    result = _run(str(a), str(b), "--sizes", "375x812,594x368", "--screenshot", str(shot), "--json", env=env)
    assert result.returncode == 1, result.stdout + result.stderr
    assert log.read_text().splitlines() == ["start"]
    data = json.loads(result.stdout)
    assert data["pass"] is False
    rows = data["results"]
    assert [(r["file"], r["viewport"], r["height"]) for r in rows] == [
        (str(f), w, h) for f in (a, b) for w, h in ((375, 812), (594, 368))]
    assert [r["pass"] for r in rows] == [False, True, True, False]
    assert rows[0]["overflow"] and rows[-1]["errors"] == ["short height"]
    png = shot.read_bytes()
    assert png.startswith(b"\x89PNG") and int.from_bytes(png[16:20], "big") == 1000
    assert int.from_bytes(png[20:24], "big") >= 2400


@needs_chrome
def test_validate_batches_and_preflights_every_file(tmp_path):
    a = tmp_path / "dashboard.html"
    b = tmp_path / "document.html"
    for page in (a, b):
        shutil.copy(REPO / "examples" / page.name, page)
    shot = tmp_path / "preview.png"
    log, env = chrome_probe(tmp_path)

    def validate(*extra):
        return subprocess.run([NODE, "scripts/validate.mjs", a, b, "--screenshot", shot, *extra],
                              cwd=REPO, capture_output=True, text=True, timeout=30, env={**os.environ, **env})

    assert validate("--screenshot", shot).returncode == 2
    shot.symlink_to(b)
    assert validate().returncode == 2 and shot.is_symlink()
    shot.unlink()
    b.write_text("<html></html>")
    assert validate().returncode == 1
    assert not log.exists() and not shot.exists()
    shutil.copy(REPO / "examples" / b.name, b)
    r = validate("--sizes", "375x812,594x368")
    assert r.returncode == 0, r.stdout + r.stderr
    assert log.read_text().splitlines() == ["start"] and shot.read_bytes().startswith(b"\x89PNG")
    assert r.stdout.count("viewport ") == 4


def test_preflight_symlink_and_early_browser_exit(tmp_path):
    log, env = chrome_probe(tmp_path)
    env["REAL_CHROME"] = "/usr/bin/false"
    alias = tmp_path / "alias.html"
    alias.symlink_to(REPO / "examples/dashboard.html")
    r = _run("examples/document.html", str(alias), env=env)
    assert r.returncode == 2 and "regular" in r.stderr and not log.exists()
    r = _run("examples/document.html", "--sizes", "375x812", env=env)
    assert r.returncode == 2 and log.exists() and "Chrome" in r.stderr


@needs_chrome
def test_validate_forwards_key_override_and_canonicalizes_screenshot_parent(tmp_path):
    folder = tmp_path / "real"
    folder.mkdir()
    alias = tmp_path / "link"
    alias.symlink_to(folder, target_is_directory=True)
    prior = folder / "prior.html"
    candidate = alias / "document.html"
    page = (REPO / "examples/document.html").read_text()
    prior.write_text(page.replace("</body>", "<script>localStorage.getItem('old-view')</script></body>"))
    candidate.write_text(page)
    log, env = chrome_probe(tmp_path)
    shot = alias / "report.png"

    def validate(*args):
        return subprocess.run([NODE, "scripts/validate.mjs", "--against", prior, candidate, *args],
                              cwd=REPO, capture_output=True, text=True, timeout=30, env={**os.environ, **env})

    r = validate("--screenshot", shot)
    assert r.returncode == 1 and "old-view" in r.stdout and not log.exists()
    assert validate("--screenshot").returncode == 2
    assert validate("--allow-dropped-key").returncode == 2
    r = validate("--allow-dropped-key", "old-view", "--screenshot", shot)
    assert r.returncode == 0, r.stdout + r.stderr
    assert shot.read_bytes().startswith(b"\x89PNG") and log.read_text().splitlines() == ["start"]


@needs_chrome
def test_json_single_case_and_successful_multi_viewport(tmp_path):
    page = tmp_path / "pilot.html"
    page.write_text(_HEAD + "<p>hello</p></body></html>")
    result = _run("--sizes", "375x812", str(page), "--json")
    assert result.returncode == 0, result.stderr
    row = json.loads(result.stdout)
    assert set(row) == {"file", "ok", "viewport", "height", "scrollWidth", "scrollHeight",
                        "wide", "smallControls", "brokenImages", "errors", "overflow", "pass"}
    result = _run("--sizes", "375x812,594x368", str(page), "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["pass"] and report["results"][0] == row and report["results"][1]["height"] == 368


@needs_chrome
def test_multi_viewport_catches_overflow_on_subsequent_sizes(tmp_path):
    """Viewport-specific overflow on sizes 2..5 (shorter settle path) must still fail on the exact size."""
    page = tmp_path / "duo-breakpoint-bug.html"
    page.write_text(
        _HEAD
        + "<style>"
        + ".box{width:100%;height:20px}"
        + "@media (min-width:650px) and (max-width:700px){.box{width:820px}}"
        + "</style>"
        + '<div class="box">content</div></body></html>'
    )
    sizes = "1440x900,382x580,594x368,669x867,951x585"
    result = _run("--sizes", sizes, str(page), "--json")
    assert result.returncode == 1, result.stdout + result.stderr
    report = json.loads(result.stdout)
    assert report["pass"] is False
    by_w = {r["viewport"]: r for r in report["results"]}
    assert [by_w[w]["pass"] for w in (1440, 382, 594, 669, 951)] == [True, True, True, False, True]
    assert by_w[669]["overflow"] is True and any("div.box" in w["el"] for w in by_w[669]["wide"])
