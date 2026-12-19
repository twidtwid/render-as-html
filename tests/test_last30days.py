"""Regression checks for the first-render builder and the handoff to editable HTML."""
import json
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
