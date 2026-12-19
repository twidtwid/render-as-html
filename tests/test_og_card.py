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
    assert "og-card-source" not in f.read_text()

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


def _build_card_html(html: str, theme: str = "light") -> str:
    script = (
        "import { buildCardHtml } from './bin/og-card.mjs';\n"
        "const chunks = [];\n"
        "for await (const c of process.stdin) chunks.push(c);\n"
        "const html = Buffer.concat(chunks).toString('utf8');\n"
        "process.stdout.write(buildCardHtml(html, { theme: process.argv[1] }));\n"
    )
    r = subprocess.run(
        [NODE, "--input-type=module", "-e", script, theme],
        input=html,
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    )
    return r.stdout


def test_build_card_html_podcast_illo_and_rejects_unsafe_art():
    fake_jpg = "data:image/jpeg;base64," + ("A" * 5000)
    payload = (
        '{"episode":{"short_title":"Brain Health Deep Dive","podcast_title":"Science Pod",'
        '"guests":["Dr. Jane Doe"],"hosts":["Host Name"],"duration_seconds":4920,'
        '"published_at":"2026-12-17"},'
        f'"illo":{{"src":"{fake_jpg}","caption":"Clean the air and sleep well.","credit":"illo · riso"}}}}'
    )
    doc = (
        '<!doctype html><html lang="en"><head>'
        '<title>Fallback Title</title>'
        '<meta property="og:title" content="Brain Health Deep Dive">'
        '<meta property="og:description" content="Tactical interventions for longevity.">'
        '<meta property="og:site_name" content="Science Pod">'
        '</head><body>'
        f'<script id="episode-data" type="application/json">{payload}</script>'
        '</body></html>'
    )
    card = _build_card_html(doc)
    assert "Podcast Briefing" in card
    assert "1h 22m" in card
    assert "2026-12-17" in card
    assert "with Dr. Jane Doe" in card
    assert f'src="{fake_jpg}"' in card
    assert "Clean the air and sleep well." in card
    assert "art-credit" not in card
    assert "https://" not in card and "http://" not in card

    # SVG and remote URLs must NEVER be embedded in card artwork.
    svg_doc = doc.replace(fake_jpg, "data:image/svg+xml;base64," + ("B" * 5000))
    assert "data:image/svg+xml" not in _build_card_html(svg_doc)
    remote_doc = doc.replace(fake_jpg, "https://evil.example/art.png")
    assert "https://evil.example" not in _build_card_html(remote_doc)


def test_podcast_card_title_is_the_clean_episode_title():
    """The eyebrow names the show, so the card title must not repeat it."""
    import re

    def title_of(doc):
        return re.search(r"<h1>(.*?)</h1>", _build_card_html(doc), re.S)[1]

    def page(episode):
        return (
            '<!doctype html><html lang="en" data-shape="podcast"><head>'
            '<title>Deep Work, Rebuilt — Science Pod</title>'
            '<meta property="og:title" content="Deep Work, Rebuilt — Science Pod">'
            '<meta property="og:site_name" content="Science Pod">'
            '</head><body>'
            f'<script id="episode-data" type="application/json">{{"episode":{episode}}}</script>'
            '</body></html>'
        )

    # short_title wins over the og:title that carries the show name.
    assert title_of(page('{"short_title":"Deep Work, Rebuilt","title":"Long form","podcast_title":"Science Pod"}')) == "Deep Work, Rebuilt"
    # Without short_title, the " — <podcast_title>" suffix is cut from the title.
    assert title_of(page('{"title":"Deep Work, Rebuilt — Science Pod","podcast_title":"Science Pod"}')) == "Deep Work, Rebuilt"
    # A dash inside the title that is not the show suffix stays.
    assert title_of(page('{"title":"Deep Work — Rebuilt","podcast_title":"Science Pod"}')) == "Deep Work — Rebuilt"
    # The gallery example has no data island: the show name comes from its kicker.
    example = _build_card_html((REPO / "examples/podcast.html").read_text())
    assert re.search(r"<h1>(.*?)</h1>", example, re.S)[1] == "The instrument you keep"
    assert "Ada Linn (host)" in example and "2026-05-24" in example


def test_card_artwork_is_contained_not_cropped():
    """16:9 and 1:1 hero art must keep its left and right edges in the frame."""
    import re
    fake_jpg = "data:image/jpeg;base64," + ("A" * 5000)
    doc = (
        '<!doctype html><html lang="en"><head><title>Art</title></head><body>'
        f'<script id="episode-data" type="application/json">{{"episode":{{"title":"Art"}},"illo":{{"src":"{fake_jpg}"}}}}</script>'
        '</body></html>'
    )
    for theme, ground in (("light", "#fffdf9"), ("dark", "#26221c")):
        card = _build_card_html(doc, theme)
        img_rule = re.search(r"\.art-img-wrap img\{(.*?)\}", card, re.S)[1]
        assert "object-fit:contain" in img_rule and "cover" not in img_rule
        wrap_rule = re.search(r"\.art-img-wrap\{(.*?)\}", card, re.S)[1]
        assert f"background:{ground}" in wrap_rule, theme  # the paper-card ground


