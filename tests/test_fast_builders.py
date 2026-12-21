"""First renders and the shared Chromium publication path."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
CHROME = os.getenv("PHONE_CHECK_CHROME") or shutil.which("google-chrome") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
browser = pytest.mark.skipif(not Path(CHROME).is_file(), reason="Chrome required")
pytestmark = pytest.mark.skipif(not NODE, reason="Node required")
SIZES = ("1440x900", "375x812", "594x368")


def node(*args, env=None, ok=True, stdin=None):
    p = subprocess.run([NODE, *args], cwd=ROOT, text=True, capture_output=True, input=stdin,
                       env={**os.environ, **(env or {})}, timeout=90)
    assert (p.returncode == 0) == ok, p.stdout + p.stderr
    return p


@browser
def test_inject_single_chrome(tmp_path):
    target = tmp_path / "review.html"
    node("scripts/build-document.mjs", "tests/fixtures/document.json", target)
    log = tmp_path / "starts"
    shim = tmp_path / "chrome"
    shim.write_text('#!/bin/sh\necho launch >> "$LOG"\nexec "$REAL" "$@"\n')
    shim.chmod(0o755)
    env = dict(REAL=CHROME, LOG=str(log), PHONE_CHECK_CHROME=str(shim), OG_CARD_CHROME=str(shim))
    p = node("scripts/validate.mjs", "--inject-og", "--published", target, env=env)
    assert log.read_text().splitlines() == ["launch"]
    for size in SIZES:
        assert f"viewport {size}" in p.stdout
    assert struct.unpack(">II", target.with_suffix(".og.png").read_bytes()[16:24]) == (1200, 630)
    html = target.read_text()
    assert html.count('content="review.og.png"') == 2
    assert 'name="og-card-source"' in html
    node("scripts/lint-artifact.mjs", "--published", target)
    node("scripts/validate.mjs", "--inject-og", "--sizes", "375x812", target)
    assert target.read_text() == html


SHAPES = ["dashboard", "comparison", "editorial"]


@pytest.mark.parametrize("shape", [*SHAPES, "document"])
def test_first_render(tmp_path, shape):
    spec = ROOT / "tests" / "fixtures" / f"{shape}.json"
    direct = tmp_path / "sample.html"
    via = tmp_path / "dispatch" / direct.name
    via.parent.mkdir()
    node(f"scripts/build-{shape}.mjs", spec, direct)
    node("scripts/build-artifact.mjs", "--shape", shape, "-", via, stdin=spec.read_text())
    assert direct.read_bytes() == via.read_bytes()
    node("scripts/lint-artifact.mjs", direct)
    html = direct.read_text()
    assert f'data-shape="{shape}"' in html
    assert 'href="data:,"' in html and str(tmp_path) not in html
    assert 'sample.html' in html and "BEGIN ARTIFACT STATE DATA" in html
    assert 'readonly' in html and 'aria-label=' in html
    if shape != "document":
        parts = json.loads(node("scripts/extract-scaffold.mjs", shape, "--json").stdout)["parts"]
        assert parts["css"] in html
    node("scripts/build-artifact.mjs", "--shape", shape, spec, via, ok=False)
    assert via.read_text() == html


def fixture(shape):
    return json.loads((ROOT / "tests" / "fixtures" / f"{shape}.json").read_text())


@pytest.mark.parametrize("shape", SHAPES)
def test_spec_safety(tmp_path, shape):
    spec = fixture(shape)
    target = tmp_path / "literal.html"
    value = '</script><script>alert("unsafe")</script>'
    spec["title"] = value
    args = ["scripts/build-artifact.mjs", "--shape", shape, "-", target]
    if shape == "dashboard":
        spec["rows"][0]["clip"] = value
        spec["rows"][1]["url"] = "javascript:alert(1)"
    elif shape == "editorial":
        spec["entities"][0]["name"] = value
        spec["sources"][0]["url"] = "javascript:alert(1)"
    else:
        spec["options"][0]["label"] = value
        spec["criteria"][0]["weight"] = -1
    node(*args, stdin=json.dumps(spec), ok=False)
    assert not target.exists()
    spec = fixture(shape)
    spec["title"] = value
    if shape == "comparison":
        spec["options"][0]["label"] = value
    else:
        spec["heroImage"] = "data:image/png;base64,iVBORw0KGgo="
    node(*args, stdin=json.dumps(spec))
    html = target.read_text()
    assert value not in html and "&lt;/script&gt;" in html
    if shape != "comparison":
        assert spec["heroImage"] in html


def test_local_hero_and_duplicate_ids(tmp_path):
    spec = fixture("dashboard")
    src, out = tmp_path / "spec.json", tmp_path / "clip.html"
    spec["heroImage"] = "hero.jpg"
    (tmp_path / "hero.jpg").write_bytes(bytes.fromhex("ffd8ffe00010ffd9"))
    spec["rows"].append(spec["rows"][0])
    src.write_text(json.dumps(spec))
    node("scripts/build-dashboard.mjs", src, out, ok=False)
    assert not out.exists()
    spec["rows"].pop()
    src.write_text(json.dumps(spec))
    node("scripts/build-dashboard.mjs", src, out)
    html = out.read_text()
    assert "hero.jpg" not in html and "data:image/jpeg;base64,/9j/" in html


@browser
def test_generated_controls_both_themes(tmp_path):
    checks = (ROOT / "tests/fast-builders-browser.js").read_text()
    pages = []
    for shape in SHAPES:
        target = tmp_path / f"{shape}.html"
        node("scripts/build-artifact.mjs", "--shape", shape, "-", target, stdin=json.dumps(fixture(shape)))
        for theme in ["light", "dark"]:
            page = tmp_path / theme / target.name
            page.parent.mkdir(exist_ok=True)
            # Exercise the real shared theme boot and fail if the suite stalls.
            boot = f"""<script>
              localStorage.setItem('render-as-html.theme', '{theme}');
              console.error = (...args) => {{ throw Error(args.join(' ')); }};
              setTimeout(() => {{ if (!window.finished) throw Error('Incomplete interaction checks'); }}, 250);
            </script>"""
            page.write_text(target.read_text().replace("<head>", "<head>" + boot, 1)
                            .replace("</body>", f"<script>{checks}</script></body>"))
            pages.append(page)
    result = node("scripts/phone-check.mjs", *pages, "--sizes", ",".join(SIZES), "--json")
    assert len(json.loads(result.stdout)["results"]) == 18


@browser
def test_combined_published_and_failures(tmp_path):
    target = tmp_path / "feed.html"
    png = target.with_suffix(".og.png")
    run = node("scripts/build-artifact.mjs", "--shape", "dashboard", "--validate", "--inject-og",
               "--published", "--no-illo", "-", target, stdin=json.dumps(fixture("dashboard")))
    assert "Build " in run.stdout and "total " in run.stdout and " ms" in run.stdout
    assert str(target.resolve()) in run.stdout and str(png.resolve()) in run.stdout
    node("scripts/validate.mjs", "--published", target)
    original, card = target.read_text(), png.read_bytes()
    for bad in ['<script>throw Error("runtime")</script>', '<p>http://' + ".".join(map(str, [10, 2, 3, 4])) + '/</p>']:
        changed = original.replace("</body>", bad + "</body>")
        target.write_text(changed)
        node("scripts/validate.mjs", "--inject-og", "--published", target, ok=False)
        assert png.read_bytes() == card and target.read_text() == changed
    target.write_text(original)
    node("scripts/validate.mjs", "--inject-og", "--screenshot", png, target, ok=False)
    assert png.read_bytes() == card and target.read_text() == original


def test_quick_reference_is_executable(tmp_path):
    example = (ROOT / "SKILL.md").read_text().split("## Fast Path", 1)[1].split("```json\n", 1)[1].split("```", 1)[0]
    specs = json.loads(example)
    assert set(specs) == {*SHAPES, "document"}
    for shape, spec in specs.items():
        output = tmp_path / f"{shape}.html"
        node("scripts/build-artifact.mjs", "--shape", shape, "-", output, stdin=json.dumps(spec))
        node("scripts/lint-artifact.mjs", output)


@browser
def test_card_batch_preflight_and_stale_input(tmp_path):
    paths = [tmp_path / (shape + ".html") for shape in SHAPES]
    for shape, page in zip(SHAPES, paths):
        node("scripts/build-artifact.mjs", "--shape", shape, "-", page, stdin=json.dumps(fixture(shape)))
    # An invalid last file stops the entire batch before browser discovery.
    original = paths[-1].read_text()
    paths[-1].write_text(original.replace("<script>", "<script>return;", 1))
    broken = node("scripts/validate.mjs", "--inject-og", *paths,
                  env={"PHONE_CHECK_CHROME": str(tmp_path / "absent")}, ok=False)
    assert "syntax error" in broken.stdout and not list(tmp_path.glob("*.png"))
    paths[-1].write_text(original)
    # Simulate a concurrent edit after the first read and before capture.
    shim = tmp_path / "chrome"
    shim.write_text('#!/bin/sh\necho "<!-- edit -->" >> "$TARGET"\nexec "$REAL" "$@"\n')
    shim.chmod(0o755)
    run = node("scripts/validate.mjs", "--inject-og", "--sizes", "375x812", *paths,
               env=dict(REAL=CHROME, TARGET=str(paths[0]), PHONE_CHECK_CHROME=str(shim)), ok=False)
    assert "changed during validation" in run.stderr and not list(tmp_path.glob("*.png"))
    assert paths[0].read_text().endswith("<!-- edit -->\n")
