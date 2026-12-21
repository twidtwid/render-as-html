"""Regression checks for the first-render builder and the handoff to editable HTML."""
import base64
import json
import os
import shutil
import struct
from pathlib import Path
import runpy
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build-last30days.py"
SPEC = ROOT / "examples/last30days.spec.json"
build = runpy.run_path(str(SCRIPT))["build"]


@pytest.fixture
def spec():
    return json.loads(SPEC.read_text(encoding="utf-8"))


def render(source, out):
    return subprocess.run([sys.executable, SCRIPT, source, out], capture_output=True, text=True)


def test_example_reproduces_and_edits_survive(tmp_path):
    out = tmp_path / "last30days.html"
    result = render(SPEC, out)
    assert result.returncode == 0, result.stderr
    assert out.read_bytes() == SPEC.with_name(out.name).read_bytes()
    edited = out.read_bytes() + b"<!-- reviewer edit -->"
    out.write_bytes(edited)
    result = render(SPEC, out)
    assert result.returncode == 1 and "already exists" in result.stderr
    assert out.read_bytes() == edited


def test_unusual_text_and_anchors(spec):
    spec["topic"] = "How does </script> work?"
    spec["sources"][0]["unit"] = "</SCRIPT> & votes"
    spec["stories"][0]["id"] = """today's-"news"#2"""
    spec["stories"][0]["html"] = '<p><a href="https://example.org/?a=1&amp;b=2">A &amp; B</a></p>'
    page = build(spec, "review.html")
    assert page.count("</script>") == 2
    assert r"How does \u003c/script> work?" in page
    assert r"\u003c/SCRIPT> & votes" in page
    assert page.count('href="#today%27s-%22news%22%232"') == 2
    assert 'id="today&#x27;s-&quot;news&quot;#2"' in page
    assert "onclick=" not in page
    assert 'href="https://example.org/?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">A &amp; B' in page


@pytest.mark.parametrize("ident", ["", "two words", "evidence", "fb-old", "mobile-toc", "butterfly"])
def test_invalid_story_ids(spec, ident):
    spec["stories"][0]["id"] = ident
    with pytest.raises(ValueError, match="story IDs"):
        build(spec, "test.html")


@pytest.mark.parametrize("field,value", [
    ("html", '<p onclick="bad()">no</p>'),
    ("html", '<a href="javascript&#58;void(0)">no</a>'),
    ("html", '<a href="https://example.org">missing end'),
    ("html", '<img src="https://example.org">'),
    ("scorecard", [{"k": "test", "pitch": "x", "now_html": '<a href="//example.org">no</a>', "status": "gap"}]),
])
def test_only_citation_markup(spec, field, value):
    spec["stories"][0][field] = value
    with pytest.raises(ValueError):
        build(spec, "test.html")


@pytest.mark.parametrize("value", ["data:text/plain,x", "file:///x", "not a URL", "https://", "//site.test"])
def test_bad_link_fails_before_writing(tmp_path, spec, value):
    spec["evidence"][0]["url"] = value
    source, out = tmp_path / "spec.json", tmp_path / "brief.html"
    source.write_text(json.dumps(spec))
    result = render(source, out)
    assert result.returncode == 1 and "HTTP(S)" in result.stderr
    assert "Traceback" not in result.stderr
    assert not out.exists()


def test_no_unescaped_counts(spec):
    spec["total_items"] = "<b>one</b>"
    with pytest.raises(ValueError, match="counts"):
        build(spec, "test.html")


def test_v5_sources_and_aliases(spec):
    engine = ("reddit x youtube podcasts tiktok instagram hackernews bluesky truthsocial polymarket grounding "
              "xiaohongshu github perplexity threads pinterest digg arxiv techmeme news_rss trustpilot amazon "
              "meta_ads jobs linkedin corpus dripstack telegram devto v2ex juejin stocktwits").split()
    module = runpy.run_path(str(SCRIPT))
    assert not set(engine) - set(module["PLATFORMS"])
    assert all(label and glyph for label, glyph in module["PLATFORMS"].values())
    aliases = {"hn": "hackernews", "dev.to": "devto", "bsky": "bluesky", "truth": "truthsocial", "web": "grounding",
               "xhs": "xiaohongshu", "meta": "meta_ads", "meta-ads": "meta_ads", "podcast": "podcasts", "xquik": "x"}
    assert all(module["ALIASES"][k] == v and v in module["PLATFORMS"] for k, v in aliases.items())
    spec["sources"] = [{"id": "hn", "items": 2, "engagement": 5, "unit": "points"}, {"id": "stocktwits", "items": 1}]
    spec["stories"][0]["sources"] = ["HN", "hackernews", "xhs"]
    spec["evidence"][0]["platform"] = "bsky"
    page = build(spec, "brief.html")
    assert spec["stories"][0]["sources"] == ["HN", "hackernews", "xhs"]
    assert 'data-sources="hackernews xiaohongshu"' in page and 'data-filter="hn"' not in page
    assert '<span class="src-tag" data-src="hackernews"><span aria-hidden="true">🟡</span> Hacker News</span>' in page
    assert '<tr data-src="bluesky"><td>🦋 Bluesky</td>' in page and "📈 StockTwits" in page


