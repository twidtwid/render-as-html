"""First renders and the shared Chromium publication path."""
from __future__ import annotations

import base64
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
        spec["heroImage"] = fixture("deck-review")["slides"][2]["image"]
    node(*args, stdin=json.dumps(spec))
    html = target.read_text()
    assert value not in html and "&lt;/script&gt;" in html
    if shape != "comparison":
        assert spec["heroImage"] in html


def test_local_hero_and_duplicate_ids(tmp_path):
    spec = fixture("dashboard")
    src, out = tmp_path / "spec.json", tmp_path / "clip.html"
    spec["heroImage"] = "hero.jpg"
    jpeg_uri = fixture("deck-review")["slides"][1]["image"]
    (tmp_path / "hero.jpg").write_bytes(base64.b64decode(jpeg_uri.split(",", 1)[1]))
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
              setTimeout(() => {{ if (!window.finished) throw Error('Incomplete interaction checks'); }}, 1500);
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


def test_build_artifact_rejects_validate_only_flags_without_validate(tmp_path):
    spec = ROOT / "tests" / "fixtures" / "document.json"
    for extra in (["--sizes", "375x812"], ["--longform"], ["--allow-sensitive", "private network"]):
        target = tmp_path / f"rejected-{extra[0].lstrip('-')}.html"
        run = node("scripts/build-artifact.mjs", "--shape", "document", *extra, spec, target, ok=False)
        assert "require --validate" in run.stderr
        assert not target.exists()


@browser
def test_build_artifact_forwards_sizes_longform_and_allow_sensitive(tmp_path):
    # 1. --sizes overrides the default 3-viewport list and forwards alongside --longform + --inject-og.
    editorial = tmp_path / "custom-sizes.html"
    run = node("scripts/build-artifact.mjs", "--shape", "editorial", "--validate", "--inject-og",
               "--longform", "--sizes", "375x812,594x368", "--no-illo", "-", editorial,
               stdin=json.dumps(fixture("editorial")))
    assert "viewport 375x812" in run.stdout
    assert "viewport 594x368" in run.stdout
    assert "viewport 1440x900" not in run.stdout
    assert editorial.with_suffix(".og.png").is_file()

    # 2. Invalid --sizes value is rejected cleanly by forwarded validation.
    bad_sizes = tmp_path / "bad-sizes.html"
    node("scripts/build-artifact.mjs", "--shape", "document", "--validate",
         "--sizes", "not-a-size", "--no-illo", "-", bad_sizes,
         stdin=json.dumps(fixture("document")), ok=False)

    # 3. --allow-sensitive forwards to validate.mjs --published (blocked without it, passes with it).
    net_spec = fixture("document")
    net_spec["sections"][0]["paragraphs"] = ["Reach internal host at http://" + ".".join(["10", "2", "3", "4"]) + "/."]
    blocked = tmp_path / "sensitive-blocked.html"
    node("scripts/build-artifact.mjs", "--shape", "document", "--published",
         "--sizes", "375x812", "--no-illo", "-", blocked, stdin=json.dumps(net_spec), ok=False)
    assert not blocked.with_suffix(".og.png").is_file()
    allowed = tmp_path / "sensitive-allowed.html"
    ok_allow = node("scripts/build-artifact.mjs", "--shape", "document", "--published",
                    "--allow-sensitive", "private network", "--sizes", "375x812", "--no-illo",
                    "-", allowed, stdin=json.dumps(net_spec))
    assert "viewport 375px" in ok_allow.stdout or "viewport 375x812" in ok_allow.stdout
    assert allowed.with_suffix(".og.png").is_file()


