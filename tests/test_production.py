"""Production entry points, public companions and update identities."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="node unavailable")


def run(tool, *args):
    return subprocess.run([NODE, f"scripts/{tool}.mjs", *args], cwd=ROOT, capture_output=True, text=True)


@pytest.mark.parametrize("name,key,first,second", [
    ("triage-board", "data-id", "flatten-linter", "darkmode-aa"),
    ("editorial", "data-claim-id", "pdf", "disclosure"),
    ("checklist", "data-id", "1", "2"),
    ("last30days", "data-id", "watch-1", "watch-2"),
])
def test_feedback_identities(tmp_path, name, key, first, second):
    prior = ROOT / "examples" / f"{name}.html"
    candidate = tmp_path / prior.name
    for replacement in [second, "renamed", ""]:
        candidate.write_text(prior.read_text().replace(f'{key}="{first}"', f'{key}="{replacement}"', 1))
        result = run("lint-artifact", "--against", prior, candidate)
        assert result.returncode == 1 and "dropped feedback id" in result.stdout
        allowed = run("lint-artifact", "--against", prior, "--allow-dropped-id", first, candidate)
        assert allowed.returncode == (0 if replacement == "renamed" else 1), allowed.stdout


def test_document_build_and_update(tmp_path):
    src = tmp_path / "input.json"
    page = tmp_path / "pilot.html"
    spec = json.loads((ROOT / "tests/fixtures/document.json").read_text())
    spec["sections"][0]["title"] = '</script><img src="x">'
    src.write_text(json.dumps(spec))
    assert run("build-document", src, page).returncode == 0
    original = page.read_text()
    assert "&lt;/script&gt;&lt;img" in original and "Cost calculator" not in original
    assert "pilot.html" in original and "document.html" not in original
    assert run("lint-artifact", page).returncode == 0
    assert run("build-document", src, page).returncode != 0
    assert page.read_text() == original
    spec["sections"][1]["id"] = spec["sections"][0]["id"]
    src.write_text(json.dumps(spec))
    assert run("build-document", src, tmp_path / "other.html").returncode != 0
    assert not (tmp_path / "other.html").exists()
    result = run("validate", "--against", page, page)
    assert result.returncode == 1 and "distinct prior copy" in result.stdout
    page.write_text(original.replace("<script>", "<script>return;"))
    result = run("validate", page)
    assert result.returncode == 1 and "syntax error" in result.stdout


def test_public_podcast_links_and_payload(tmp_path):
    subprocess.run([sys.executable, "bin/render-podcast", "tests/fixtures/episode.package.json",
                    "--public", "-o", tmp_path], cwd=ROOT, check=True)
    briefing = tmp_path / "podcast-at-a-glance.html"
    transcript = tmp_path / "annotated-transcript.html"
    card = ('<meta property="og:image" content="https://example.org/card.png">'
            '<meta name="twitter:image" content="https://example.org/card.png">')
    for page in [briefing, transcript]:
        page.write_text(page.read_text().replace("</head>", card + "</head>")
                        .replace('content="summary"', 'content="summary_large_image"'))
    def lint():
        return run("lint-artifact", "--published", briefing)
    assert lint().returncode == 0, lint().stdout
    original = briefing.read_text()
    for old, new in [('href="annotated-transcript.html"', 'href="missing.html"'),
                     ('href="annotated-transcript.html#', 'href="annotated-transcript.html#bad-'),
                     ('data-scope="public-v1"', '')]:
        briefing.write_text(original.replace(old, new))
        assert lint().returncode == 1, old
    briefing.write_text(original)
    previous = transcript.read_text()
    transcript.write_text(previous.replace('href="#ch-thesis"', 'href="#missing"'))
    assert lint().returncode == 1
    transcript.write_text(previous)
    for page in [briefing, transcript]:
        page.write_text(page.read_text().replace('data-scope="public-v1">{',
                                                'data-scope="public-v1">{"private":1,'))
    assert lint().returncode == 1
