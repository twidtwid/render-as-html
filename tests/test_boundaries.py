"""Local rendering and publication invariants. No network or installed browser needed."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


def node(script, *args):
    return subprocess.run(["node", script, *args], cwd=ROOT, capture_output=True, text=True, timeout=10)


@pytest.mark.parametrize("tool", ["bin/og-card.mjs", "scripts/phone-check.mjs", "scripts/validate.mjs"])
def test_candidate_must_be_regular_file(tmp_path, tool):
    original = tmp_path / "original.html"
    original.write_bytes((ROOT / "examples/document.html").read_bytes())
    alias = tmp_path / "alias.html"
    alias.symlink_to(original)
    args = ["--inject", "--no-screenshot"] if "og-card" in tool else []
    result = node(tool, alias, *args)
    assert result.returncode != 0 and "regular" in result.stderr.lower()
    assert original.read_bytes() == (ROOT / "examples/document.html").read_bytes()


def test_screenshot_cannot_replace_input_or_link(tmp_path):
    source = tmp_path / "report.html"
    source.write_text("<!doctype html><head></head><body>report</body>")
    other = tmp_path / "other"
    other.write_text("preserved")
    link = tmp_path / "report.og.png"
    link.symlink_to(other)
    for script, args in [("scripts/phone-check.mjs", ["--screenshot", link]),
                         ("scripts/phone-check.mjs", ["--screenshot", source]),
                         ("bin/og-card.mjs", ["--inject"])]:
        result = node(script, source, *args)
        assert result.returncode != 0 and "output" in result.stderr.lower()
    assert other.read_text() == "preserved" and link.is_symlink()
    assert source.read_text().endswith("report</body>")


def podcast(tmp_path, **fields):
    pkg = json.loads((ROOT / "tests/fixtures/episode.package.json").read_text())
    pkg["episode"].update(fields)
    src = tmp_path / "package.json"
    src.write_text(json.dumps(pkg))
    return subprocess.run([sys.executable, "bin/render-podcast", src, "--public", "-o", tmp_path / "public"],
                          cwd=ROOT, capture_output=True, text=True)


@pytest.mark.parametrize("detail", ["file:/private/report", r"D:\Users\reviewer\notes",
                                    "https://user:placeholder@example.org/", "http://192.168.1.4/",
                                    "local %2FUsers%2Freviewer%2Ffile", "-----BEGIN PRIVATE KEY-----"])
def test_public_output_rejects_sensitive_values_without_echo(tmp_path, detail):
    result = podcast(tmp_path, description=detail)
    assert result.returncode == 1
    assert detail not in result.stderr and not (tmp_path / "public").exists()


def test_nonfinite_json_is_never_published(tmp_path):
    result = podcast(tmp_path, episode_number=float("nan"))
    assert result.returncode == 1 and not (tmp_path / "public").exists()


def test_publication_scans_visible_text_and_embedded_json(tmp_path):
    page = tmp_path / "document.html"
    card = '<meta property="og:image" content="https://example.org/card.png">'
    html = (ROOT / "examples/document.html").read_text().replace("</head>", card + "</head>")
    for payload in ["<p>192.168.1.42</p>", "<p>&#47;home&#47;reader&#47;draft</p>",
                    r'<script type="application/json">{"path":"\u002fUsers\u002freader\u002fnote"}</script>']:
        page.write_text(html.replace("</body>", payload + "</body>"))
        assert node("bin/og-card.mjs", page, "--inject", "--no-screenshot").returncode == 0
        result = node("scripts/lint-artifact.mjs", "--published", page)
        assert result.returncode == 1 and "sensitive" in result.stdout.lower()
        assert "reader" not in result.stdout and "192.168" not in result.stdout


def test_metadata_attribute_boundaries_and_comments(tmp_path):
    page = tmp_path / "document.html"
    html = (ROOT / "examples/document.html").read_text()
    head = ('<!-- <meta property="og:image" content="https://example.org/ignored.png"> -->'
            '<meta data-note=\' property="og:image" \' content="https://example.org/data.png">'
            '<meta content="x > y" name="extra">')
    page.write_text(html.replace("</head>", head + "</head>"))
    assert node("bin/og-card.mjs", page, "--inject", "--no-screenshot").returncode == 0
    updated = page.read_text()
    assert head in updated and 'property="og:image" content="document.og.png"' in updated
    assert node("scripts/lint-artifact.mjs", "--published", page).returncode == 1


@pytest.mark.parametrize("url", ["https://user:pass@example.org/", "https://example.org:99999/", "https://example.org\\x"])
def test_last30days_rejects_ambiguous_citations(tmp_path, url):
    spec = json.loads((ROOT / "examples/last30days.spec.json").read_text())
    spec["evidence"][0]["url"] = url
    src = tmp_path / "spec.json"
    src.write_text(json.dumps(spec))
    result = subprocess.run([sys.executable, "scripts/build-last30days.py", src, tmp_path / "page.html"],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 1 and not (tmp_path / "page.html").exists()


def test_directory_links_and_scaffold_links(tmp_path):
    folder = tmp_path / "real"
    folder.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(folder, target_is_directory=True)
    artifact = folder / "document.html"
    shutil.copy(ROOT / "examples/document.html", artifact)
    assert node("bin/og-card.mjs", alias / artifact.name, "--inject", "--no-screenshot").returncode == 1
    assert artifact.read_bytes() == (ROOT / "examples/document.html").read_bytes()
    (folder / "shadow.html").symlink_to(artifact)
    result = node("scripts/extract-scaffold.mjs", "shadow", "--json", "--examples-dir", folder)
    assert result.returncode == 2 and not result.stdout


def test_unknown_and_missing_options_never_run_chrome(tmp_path):
    page = tmp_path / "draft.html"
    page.write_text("<!doctype html><title>draft</title>")
    for option in ("--width", "--screenshot", "--unknown", "second.html"):
        assert node("scripts/phone-check.mjs", page, option).returncode == 2
    assert node("bin/og-card.mjs", page, "--injcet").returncode == 2


def test_schema_number_cannot_mask_named_schema():
    data = {"schema_version": 1, "schema": "podcast-transformer/package-v1"}
    result = node("scripts/route.mjs", json.dumps(data))
    assert result.returncode == 0 and result.stdout.strip() == "podcast"


def test_contract_sync_validates_before_writes(tmp_path):
    scripts = tmp_path / "scripts"
    (scripts / "lib").mkdir(parents=True)
    shutil.copy(ROOT / "scripts/sync-generated.mjs", scripts)
    shutil.copy(ROOT / "scripts/lib/local-files.mjs", scripts / "lib")
    shutil.copytree(ROOT / "contracts", tmp_path / "contracts")
    source = tmp_path / "contracts/shapes.json"
    data = json.loads(source.read_text())
    data["shapes"][0]["sample"]["load"] = "missing"
    source.write_text(json.dumps(data))
    result = node(scripts / "sync-generated.mjs", "--write")
    assert result.returncode and "Invalid shape generation fields" in result.stderr


def test_document_date_requires_string(tmp_path):
    src = tmp_path / "doc.json"
    spec = json.loads((ROOT / "tests/fixtures/document.json").read_text())
    spec["date"] = [spec["date"]]
    src.write_text(json.dumps(spec))
    result = node("scripts/build-document.mjs", src, tmp_path / "doc.html")
    assert result.returncode != 0 and "Expected date" in result.stderr
