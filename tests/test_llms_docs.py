"""Contract tests for the 'For agents / For LLMs' documentation surfaces.

Verifies llms.txt (llmstxt.org spec), llms-full.txt (single-fetch bundle),
AGENTS.md (contributor guide), HTML <link rel="alternate|describedby"> discovery
tags, and make-sync drift enforcement.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SITE = "https://twidtwid.github.io/render-as-html/"
NODE = shutil.which("node")


def _approx_tokens(text: str) -> int:
    return len(text) // 4


def test_llms_txt_follows_spec_and_covers_all_contracts():
    llms = (REPO / "llms.txt").read_text("utf-8")
    lines = llms.splitlines()
    assert lines[0] == "# render-as-html"
    assert any(line.startswith("> ") for line in lines[:5]), "llms.txt needs a top blockquote summary"
    assert "## Core Entry Points" in llms
    assert "## Machine-Readable Contracts" in llms
    assert "## Optional" in llms
    assert _approx_tokens(llms) < 8000, "llms.txt should stay lightweight (<8k tokens)"

    shapes = json.loads((REPO / "contracts/shapes.json").read_text("utf-8"))["shapes"]
    primitives = json.loads((REPO / "contracts/primitives.json").read_text("utf-8"))["primitives"]
    for s in shapes:
        assert f"[{s['id']}]({SITE}{s['example']})" in llms, f"missing shape {s['id']} in llms.txt"
        if s.get("reference"):
            assert f"({SITE}{s['reference']})" in llms, f"missing shape ref {s['reference']} in llms.txt"
    for p in primitives:
        assert f"[{p['id']}]({SITE}{p['reference']})" in llms, f"missing primitive {p['id']} in llms.txt"
        assert f"({SITE}{p['example']})" in llms, f"missing primitive example {p['example']} in llms.txt"

    # Every site link in llms.txt must map to an existing file in the repo.
    urls = re.findall(r"https://twidtwid\.github\.io/render-as-html/([^\s)\]]+)", llms)
    assert urls, "expected hosted repo URLs in llms.txt"
    missing = [rel for rel in urls if not (REPO / rel).is_file()]
    assert not missing, f"broken llms.txt links: {missing}"


def test_pages_serves_frontmatter_markdown_verbatim():
    # Jekyll converts SKILL.md and DESIGN.md to HTML, breaking their llms.txt URLs.
    assert (REPO / ".nojekyll").is_file(), "GitHub Pages must publish the raw Markdown files"


def test_llms_full_txt_bundles_canonical_markdown_sources():
    full = (REPO / "llms-full.txt").read_text("utf-8")
    assert full.startswith("# render-as-html — Full Documentation Bundle")
    shapes = json.loads((REPO / "contracts/shapes.json").read_text("utf-8"))["shapes"]
    primitives = json.loads((REPO / "contracts/primitives.json").read_text("utf-8"))["primitives"]
    expected = [
        "SKILL.md",
        "DESIGN.md",
        "AGENTS.md",
        "references/design.md",
        "references/edit-recipes.md",
        *[s["reference"] for s in shapes if s.get("reference")],
        *[p["reference"] for p in primitives],
    ]
    for rel in expected:
        assert f"<!-- source: {rel} -->" in full, f"missing {rel} in llms-full.txt"


def test_agents_md_is_concise_and_grounded():
    agents = (REPO / "AGENTS.md").read_text("utf-8")
    assert agents.startswith("# AGENTS.md")
    assert _approx_tokens(agents) < 2000, "AGENTS.md should stay concise (<2k tokens)"
    for required in ("SKILL.md", "make sync", "make check", "contracts/shapes.json", "docs/state-machines.md"):
        assert required in agents


def test_html_pages_advertise_llm_discovery_links():
    index_html = (REPO / "index.html").read_text("utf-8")
    assert '<link rel="alternate" type="text/markdown" href="llms.txt"' in index_html
    assert '<link rel="alternate" type="text/markdown" href="SKILL.md"' in index_html
    assert '<link rel="describedby" href="llms.txt">' in index_html
    assert 'id="for-agents"' in index_html

    for rel in ("examples/index.html", "examples/primitives.html"):
        html = (REPO / rel).read_text("utf-8")
        assert '<link rel="describedby" href="../llms.txt">' in html, f"{rel} missing describedby link"


@pytest.mark.skipif(NODE is None, reason="node not available")
def test_llms_files_pass_sensitivity_guard():
    script = """
import fs from 'node:fs';
import { sensitive } from './scripts/lib/publication.mjs';
const strict = sensitive(fs.readFileSync('llms.txt', 'utf8'));
if (strict) { console.error('llms.txt: ' + strict); process.exit(1); }
// llms-full.txt and AGENTS.md intentionally document ~/Reports and file:// URLs,
// so allow 'local path' while strictly blocking credentials and private networks.
const docAllow = new Set(['local path']);
for (const file of ['llms-full.txt', 'AGENTS.md']) {
  const hit = sensitive(fs.readFileSync(file, 'utf8'), docAllow);
  if (hit) { console.error(file + ': ' + hit); process.exit(1); }
}
"""
    res = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=REPO, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