def test_editorial_source_header_sidebar_links_read_next_and_scannable_cards(tmp_path):
    spec = fixture("editorial")
    spec["publication"] = "The Chronicle"
    spec["author"] = "A. Reporter"
    spec["sourceUrl"] = "https://example.org/original-piece"
    spec["takeaways"] = [
        "Bus timing wins: check the last departure before extending hours.",
        "Count new borrowers separately from repeat visits.",
    ]
    spec["sources"].append({"id":"minutes", "label":"Board minutes (unlinked)", "note":"Cited in transit analysis"})
    spec["sections"][0] = {
        "id": "hours",
        "title": "Who stayed after six?",
        "claim": "Readers used the extra hour to study",
        "bullets": [
            "New faces: East Library counted twelve new borrowers on Tuesday evening.",
            "</script><script>alert(1)</script>: safely escaped lead-in.",
        ],
        "quote": {"text": "The reading room stayed full until the 7:45 bus.", "attribution": "Branch lead"},
        "entities": ["east"],
        "sources": ["log", "minutes"],
    }
    target = tmp_path / "brief.html"
    node("scripts/build-editorial.mjs", "-", target, stdin=json.dumps(spec))
    node("scripts/lint-artifact.mjs", target)
    html = target.read_text()

    # 1. Top-left header names publication, author, and links to original source.
    assert '<p class="kicker"><a href="https://example.org/original-piece"' in html
    assert ">The Chronicle</a> · 2026-06-12</p>" in html
    assert '<p class="source-byline">By A. Reporter · <a href="https://example.org/original-piece"' in html
    assert "Read original ↗</a></p>" in html

    # 2. Read next appears above entities and EVERY <li> in .read-next-list is a clickable https:// link.
    rn_idx = html.index('<div class="read-next">')
    insp_idx = html.index('<div class="inspector-section">')
    assert rn_idx < insp_idx
    rn_block = html.split('<ul class="read-next-list">', 1)[1].split("</ul>", 1)[0]
    rn_items = [item for item in rn_block.split("<li>")[1:]]
    assert len(rn_items) == 2
    for item in rn_items:
        assert '<a href="https://' in item
    assert "Board minutes (unlinked)" not in rn_block

    # 3. Unlinked sources move to Cited in piece with a section jump link.
    cited_block = html.split('<ul class="cited-list">', 1)[1].split("</ul>", 1)[0]
    assert '<a href="#section-hours">Board minutes (unlinked)</a>' in cited_block

    # 4. Every referenced entity in the right sidebar has clickable section jump links.
    assert '<div class="entity-jumps"><a href="#section-hours">Who stayed after six?</a></div>' in html
    assert '<div class="entity-jumps"><a href="#section-bus">The last bus mattered</a></div>' in html

    # 5. Scannable bullets, pull quote, and bold lead-ins render safely with full XSS escaping.
    assert '<ul class="claim-bullets">' in html
    assert "<strong>New faces</strong>: " in html
    assert "<strong>Bus timing wins</strong>: " in html
    assert "<blockquote class=\"pull-quote\"><p>The reading room stayed full until the 7:45 bus.</p><cite>Branch lead</cite></blockquote>" in html
    assert "</script><script>alert(1)</script>" not in html
    assert "&lt;/script&gt;&lt;script&gt;alert(1)&lt;/script&gt;" in html


@browser
def test_editorial_sidebar_section_jump_highlights_mentions_in_chrome(tmp_path):
    spec = fixture("editorial")
    spec["entities"] = [
        {"id": "jensen-huang", "name": "Jensen Huang", "category": "People", "aliases": ["J. Huang"]},
        {"id": "alice-huang", "name": "Alice Huang", "category": "People"},
        {"id": "rush-doshi", "name": "Rush Doshi", "category": "People"},
    ]
    spec["sections"] = [
        {
            "id": "hearing",
            "title": "The hearing",
            "claim": "Jensen Huang testified while Alice Huang was cited",
            "bullets": ["Opening remarks: J. Huang denied wrongdoing."],
            "entities": ["jensen-huang", "alice-huang"],
            "sources": ["log"],
        },
        {
            "id": "controls-debate",
            "title": "Leverage vs. self-reliance",
            "claim": "Doshi challenged the dependence theory",
            "bullets": ["Rebuttal: Doshi argued controls protect crown jewels."],
            "entities": ["rush-doshi"],
            "sources": ["schedule"],
        },
    ]
    target = tmp_path / "mentions.html"
    node("scripts/build-editorial.mjs", "-", target, stdin=json.dumps(spec))
    probe = """<script>
      (() => {
        const check = (ok, msg) => { if (!ok) throw Error(msg); };
        const paper = getComputedStyle(document.body).backgroundColor;
        const jump = document.querySelector('.entity-row[data-entity-key="rush-doshi"] .entity-jumps a[href="#section-controls-debate"]');
        check(jump, 'missing #section-controls-debate jump link');
        jump.click();
        const allMarks = [...document.querySelectorAll('mark.entity-highlight')];
        const sec = document.getElementById('section-controls-debate').closest('article');
        const secMarks = [...sec.querySelectorAll('mark.entity-highlight')];
        check(allMarks.length >= 2 && secMarks.length >= 2, 'expected surname highlights inside #section-controls-debate');
        const current = sec.querySelector('mark.entity-highlight.current');
        check(current, 'expected current highlight inside target section');
        const bg = getComputedStyle(current).backgroundColor;
        check(bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent' && bg !== paper, 'highlight bg must contrast with paper');
        // Clicking the same jump again clears highlights
        jump.click();
        check(document.querySelectorAll('mark.entity-highlight').length === 0, 'second click must clear highlights');
        // Explicit alias works without shared-surname collision
        const jJump = document.querySelector('.entity-row[data-entity-key="jensen-huang"] .entity-jumps a[href="#section-hearing"]');
        jJump.click();
        const jTexts = [...document.querySelectorAll('mark.entity-highlight')].map(m => m.textContent);
        check(jTexts.includes('Jensen Huang') && jTexts.includes('J. Huang'), 'expected label + alias highlights');
        check(!jTexts.includes('Huang'), 'shared surname must not collide onto Alice Huang');
        // Escape clears cleanly
        document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
        check(document.querySelectorAll('mark.entity-highlight').length === 0, 'Escape must clear highlights');
      })();
    </script>"""
    page = tmp_path / "probe.html"
    page.write_text(target.read_text().replace("</body>", probe + "</body>"))
    node("scripts/phone-check.mjs", page, "--sizes", "1440x900,375x812", "--json")