def test_register_and_uncertainty_badges(spec):
    plain = build({k: v for k, v in spec.items() if k != "register"}, "brief.html")
    assert 'class="register"' not in plain and 'class="flag-row"' not in plain
    spec["register"] = "exec"
    spec["stories"][0]["uncertainty"] = "single-source"
    spec["stories"][1]["uncertainty"] = ["thin-evidence", "single-source"]
    page = build(spec, "brief.html")
    assert '<span class="register" data-register="exec">Audience: Executive</span>' in page
    assert page.count('data-flag="single-source">Single source</span>') == 2
    assert page.count('data-flag="thin-evidence">Thin evidence</span>') == 1
    for field, value in (("register", "boss"), ("uncertainty", "rumor")):
        bad = json.loads(json.dumps(spec))
        if field == "register": bad["register"] = value
        else: bad["stories"][0]["uncertainty"] = value
        with pytest.raises(ValueError, match=field):
            build(bad, "brief.html")


def test_comparison_and_signal_blocks(spec):
    spec["comparison"] = {"entities": ["A <one>", "B"], "rows": [{"dimension": "Best for", "cells": ["Teams", "Solo & small"]}]}
    spec["hiring_signals"] = {"digest": "Board: Example, 12 open roles", "signals": [
        {"title": "Gas supply lead", "html": '<p>A role asks for <a href="https://example.org/job">pipeline experience</a>.</p>'}]}
    spec["patent_signals"] = {"title": "Filings", "signals": [{"title": "Folding display", "html": "<p>One application.</p>"}]}
    page = build(spec, "brief.html")
    assert '<th scope="col">A &lt;one&gt;</th>' in page and '<td data-label="B">Solo &amp; small</td>' in page
    order = [page.index(f'<section class="block" id="{i}"') for i in ("comparison", "hiring-signals", "patent-signals", "patterns")]
    assert order == sorted(order)
    assert page.count('href="#comparison"') == 2 and page.count('href="#hiring-signals"') == 2 and ">Filings</h2>" in page
    assert "Board: Example, 12 open roles" in page and 'href="https://example.org/job" target="_blank"' in page
    spec["hiring_signals"]["signals"] = []
    assert 'id="hiring-signals"' not in build(spec, "brief.html")
    spec["comparison"]["rows"][0]["cells"] = ["only one"]
    with pytest.raises(ValueError, match="one cell per entity"):
        build(spec, "brief.html")
    spec["comparison"] = None
    spec["patent_signals"]["signals"][0]["html"] = "<script>x</script>"
    with pytest.raises(ValueError):
        build(spec, "brief.html")


@pytest.mark.parametrize("ident", ["comparison", "hiring-signals", "patent-signals"])
def test_new_section_ids_are_reserved(spec, ident):
    spec["stories"][0]["id"] = ident
    with pytest.raises(ValueError, match="story IDs"):
        build(spec, "test.html")


def test_shared_theme_replaces_unicode_toggle(spec):
    page = build(spec, "brief.html")
    assert page.index("shared:theme-head:begin") < page.index("<style>") < page.index("shared:theme:begin")
    assert "'render-as-html.theme'" in page and "'l30-theme'" in page
    assert not any(glyph in page for glyph in "◐☀☾")
    assert "@media (prefers-reduced-motion: reduce)" in page and "@media print" in page and ":focus-visible" in page


