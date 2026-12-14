"""Tests for bin/og-card.mjs — the social-card generator + <head> injector.

Covers the four defects fixed in plan 003:
  1. hardcoded macOS-only Chrome path -> OG_CARD_CHROME override + probe
  2. leaked/predictable temp file on screenshot failure -> mkdtempSync + cleanup
  3. silent no-op --inject when no twitter:card tag exists -> honest fallback
  4. no way to test without Chrome -> --no-screenshot

Run from the repo root:
    uv run --with pytest pytest tests/test_og_card.py -v

Node is required; tests skip cleanly if node is unavailable. The screenshot
smoke test additionally skips unless a real Chrome install is present.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")

REAL_CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def _run(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    full_env = None
    if env is not None:
        full_env = dict(os.environ)
        full_env.update(env)
    return subprocess.run(
        [NODE, "bin/og-card.mjs", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        env=full_env,
    )


def _fixture_with_twitter_card(tmp_path: Path) -> Path:
    f = tmp_path / "with-card.html"
    f.write_text(
        '<!doctype html><html lang="en"><head>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="data:,">'
        '<title>Test Artifact</title>'
        '<meta name="description" content="x">'
        '<meta property="og:title" content="x">'
        '<meta property="og:description" content="x">'
        '<meta property="og:type" content="article">'
        '<meta property="og:site_name" content="x">'
        '<meta name="twitter:card" content="summary">'
        '</head><body><p>hi</p></body></html>'
    )
    return f


def _fixture_without_twitter_card(tmp_path: Path) -> Path:
    f = tmp_path / "without-card.html"
    f.write_text(
        '<!doctype html><html lang="en"><head>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="data:,">'
        '<title>Test Artifact</title>'
        '<meta name="description" content="x">'
        '<meta property="og:title" content="x">'
        '<meta property="og:description" content="x">'
        '<meta property="og:type" content="article">'
        '<meta property="og:site_name" content="x">'
        '</head><body><p>hi</p></body></html>'
    )
    return f


def test_inject_adds_tags(tmp_path):
    fixture = _fixture_with_twitter_card(tmp_path)
    r = _run(str(fixture), "--no-screenshot", "--inject")
    assert r.returncode == 0, r.stdout + r.stderr
    html = fixture.read_text()
    # Both tags name the sibling card's own filename (<stem>.og.png), so the
    # preview resolves in the flat tailnet portal dir. report-portal publish
    # rewrites them to og-card.<ext> in the public copy only.
    assert 'property="og:image" content="with-card.og.png"' in html
    assert 'name="twitter:image" content="with-card.og.png"' in html
    assert "og-card.png" not in html
    assert 'name="twitter:card" content="summary_large_image"' in html


def test_inject_without_twitter_card_falls_back(tmp_path):
    fixture = _fixture_without_twitter_card(tmp_path)
    r = _run(str(fixture), "--no-screenshot", "--inject")
    assert r.returncode == 0, r.stdout + r.stderr
    html = fixture.read_text()
    after_title = html.split("</title>", 1)[1]
    assert 'name="twitter:card" content="summary_large_image"' in after_title
    assert 'property="og:image" content="without-card.og.png"' in after_title
    assert 'name="twitter:image" content="without-card.og.png"' in after_title


def test_already_injected_is_a_noop(tmp_path):
    fixture = _fixture_with_twitter_card(tmp_path)
    first = _run(str(fixture), "--no-screenshot", "--inject")
    assert first.returncode == 0, first.stdout + first.stderr
    after_first = fixture.read_text()

    second = _run(str(fixture), "--no-screenshot", "--inject")
    assert second.returncode == 0, second.stdout + second.stderr
    assert "already present" in second.stdout
    after_second = fixture.read_text()
    assert after_first == after_second


def test_stale_relative_card_name_is_repointed(tmp_path):
    fixture = _fixture_with_twitter_card(tmp_path)
    _run(str(fixture), "--no-screenshot", "--inject")
    fixture.write_text(fixture.read_text().replace("with-card.og.png", "og-card.png"))
    r = _run(str(fixture), "--no-screenshot", "--inject")
    assert r.returncode == 0, r.stdout + r.stderr
    html = fixture.read_text()
    assert html.count('content="with-card.og.png"') == 2
    assert "og-card.png" not in html


def test_absolute_card_url_is_kept(tmp_path):
    fixture = _fixture_with_twitter_card(tmp_path)
    _run(str(fixture), "--no-screenshot", "--inject")
    hosted = "https://example.com/card.png"
    fixture.write_text(fixture.read_text().replace("with-card.og.png", hosted))
    r = _run(str(fixture), "--no-screenshot", "--inject")
    assert r.returncode == 0, r.stdout + r.stderr
    assert fixture.read_text().count(f'content="{hosted}"') == 2


def test_missing_browser_fails_cleanly(tmp_path):
    fixture = _fixture_with_twitter_card(tmp_path)
    r = _run(str(fixture), env={"OG_CARD_CHROME": "/nonexistent/browser"})
    assert r.returncode == 1
    assert "og-card" in r.stderr
    assert "at Object." not in r.stderr
    assert "Traceback" not in r.stderr


@pytest.mark.skipif(not REAL_CHROME.exists(), reason="real Chrome not installed")
def test_screenshot_writes_png(tmp_path):
    fixture = _fixture_with_twitter_card(tmp_path)
    r = _run(str(fixture), "--inject")
    assert r.returncode == 0, r.stdout + r.stderr
    png = tmp_path / "with-card.og.png"
    assert png.exists()
    assert png.stat().st_size > 10_000
    # The injected tag names the file that was actually written.
    assert f'property="og:image" content="{png.name}"' in fixture.read_text()
    before = fixture.read_bytes()
    assert _run(str(fixture), "--inject").returncode == 0
    assert before == fixture.read_bytes()
    subprocess.run([NODE, "scripts/lint-artifact.mjs", "--published", "--reference", str(fixture)],
                   cwd=REPO, check=True)


def test_partial_metadata_and_published_lint(tmp_path):
    f = _fixture_with_twitter_card(tmp_path)
    f.write_text(f.read_text().replace("</head>", """<meta content="https://example.org/a.png" property="og:image">
        <meta name="twitter:card" content="summary"></head>"""))
    assert _run(str(f), "--inject", "--no-screenshot").returncode == 0
    assert f.read_text().count('content="https://example.org/a.png"') == 2
    assert f.read_text().count('name="twitter:card"') == 1
    f.write_text(f.read_text().replace("https://example.org/a.png", "missing.png"))

    def lint():
        return subprocess.run([NODE, "scripts/lint-artifact.mjs", "--reference", "--published", str(f)],
                              cwd=REPO, capture_output=True, text=True)

    assert lint().returncode == 1
    (tmp_path / "missing.png").write_bytes(b"synthetic image")
    assert lint().returncode == 1
    import base64
    (tmp_path / "missing.png").write_bytes(base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
    assert lint().returncode == 0
    f.write_text(f.read_text().replace("</head>", '<script id="episode-data" type="application/json">{}</script></head>'))
    assert lint().returncode == 1
