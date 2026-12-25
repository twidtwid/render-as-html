"""Cold-start CLI, hero attachment, build provenance, and browser layout tests.

Every CLI invocation runs with cwd set to an empty temporary directory outside
the repository to prove render-as-html never assumes cwd == skill directory.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "render-as-html"
NODE = shutil.which("node")
CHROME = (
    os.getenv("PHONE_CHECK_CHROME")
    or shutil.which("google-chrome")
    or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)
pytestmark = pytest.mark.skipif(not NODE, reason="Node required")
browser = pytest.mark.skipif(not Path(CHROME).is_file(), reason="Chrome required")

# Valid minimal 1x1 PNG (warm terracotta pixel).
TINY_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg=="
)

ALL_JSON_SHAPES = (
    "editorial",
    "document",
    "dashboard",
    "comparison",
    "timeline",
    "runbook",
    "triage-board",
    "developer",
    "execution-log",
    "network-map",
    "calculator",
    "itinerary",
    "deck-review",
    "visual-compare",
    "last30days",
)


def run_cli(*args: str, cwd: Path, stdin: str | None = None, ok: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        [str(CLI), *args],
        cwd=cwd,
        input=stdin,
        text=True,
        capture_output=True,
        timeout=90,
    )
    assert (proc.returncode == 0) == ok, f"rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc


@pytest.mark.parametrize("intent,expected_shape", [
    ("security assessment with findings and recommendations", "editorial"),
    ("internal site audit and executive briefing", "editorial"),
    ("reference architecture plan and rollout checklist", "document"),
    ("vendor comparison matrix", "comparison"),
    ("pull request code review diff", "developer"),
    ("tabular service inventory dashboard", "dashboard"),
    ("sequential production cutover runbook", "runbook"),
])
def test_cold_start_plan_from_empty_cwd(tmp_path: Path, intent: str, expected_shape: str):
    res = run_cli("plan", "--intent", intent, "--json", cwd=tmp_path)
    plan = json.loads(res.stdout)
    assert plan["shape"] == expected_shape
    assert plan["rationale"]
    assert plan["heroRule"]
    assert plan["interactions"]
    assert f"--shape {expected_shape}" in plan["command"]
    assert isinstance(plan["spec"], dict)

    # Alias `route` returns the exact same shape.
    alias = run_cli("route", "--intent", intent, "--json", cwd=tmp_path)
    assert json.loads(alias.stdout)["shape"] == expected_shape


def test_unknown_shape_suggests_routed_shape_from_empty_cwd(tmp_path: Path):
    spec = tmp_path / "spec.json"
    spec.write_text("{}")
    res = run_cli("build", "--shape", "assessment", "--spec", "spec.json", "--out", "out.html", cwd=tmp_path, ok=False)
    assert "editorial" in res.stderr
    assert not (tmp_path / "out.html").exists()


@pytest.mark.parametrize("shape", ALL_JSON_SHAPES)
def test_schema_builds_and_lints_from_empty_cwd(tmp_path: Path, shape: str):
    schema_res = run_cli("schema", shape, cwd=tmp_path)
    spec_text = schema_res.stdout
    json.loads(spec_text)  # valid JSON

    out = tmp_path / f"{shape}.html"
    run_cli("build", "--shape", shape, "--spec", "-", "--out", out.name, cwd=tmp_path, stdin=spec_text)
    html = out.read_text("utf-8")
    assert f'data-shape="{shape}"' in html
    assert 'data-builder="render-as-html"' in html
    assert 'data-builder-version="' in html

    # Builder output passes lint-artifact WITHOUT --custom.
    lint = subprocess.run(
        [NODE, str(ROOT / "scripts/lint-artifact.mjs"), str(out)],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert lint.returncode == 0, lint.stdout + lint.stderr


def test_editorial_internal_report_and_document_native_hero_from_empty_cwd(tmp_path: Path):
    hero = tmp_path / "hero.png"
    hero.write_bytes(TINY_PNG_BYTES)

    # 1. Editorial internal assessment (NO publication, author, or sourceUrl) + --hero + --hero-caption
    ed_spec = json.loads(run_cli("schema", "editorial", cwd=tmp_path).stdout)
    for k in ("publication", "author", "sourceUrl"):
        ed_spec.pop(k, None)
    (tmp_path / "ed.json").write_text(json.dumps(ed_spec))
    run_cli(
        "build",
        "--shape", "editorial",
        "--spec", "ed.json",
        "--out", "assessment.html",
        "--hero", "hero.png",
        "--hero-alt", "Assessment overview diagram",
        "--hero-caption", "Figure 1: Key risk areas across the stack.",
        cwd=tmp_path,
    )
    ed_html = (tmp_path / "assessment.html").read_text("utf-8")
    assert 'data-builder="render-as-html"' in ed_html
    assert "data:image/png;base64," in ed_html
    assert "Read original" not in ed_html
    assert "<figcaption>Figure 1: Key risk areas across the stack.</figcaption>" in ed_html

    # 2. Document with native --hero (hero renders BELOW .doc-header / #theme-toggle!)
    doc_spec = json.loads(run_cli("schema", "document", cwd=tmp_path).stdout)
    (tmp_path / "doc.json").write_text(json.dumps(doc_spec))
    run_cli(
        "build",
        "--shape", "document",
        "--spec", "doc.json",
        "--out", "plan.html",
        "--hero", "hero.png",
        "--hero-alt", "Architecture rollout illustration",
        "--hero-caption", "Rollout sequence overview.",
        cwd=tmp_path,
    )
    doc_html = (tmp_path / "plan.html").read_text("utf-8")
    assert 'data-builder="render-as-html"' in doc_html
    assert "data:image/png;base64," in doc_html
    assert "<figcaption>Rollout sequence overview.</figcaption>" in doc_html
    assert doc_html.index('id="theme-toggle"') < doc_html.index('class="doc-hero"')

    # 3. Comparison with native --hero
    cmp_spec = json.loads(run_cli("schema", "comparison", cwd=tmp_path).stdout)
    (tmp_path / "cmp.json").write_text(json.dumps(cmp_spec))
    run_cli("build", "--shape", "comparison", "--spec", "cmp.json", "--out", "cmp.html", "--hero", "hero.png", cwd=tmp_path)
    assert "data:image/png;base64," in (tmp_path / "cmp.html").read_text("utf-8")


def test_provenance_and_token_gates_reject_cargo_cult_html(tmp_path: Path):
    # Hand-coded HTML claiming data-shape="document" WITH #theme-toggle AND warm-paper tokens,
    # but WITHOUT data-builder="render-as-html": MUST FAIL without --custom, PASS with --custom.
    hand_coded = tmp_path / "hand.html"
    hand_coded.write_text(
        '<!doctype html><html lang="en" data-shape="document"><head>'
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<link rel="icon" href="data:,"><title>Hand</title>'
        '<meta name="description" content="x"><meta property="og:title" content="x">'
        '<meta property="og:description" content="x"><meta property="og:type" content="article">'
        '<meta property="og:site_name" content="x"><meta name="twitter:card" content="summary">'
        '<style>:root{--paper:#faf6ef;--ink:#1a1815;--accent:#8a3a1a}</style></head><body>'
        '<button id="theme-toggle">Theme</button><svg></svg><input type="search" aria-label="Search"><table></table>'
        '</body></html>'
    )
    fail_default = subprocess.run(
        [NODE, str(ROOT / "scripts/lint-artifact.mjs"), str(hand_coded)],
        cwd=tmp_path, text=True, capture_output=True, timeout=30,
    )
    assert fail_default.returncode == 1
    assert 'data-builder="render-as-html"' in fail_default.stdout
    assert "--custom" in fail_default.stdout

    pass_custom = subprocess.run(
        [NODE, str(ROOT / "scripts/lint-artifact.mjs"), "--custom", str(hand_coded)],
        cwd=tmp_path, text=True, capture_output=True, timeout=30,
    )
    assert pass_custom.returncode == 0, pass_custom.stdout + pass_custom.stderr

    # Hand-coded HTML missing design tokens MUST FAIL even with --custom!
    no_tokens = tmp_path / "generic.html"
    no_tokens.write_text(hand_coded.read_text().replace("--paper:#faf6ef;--ink:#1a1815;--accent:#8a3a1a", "color:#000"))
    fail_tokens = subprocess.run(
        [NODE, str(ROOT / "scripts/lint-artifact.mjs"), "--custom", str(no_tokens)],
        cwd=tmp_path, text=True, capture_output=True, timeout=30,
    )
    assert fail_tokens.returncode == 1
    assert "design tokens" in fail_tokens.stdout

    # Strict --against: dropping #theme-toggle or data-builder from a built page MUST FAIL.
    doc_spec = run_cli("schema", "document", cwd=tmp_path).stdout
    prior = tmp_path / "prior.html"
    run_cli("build", "--shape", "document", "--spec", "-", "--out", prior.name, cwd=tmp_path, stdin=doc_spec)
    dropped = tmp_path / "dropped.html"
    dropped.write_text(
        prior.read_text("utf-8")
        .replace(' data-builder="render-as-html"', "")
        .replace('<button id="theme-toggle" type="button" aria-label="Theme">Theme</button>', "")
    )
    against = subprocess.run(
        [NODE, str(ROOT / "scripts/lint-artifact.mjs"), "--custom", "--against", str(prior), str(dropped)],
        cwd=tmp_path, text=True, capture_output=True, timeout=30,
    )
    assert against.returncode == 1
    assert "theme-toggle" in against.stdout
    assert 'data-builder="render-as-html"' in against.stdout


def test_build_artifact_help_stays_compatible_with_fast_report():
    proc = subprocess.run(
        [NODE, str(ROOT / "scripts/build-artifact.mjs"), "--help"],
        cwd=ROOT, text=True, capture_output=True, timeout=15,
    )
    assert proc.returncode == 0
    m = re.search(r"(?:^|\s)--shape\s+(\S+)", proc.stdout)
    assert m, proc.stdout
    listed = set(m.group(1).split("|"))
    assert set(ALL_JSON_SHAPES) == listed


@browser
def test_browser_behavior_on_final_hero_outputs_across_desktop_and_duo(tmp_path: Path):
    hero = tmp_path / "hero.png"
    hero.write_bytes(TINY_PNG_BYTES)

    # Rich multi-section specs so pages are tall enough to exercise real scrolling.
    ed_spec = json.loads(run_cli("schema", "editorial", cwd=tmp_path).stdout)
    for i in range(2, 7):
        ed_spec["sections"].append({
            "id": f"finding-{i}",
            "title": f"Finding {i}: subsystem resilience",
            "claim": f"Subsystem {i} needs explicit bounds before launch",
            "bullets": [
                f"Observation: measured latency spike under concurrent load in component {i}.",
                f"Recommendation: enforce bounded queues and clear fallback alerts for component {i}.",
            ],
            "entities": ["edge"],
            "sources": ["audit-log"],
        })
    (tmp_path / "ed.json").write_text(json.dumps(ed_spec))
    ed_out = tmp_path / "editorial-hero.html"
    run_cli(
        "build", "--shape", "editorial",
        "--spec", "ed.json", "--out", ed_out.name,
        "--hero", "hero.png", "--hero-alt", "Editorial hero", "--hero-caption", "Stack assessment overview.",
        "--validate", "--sizes", "1440x900,382x580,594x368,669x867,951x585",
        cwd=tmp_path,
    )

    doc_spec = json.loads(run_cli("schema", "document", cwd=tmp_path).stdout)
    for i in range(2, 6):
        doc_spec["sections"].append({
            "id": f"phase-{i}",
            "title": f"Phase {i} rollout",
            "paragraphs": [
                f"Verify phase {i} checks in staging and record timing metrics before shifting production traffic.",
                f"Keep rollback scripts verified alongside the phase {i} deployment checklist.",
            ],
        })
    (tmp_path / "doc.json").write_text(json.dumps(doc_spec))
    doc_out = tmp_path / "document-hero.html"
    run_cli(
        "build", "--shape", "document",
        "--spec", "doc.json", "--out", doc_out.name,
        "--hero", "hero.png", "--hero-alt", "Document hero", "--hero-caption", "Rollout diagram.",
        "--validate", "--sizes", "1440x900,382x580,594x368,669x867,951x585",
        cwd=tmp_path,
    )

    subprocess.run(
        [
            "uv", "run", "--script",
            str(ROOT / "tests/cold_start_browser.py"),
            CHROME,
            str(ed_out),
            str(doc_out),
            str(ROOT / "examples/document.html"),
        ],
        cwd=ROOT,
        check=True,
        timeout=150,
    )