SLIDES = json.loads((ROOT / "tests/fixtures/deck-review.json").read_text())["slides"]
JPEG, PNG = SLIDES[1]["image"], SLIDES[2]["image"]
SIZES = "382x580,594x368,669x867,951x585,1440x900"
CHROME = (os.getenv("PHONE_CHECK_CHROME") or shutil.which("google-chrome")
          or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
browser = pytest.mark.skipif(not Path(CHROME).is_file(), reason="Chrome required")


@pytest.mark.parametrize("key,image", [("hero_image", PNG), ("heroImage", JPEG)])
def test_hero_and_generic_filter(spec, key, image):
    assert '<figure class="hero-illo">' not in build(spec, "brief.html")
    spec[key] = image
    spec.update(heroAlt='"<alt>', heroCaption="<b>Caption & credit</b>")
    page = build(spec, "brief.html")
    assert page.index('<main id="main">') < page.index('<figure class="hero-illo">') < page.index("<header>")
    assert f'src="{image}"' in page and 'alt="&quot;&lt;alt&gt;"' in page
    assert "<figcaption>&lt;b&gt;Caption &amp; credit&lt;/b&gt;</figcaption>" in page
    assert 'placeholder="Filter by source, voice, or keyword…"' in page
    assert "patent, spa" not in page


def raster(prefix, raw):
    return "data:image/" + prefix + ";base64," + base64.b64encode(raw).decode()


@pytest.mark.parametrize("bad", [
    None, "", 42, "https://example.org/art.jpg", "cover.png", "data:image/svg+xml;base64,PHN2Zy8+",
    JPEG.replace("jpeg", "png"), PNG.replace("png", "jpeg"), PNG + "=", JPEG + "\n",
    raster("png", b"\x89PNG\r\n\x1a\n" + b"broken" * 8),
    raster("jpeg", b"\xff\xd8\xff" + b"broken" * 8 + b"\xff\xd9"),
    raster("png", base64.b64decode(PNG.split(",")[1])[:-12]),
    raster("jpeg", base64.b64decode(JPEG.split(",")[1])[:-2]),
    raster("png", base64.b64decode(PNG.split(",")[1])[:-1] + b"\0"),
])
def test_invalid_hero_never_writes(tmp_path, spec, bad):
    src, out = tmp_path / "input.json", tmp_path / "output.html"
    src.write_text(json.dumps(dict(spec, heroImage=bad)))
    result = render(src, out)
    assert result.returncode and "hero" in result.stderr and not out.exists()


@pytest.mark.parametrize("ident", ["t-more", "rail-right", "rail-toggle"])
def test_control_ids_reserved(spec, ident):
    spec["stories"][0]["id"] = ident
    with pytest.raises(ValueError, match="story IDs"):
        build(spec, "brief.html")


@browser
@pytest.mark.parametrize("pipe", [False, True])
def test_dispatch_one_browser_and_final_name(tmp_path, spec, pipe):
    page = tmp_path / "research-roundup.html"
    data = json.dumps(dict(spec, heroImage=JPEG, heroCaption="Print study"))
    source = tmp_path / "source.json"
    source.write_text(data)
    starts = tmp_path / "starts"
    shim = tmp_path / "chrome"
    shim.write_text('#!/bin/sh\necho launch >> "$LOG"\nexec "$REAL" "$@"\n')
    shim.chmod(0o755)
    env = dict(os.environ, LOG=str(starts), REAL=CHROME, PHONE_CHECK_CHROME=str(shim), OG_CARD_CHROME=str(shim))
    cmd = ["node", "scripts/build-artifact.mjs", "--shape", "last30days", "--validate", "--inject-og",
           "--sizes", SIZES, "--longform", "--published",
           "-" if pipe else source, page]
    result = subprocess.run(cmd, input=data if pipe else None, cwd=ROOT, env=env, text=True,
                            capture_output=True, timeout=90)
    assert not result.returncode, result.stdout + result.stderr
    assert all("viewport " + size in result.stdout for size in SIZES.split(","))
    assert starts.read_text().splitlines() == ["launch"]
    assert "OG + validation" in result.stdout
    html = page.read_text()
    assert 'const ARTIFACT_PATH = "research-roundup.html";' in html
    assert "sensitivity override" not in result.stdout
    assert JPEG in html and html.count('content="research-roundup.og.png"') == 2
    assert struct.unpack(">II", page.with_suffix(".og.png").read_bytes()[16:24]) == (1200, 630)
    assert subprocess.run(cmd, input=data if pipe else None, cwd=ROOT, text=True, capture_output=True).returncode
    assert page.read_text() == html


@browser
def test_evidence_and_rail_in_chrome(tmp_path, spec):
    page = tmp_path / "brief.html"
    spec.update(hero_image=PNG, heroAlt="Two colors", heroCaption="Proof")
    for i, row in enumerate(spec["evidence"]):
        row["text"] = f"Sample item {i}"
    page.write_text(build(spec, page.name))
    short = tmp_path / "short.html"
    short.write_text(build(dict(spec, evidence=spec["evidence"][:6]), short.name))
    subprocess.run(["uv", "run", "--script", "tests/last30days_browser.py", CHROME, page, short, SIZES],
                   cwd=ROOT, check=True, timeout=100)

def test_conflicting_hero_aliases_and_bad_metadata(spec):
    for other in ({"hero_image": PNG}, {"heroAlt": 0}, {"heroCaption": []}):
        with pytest.raises(ValueError, match="hero"):
            build(dict(spec, heroImage=JPEG, **other), "brief.html")


def test_dispatch_bad_image_and_linked_input(tmp_path, spec):
    out = tmp_path / "brief.html"
    cmd = ["node", "scripts/build-artifact.mjs", "--shape", "last30days"]
    data = json.dumps(dict(spec, hero_image="https://example.org/art.png"))
    result = subprocess.run([*cmd, "-", out], cwd=ROOT, text=True, input=data, capture_output=True)
    assert result.returncode and "hero" in result.stderr and not out.exists()
    link = tmp_path / "linked.json"
    link.symlink_to(SPEC)
    result = subprocess.run([*cmd, link, out], cwd=ROOT, text=True, capture_output=True)
    assert result.returncode and not out.exists()
