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


@pytest.mark.parametrize("detail,expected_kind", [
    ("file:/private/report", "local path"),
    (r"D:\Users\reviewer\notes", "local path"),
    ("/root/.ssh/id_rsa", "local path"),
    ("/Volumes/Backup/alice/taxes.pdf", "local path"),
    ("https://user:placeholder@example.org/", "URL credentials"),
    ("postgres://admin:hunter2@db.internal:5432/app", "URL credentials"),
    ("http://192.168.1.4/", "private network"),
    ("https://box.tail1234.ts.net:9448/", "private network"),
    ("node 100.101.102.103", "private network"),
    ("https://grafana.corp.internal/dash", "private network"),
    ("ssh alice@alicehome.local", "private network"),
    ("curl localhost:8080/admin", "private network"),
    ("http://[fd7a:115c:a1e0::1]/", "private network"),
    ("local %2FUsers%2Freviewer%2Ffile", "local path"),
    ("-----BEGIN " + "PRIVATE KEY-----", "credential"),
    ("-----BEGIN PGP " + "PRIVATE KEY BLOCK-----", "credential"),
    ("xoxb" + "-1234567890-abcdefghijk", "credential"),
    ("AIza" + "SyA" + "0" * 32, "credential"),
    ("sk_" + "live_" + "1234567890abcdef123456", "credential"),
    ("eyJ" + "hbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV", "credential"),
    ("Authorization: " + "Bearer " + "abcdefghijklmnopqrstuvwxyz1234", "credential"),
])
def test_public_output_rejects_sensitive_values_without_echo(tmp_path, detail, expected_kind):
    result = podcast(tmp_path, description=detail)
    assert result.returncode == 1
    assert expected_kind in result.stderr and "episode.description" in result.stderr
    assert detail not in result.stderr and not (tmp_path / "public").exists()


@pytest.mark.parametrize("benign", [
    "https://feeds.soundcloud.com/users/soundcloud:users:12345/sounds.rss",
    "https://example.fm/home/episodes/42",
    "GET https://api.github.com/users/octocat",
    "Chrome/127.0.0.0 on Windows build 10.0.19045.1",
    'class="sk-skeleton-loading-placeholder-xl"',
])
def test_public_output_allows_ordinary_urls_versions_and_css_classes(tmp_path, benign):
    result = podcast(tmp_path, description=benign)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "public" / "podcast-at-a-glance.html").is_file()


def test_public_output_allow_sensitive_override_and_site_name(tmp_path):
    pkg = json.loads((ROOT / "tests/fixtures/episode.package.json").read_text())
    pkg["episode"]["description"] = "We ran it at http://localhost:3000 during the demo."
    src = tmp_path / "package.json"
    src.write_text(json.dumps(pkg))
    out = tmp_path / "public"
    blocked = subprocess.run([sys.executable, "bin/render-podcast", src, "--public", "-o", out],
                             cwd=ROOT, capture_output=True, text=True)
    assert blocked.returncode == 1 and "private network" in blocked.stderr
    allowed = subprocess.run(
        [sys.executable, "bin/render-podcast", src, "--public",
         "--allow-sensitive", "private network", "--site-name", "Demo Show", "-o", out],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert allowed.returncode == 0, allowed.stderr
    briefing = (out / "podcast-at-a-glance.html").read_text()
    assert 'og:site_name" content="Demo Show"' in briefing
    assert "Todd's Reports" not in briefing


def test_nonfinite_json_is_never_published(tmp_path):
    result = podcast(tmp_path, episode_number=float("nan"))
    assert result.returncode == 1 and not (tmp_path / "public").exists()


def test_publication_scans_visible_text_and_embedded_json(tmp_path):
    page = tmp_path / "document.html"
    card = '<meta property="og:image" content="https://example.org/card.png">'
    html = (ROOT / "examples/document.html").read_text().replace("</head>", card + "</head>")
    for payload in [
        "<p>192.168.1.42</p>",
        "<p>&#47;home&#47;reader&#47;draft</p>",
        "<span>/Users</span><span>/</span>reader/secret.txt",
        "<p>192<span class=\"p\">.</span>168<span class=\"p\">.</span>1<span class=\"p\">.</span>4</p>",
        "<p>/Us<!-- -->ers/reader/file.txt</p>",
        "<p>ghp" + "&lowbar;" + "A" * 34 + "</p>",
        r'<script type="application/json">{"path":"\u{2f}Users\u{2f}reader\u{2f}note"}</script>',
        "<p>local %25252FUsers%25252Freader%25252Ffile</p>",
    ]:
        page.write_text(html.replace("</body>", payload + "</body>"))
        assert node("bin/og-card.mjs", page, "--inject", "--no-screenshot").returncode == 0
        result = node("scripts/lint-artifact.mjs", "--published", page)
        assert result.returncode == 1 and "sensitive" in result.stdout.lower(), payload
        assert "reader" not in result.stdout and "192.168" not in result.stdout
    # Allow override explicitly permits one category and records a warning.
    page.write_text(html.replace("</body>", "<p>192.168.1.42</p></body>"))
    assert node("bin/og-card.mjs", page, "--inject", "--no-screenshot").returncode == 0
    overridden = node("scripts/lint-artifact.mjs", "--published", "--allow-sensitive", "private network", page)
    assert overridden.returncode == 0 and "sensitivity override active" in overridden.stdout.lower()
    # PII emits a warning rather than a hard fail.
    page.write_text(html.replace("</body>", "<p>Reach alice@realcompany.io for details.</p></body>"))
    assert node("bin/og-card.mjs", page, "--inject", "--no-screenshot").returncode == 0
    pii = node("scripts/lint-artifact.mjs", "--published", page)
    assert pii.returncode == 0 and "sensitive pii" in pii.stdout.lower()
    assert "alice@realcompany.io" not in pii.stdout
    # Adjacent table cells with dotted social handles must not glue into a false email PII warning.
    table_handles = (
        "<table><tbody>"
        "<tr><td>TikTok</td><td>2026-12-14</td><td><a href=\"https://example.org/1\">@jeremy.clipss</a></td><td>Short clip</td></tr>"
        "<tr><td>Bluesky</td><td>2026-12-21</td><td>@wellnifylab.com</td><td>Daily note</td></tr>"
        "</tbody></table>"
    )
    page.write_text(html.replace("</body>", table_handles + "</body>"))
    assert node("bin/og-card.mjs", page, "--inject", "--no-screenshot").returncode == 0
    handles_res = node("scripts/lint-artifact.mjs", "--published", page)
    assert handles_res.returncode == 0, handles_res.stdout
    assert "sensitive pii" not in handles_res.stdout.lower(), handles_res.stdout
    # Slash-separated external resource attributes (e.g. <img/src="https://...">) are caught.
    page.write_text(html.replace("</body>", '<img/src="https://example.org/x.png"></body>'))
    assert node("scripts/lint-artifact.mjs", page).returncode == 1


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


def test_directory_links_canonicalize_while_file_links_fail(tmp_path):
    folder = tmp_path / "real"
    folder.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(folder, target_is_directory=True)
    artifact = folder / "document.html"
    shutil.copy(ROOT / "examples/document.html", artifact)
    # Symlinked parent directories (e.g. ~/Dropbox, symlinked ~/Reports) canonicalize and work.
    res = node("bin/og-card.mjs", alias / artifact.name, "--inject", "--no-screenshot")
    assert res.returncode == 0, res.stderr
    assert 'property="og:image" content="document.og.png"' in artifact.read_text()
    # Symlinked final target file is still refused.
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
