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


def test_figcaption_preferred_over_img_alt_and_budgets():
    import re
    fake_jpg = "data:image/jpeg;base64," + ("A" * 5000)
    alt_text = "Long accessible alt description of a sunlit desk and jar of powder for screen readers only."
    fig_caption = "Five grams for muscle saturation, or higher doses under stress."
    doc_with_fig = (
        '<!doctype html><html lang="en" data-shape="last30days"><head>'
        '<title>Brief</title>'
        '<meta property="og:title" content="Brief">'
        '<meta property="og:description" content="' + ("word " * 50).strip() + '">'
        '</head><body>'
        f'<figure class="hero-illo"><img src="{fake_jpg}" alt="{alt_text}"><figcaption>{fig_caption}</figcaption></figure>'
        '</body></html>'
    )
    card = _build_card_html(doc_with_fig)
    cap = re.search(r'<div class="art-cap-text">(.*?)</div>', card, re.S)[1]
    assert cap == fig_caption
    assert "screen readers only" not in card
    desc = re.search(r'<p class="desc">(.*?)</p>', card, re.S)[1]
    assert len(desc) <= 145

    # Without <figcaption>, falls back cleanly to alt text capped at <=96 chars.
    doc_no_fig = doc_with_fig.replace(f"<figcaption>{fig_caption}</figcaption>", "")
    card_fallback = _build_card_html(doc_no_fig)
    cap_fallback = re.search(r'<div class="art-cap-text">(.*?)</div>', card_fallback, re.S)[1]
    assert cap_fallback.startswith("Long accessible alt")
    assert len(cap_fallback) <= 96


@pytest.mark.skipif(not REAL_CHROME.exists(), reason="real Chrome not installed")
def test_long_title_auto_fits_without_vertical_overflow_or_descender_clip():
    """A 3-line title with descenders + long description must fit inside the 1200x630 card with 0 vertical overflow."""
    import json as _json

    fake_jpg = "data:image/jpeg;base64," + ("A" * 5000)
    long_title = "Creatine’s New Story: From 5g Gym Staple to High-Dose Brain Fuel"
    long_desc = (
        "Across 30 days of YouTube, TikTok, Reddit, podcasts, and X, the conversation shifted "
        "from gym strength to sleep-deprived cognition, healthy aging, and dosing."
    )
    doc = (
        '<!doctype html><html lang="en" data-shape="last30days"><head>'
        f'<title>{long_title}</title>'
        f'<meta property="og:title" content="{long_title}">'
        f'<meta property="og:description" content="{long_desc}">'
        '<meta property="og:site_name" content="last30days brief">'
        '</head><body>'
        f'<figure class="hero-illo"><img src="{fake_jpg}" alt="alt"><figcaption>Balanced caption.</figcaption></figure>'
        '</body></html>'
    )
    card_html = _build_card_html(doc)
    probe = """
        import http from 'node:http';
        import os from 'node:os';
        import fs from 'node:fs';
        import path from 'node:path';
        import { once } from 'node:events';
        import { spawn } from 'node:child_process';
        import { findChrome, killGroup } from './scripts/phone-check.mjs';

        const chunks = [];
        for await (const c of process.stdin) chunks.push(c);
        const card = Buffer.concat(chunks).toString('utf8');
        const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'og-fit-'));
        const server = http.createServer((req, res) => {
          res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
          res.end(card);
        });
        server.listen(0, '127.0.0.1');
        await once(server, 'listening');
        const url = 'http://127.0.0.1:' + server.address().port + '/';
        const child = spawn(findChrome(), ['--headless=new', '--disable-gpu', '--no-first-run',
          '--remote-debugging-pipe', '--user-data-dir=' + path.join(profile, 'p'), 'about:blank'],
          { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'], detached: true });
        async function* msgs(s) {
          let buf = '';
          for await (const ch of s.setEncoding('utf8')) {
            const parts = ch.split('\\0'); buf += parts.shift();
            if (parts.length) { yield JSON.parse(buf); buf = parts.pop(); for (const p of parts) yield JSON.parse(p); }
          }
        }
        const it = msgs(child.stdio[4]); const q = []; let id = 0, sid;
        const recv = async fn => { const i = q.findIndex(fn); if (i !== -1) return q.splice(i, 1)[0];
          for (;;) { const { value } = await it.next(); if (fn(value)) return value; if (value?.method) q.push(value); } };
        const send = async (m, p = {}) => { const req = { id: ++id, method: m, params: p, sessionId: sid };
          child.stdio[3].write(JSON.stringify(req) + '\\0'); const r = await recv(x => x.id === req.id); return r.result; };
        try {
          const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
          ({ sessionId: sid } = await send('Target.attachToTarget', { targetId, flatten: true }));
          await send('Emulation.setDeviceMetricsOverride', { width: 1200, height: 630, deviceScaleFactor: 1, mobile: false });
          await send('Page.enable');
          await send('Page.navigate', { url });
          await recv(m => m.sessionId === sid && m.method === 'Page.loadEventFired');
          const { result } = await send('Runtime.evaluate', {
            expression: `(() => {
              const h1 = document.querySelector('h1');
              const desc = document.querySelector('.desc');
              const cs = getComputedStyle(h1);
              return {
                h1Overflow: h1.scrollHeight - h1.clientHeight,
                descOverflow: desc.scrollHeight - desc.clientHeight,
                h1FontSize: parseFloat(cs.fontSize),
                h1LineRatio: parseFloat(cs.lineHeight) / parseFloat(cs.fontSize),
                h1PadBottom: parseFloat(cs.paddingBottom),
              };
            })()`,
            returnByValue: true,
          });
          console.log(JSON.stringify(result.value));
        } finally {
          server.close(); server.closeAllConnections();
          killGroup(child, 'SIGKILL');
          fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
        }
    """
    r = subprocess.run([NODE, "--input-type=module", "-e", probe], input=card_html,
                       cwd=REPO, capture_output=True, text=True, check=True, timeout=30)
    metrics = _json.loads(r.stdout)
    assert metrics["h1Overflow"] <= 1, metrics
    assert metrics["descOverflow"] <= 1, metrics
    assert metrics["h1LineRatio"] >= 1.12, metrics
    assert metrics["h1PadBottom"] > 0, metrics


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
