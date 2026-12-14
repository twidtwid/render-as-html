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