def test_build_card_html_shapes_extract_real_signals():
    pod_card = _build_card_html((REPO / "examples/podcast.html").read_text())
    assert "Key Takeaways" in pod_card
    assert "Files of Record" in pod_card
    assert "47 min" in pod_card

    l30_card = _build_card_html((REPO / "examples/last30days.html").read_text())
    assert "Source Signal" in l30_card
    assert "31 items" in l30_card
    assert "Nov 14 to Dec 14, 2026" in l30_card
    assert "Polymarket" in l30_card

    doc_card = _build_card_html((REPO / "examples/document.html").read_text())
    assert "Inside" in doc_card
    assert "6 sections" in doc_card

    dash_card = _build_card_html((REPO / "examples/dashboard.html").read_text())
    assert "Dashboard" in dash_card
    assert "ui-sans-serif" in dash_card

    dark_card = _build_card_html((REPO / "examples/document.html").read_text(), theme="dark")
    assert "#1a1815" in dark_card


def test_theme_flag_validation_never_runs_chrome(tmp_path):
    fixture = _fixture_with_twitter_card(tmp_path)
    bad = _run(str(fixture), "--theme", "sepia", env={"OG_CARD_CHROME": "/nonexistent/browser"})
    assert bad.returncode == 2
    assert "usage" in bad.stderr.lower()
    good = _run(str(fixture), "--theme", "dark", "--no-screenshot", "--inject")
    assert good.returncode == 0, good.stderr


def test_source_stamp_tracks_injected_html_without_self_reference(tmp_path):
    import hashlib
    import re

    page = _fixture_with_twitter_card(tmp_path)
    page.write_text(page.read_text().replace("</head>", "<meta content='old' name='og-card-source'></head>"))
    browser = _capture(tmp_path, "fs.writeFileSync(out, png);")
    stamp = re.compile(rb'<meta name="og-card-source" content="sha256:([0-9a-f]{64})">')
    for word in ("first", "second"):
        page.write_text(page.read_text().replace("</body>", word + "</body>"))
        assert _run(str(page), "--inject", env={"OG_CARD_CHROME": browser}).returncode == 0
        html = page.read_bytes()
        assert html.count(b"og-card-source") == 1
        assert stamp.findall(html) == [hashlib.sha256(stamp.sub(b"", html)).hexdigest().encode()]
        assert _run(str(page), "--inject", env={"OG_CARD_CHROME": browser}).returncode == 0
        assert page.read_bytes() == html
    # --no-screenshot never asserts card freshness and strips any stale stamp.
    assert _run(str(page), "--inject", "--no-screenshot").returncode == 0
    assert b"og-card-source" not in page.read_bytes()


def _capture(tmp_path, script):
    browser = tmp_path / "capture"
    browser.write_text("""#!/usr/bin/env node
const fs = require('node:fs');
const out = process.argv.find(a => a.startsWith('--screenshot=')).slice(13);
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64');
""" + script)
    browser.chmod(0o700)
    return str(browser)


@pytest.mark.parametrize("bad", ["png.subarray(0, 8)", "png.subarray(0, -1)", "png.fill(0, 12, 16)",
                                 "png.fill(255, 33, 37)", "(png[29] ^= 1, png)"])
def test_bad_capture_does_not_replace_prior(tmp_path, bad):
    page = _fixture_with_twitter_card(tmp_path)
    prior = tmp_path / "with-card.og.png"
    prior.write_bytes(b"old image")
    source = page.read_bytes()
    browser = _capture(tmp_path, f"fs.writeFileSync(out, {bad});")
    r = _run(str(page), "--inject", env={"OG_CARD_CHROME": browser})
    assert r.returncode != 0
    assert prior.read_bytes() == b"old image"
    assert page.read_bytes() == source


def test_inject_rechecks_source_even_when_tags_unchanged(tmp_path):
    page = _fixture_with_twitter_card(tmp_path)
    assert _run(str(page), "--inject", "--no-screenshot").returncode == 0
    browser = _capture(tmp_path, "fs.appendFileSync(process.env.SOURCE, 'edited');fs.writeFileSync(out, png);")
    r = _run(str(page), "--inject", env={"OG_CARD_CHROME": browser, "SOURCE": str(page)})
    assert r.returncode != 0 and "changed" in r.stderr.lower()
    assert page.read_text().endswith("edited")
    assert not (tmp_path / "with-card.og.png").exists()
