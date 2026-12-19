"""Smoke tests for bin/render-podcast against the fixture episode package.

Run from the repo root:
    uv run --with pytest pytest tests/test_render_podcast.py -v

These are intentionally low-cardinality assertions — they check that the
renderer produces both expected files, that the file contracts the SKILL.md
documents are present (folder-tabs, theme toggle, focus-visible, sr-only h1),
and that the a11y gotchas we've already burned a PR fixing don't regress
(role="tablist", color: var(--muted) on the tab strip, missing h1, etc.).
"""
from __future__ import annotations
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIXTURE = REPO / "tests" / "fixtures" / "episode.package.json"
RENDERER = REPO / "bin" / "render-podcast"


def _load_renderer():
    """Import bin/render-podcast as a module despite the hyphen + no .py suffix."""
    from importlib.machinery import SourceFileLoader
    loader = SourceFileLoader("render_podcast", str(RENDERER))
    spec = importlib.util.spec_from_loader("render_podcast", loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["render_podcast"] = mod
    loader.exec_module(mod)
    return mod


def test_renderer_produces_both_files(tmp_path):
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    briefing = tmp_path / "podcast-at-a-glance.html"
    transcript = tmp_path / "annotated-transcript.html"
    assert briefing.exists(), "renderer should write podcast-at-a-glance.html"
    assert transcript.exists(), "renderer should write annotated-transcript.html"
    assert briefing.stat().st_size > 5_000, "briefing should be a real page, not a stub"
    assert transcript.stat().st_size > 5_000, "transcript should be a real page, not a stub"


def test_briefing_has_required_contract_elements(tmp_path):
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    html = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    # Contract: folder-tabs with the briefing tab marked active
    assert 'class="folder-tab active"' in html
    assert 'aria-current="page"' in html
    # Contract: the shared three-way theme, set in <head> before first paint
    assert 'id="theme-toggle"' in html
    assert html.index("shared:theme-head:begin") < html.index("<style>") < html.index("shared:theme:begin")
    assert ':root[data-theme="dark"]' in html and "body.dark" not in html
    # Contract: inline SVG icons (the Unicode sun and moon render wrongly on iOS Safari)
    assert "theme-icon" in html and "☾" not in html and "☀" not in html
    # Contract: WCAG fix — inactive folder-tab uses --ink-soft, not --muted
    tab = html[html.index(".folder-tab {"):]
    assert "color: var(--ink-soft);" in tab[:tab.index("}")]
    # Contract: focus-visible outlines exist
    assert ":focus-visible" in html


def test_transcript_has_h1_and_chapter_rail(tmp_path):
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    html = (tmp_path / "annotated-transcript.html").read_text(encoding="utf-8")
    # a11y regression guard: transcript MUST have an h1 (was missing pre-v2.4.0)
    assert "<h1" in html, "transcript must have an h1 for heading hierarchy"
    assert 'class="sr-only"' in html, "h1 should be screen-reader-only"
    # Chapter rail present + each fixture chapter renders
    assert 'class="chapter-rail"' in html
    assert "Apps vs instruments" in html
    assert "Round-trip editing" in html
    # Chapter rail + chapter breaks both render fixture timestamps
    assert "00:00" in html and "21:15" in html
    # Speaker text rendered (uppercase per .speaker style is CSS — assert raw casing)
    assert "Mara Ito" in html and "Vikram Shah" in html


def test_no_dead_aria_tab_roles(tmp_path):
    """role='tablist'/'tab' are wrong here — these are page nav links, not in-page tabs."""
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    for name in ("podcast-at-a-glance.html", "annotated-transcript.html"):
        html = (tmp_path / name).read_text(encoding="utf-8")
        assert 'role="tablist"' not in html, f"{name}: stripped in v2.4.0 — these are nav, not tabs"
        assert 'role="tab"' not in html, f"{name}: stripped in v2.4.0 — these are nav, not tabs"
        assert "aria-selected" not in html, f"{name}: aria-selected belongs to tabs only"


def test_outputs_are_self_contained_source_documents(tmp_path):
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    for name in ("podcast-at-a-glance.html", "annotated-transcript.html"):
        html = (tmp_path / name).read_text(encoding="utf-8")
        assert '<link rel="icon" href="data:,">' in html, f"{name}: must suppress favicon network requests"
        assert 'type="application/json" id="episode-data"' in html, f"{name}: must embed the source package data"
        assert "podcast-transformer/package-v1" in html, f"{name}: data island should include fixture schema"
        assert '<meta name="twitter:card" content="summary">' in html, f"{name}: default social card is summary"
        assert "summary_large_image" not in html, f"{name}: large image card needs an actual hosted image"
        assert "og:image" not in html, f"{name}: generated output is self-contained by default"
        assert "twitter:image" not in html, f"{name}: generated output is self-contained by default"


def test_episode_data_island_escapes_script_delimiters():
    rp = _load_renderer()
    island = rp.episode_data_island({"episode": {"title": "</script><script>alert(1)</script>"}})
    assert 'type="application/json" id="episode-data"' in island
    assert "</script><script>" not in island
    assert "\\u003c/script" in island


def test_inspector_toggle_dead_below_breakpoint(tmp_path):
    """Inspector toggle is hidden at ≤820 (shared) and ≤1180 (briefing only)."""
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    briefing = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    transcript = (tmp_path / "annotated-transcript.html").read_text(encoding="utf-8")
    # Shared rule
    for html in (briefing, transcript):
        assert "@media (max-width: 820px) { #inspector-toggle { display: none; } }" in html
    # Briefing-only extension to 1180 (transcript chapter rail is collapsible ≥821)
    assert "@media (max-width: 1180px) { #inspector-toggle { display: none; } }" in briefing
    assert "@media (max-width: 1180px) { #inspector-toggle { display: none; } }" not in transcript


def test_briefing_renders_fixture_terms_and_read_next_links(tmp_path):
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    html = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")

    assert "When memory is the moat, durable instruments win over ephemeral apps." in html
    assert '<div class="name">File of record</div>' in html
    assert 'Vikram Shah<span class="ext">↗</span>' in html
    assert 'Notion<span class="ext">↗</span>' in html
    assert 'Figma<span class="ext">↗</span>' in html
    assert 'Why workflows beat apps' in html
    assert 'https://example.invalid/workflows-beat-apps' in html


def test_malformed_json_fails_cleanly(tmp_path, capsys):
    rp = _load_renderer()
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    rc = rp.main([str(bad), "-o", str(tmp_path)])
    assert rc == 1
    captured = capsys.readouterr()
    assert "invalid JSON" in captured.err
    assert "Traceback" not in captured.err


def test_missing_episode_key_fails_cleanly(tmp_path, capsys):
    rp = _load_renderer()
    noep = tmp_path / "noep.json"
    noep.write_text("{}", encoding="utf-8")
    rc = rp.main([str(noep), "-o", str(tmp_path)])
    assert rc == 1
    captured = capsys.readouterr()
    assert "'episode'" in captured.err
    assert "Traceback" not in captured.err


def test_javascript_urls_are_not_linked(tmp_path):
    rp = _load_renderer()
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pkg["terms"][1]["url"] = "javascript:alert(1)"
    pkg["read_next"][0]["url"] = "JAVASCRIPT:alert(1)"
    pkg["episode"]["episode_url"] = "data:text/html,x"
    tainted = tmp_path / "tainted.json"
    tainted.write_text(json.dumps(pkg), encoding="utf-8")

    rc = rp.main([str(tainted), "-o", str(tmp_path)])
    assert rc == 0
    for name in ("podcast-at-a-glance.html", "annotated-transcript.html"):
        html_lower = (tmp_path / name).read_text(encoding="utf-8").lower()
        assert 'href="javascript' not in html_lower, f"{name}: javascript: URL became a live href"
        assert 'href="data:text/html' not in html_lower, f"{name}: data: URL became a live href"


def test_https_urls_still_linked(tmp_path):
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    briefing = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    assert 'href="https://example.invalid' in briefing


def test_rendered_briefing_structurally_matches_canonical_example(tmp_path):
    """examples/podcast.html is the visual contract (renderer docstring).
    The renderer re-authors the body in Python, so enforce that the load-
    bearing structural hooks of the canonical example all appear in real
    output — divergence here means gallery and reality have split."""
    import re
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    rendered = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    example = (REPO / "examples" / "podcast.html").read_text(encoding="utf-8")

    # Every id= the canonical example wires up must exist in rendered output
    # (renderer may add extras like #theme-toggle; the example is the floor).
    example_ids = set(re.findall(r'\bid="([^"]+)"', example)) - {"episode-data"}
    rendered_ids = set(re.findall(r'\bid="([^"]+)"', rendered))
    missing = example_ids - rendered_ids
    assert not missing, f"canonical ids absent from rendered output: {sorted(missing)}"

    # Every class the example's OWN <style> block targets must be used by the
    # rendered body too (shared stylesheet, re-authored body — dead classes in
    # rendered output mean structural drift).
    style = example[example.find("<style>"):example.find("</style>")]
    styled_classes = set(re.findall(r"\.([a-z][a-z0-9-]{2,})\b", style))
    rendered_classes = set(re.findall(r'class="([^"]+)"', rendered))
    rendered_class_tokens = set(t for cs in rendered_classes for t in cs.split())
    dead = {c for c in styled_classes if c not in rendered_class_tokens}
    # Allowlist: state classes toggled by JS at runtime + transcript-only chrome.
    allowed_dead = {
        # JS-toggled state classes — never present on initial render.
        "inspector-hidden",
        # Applied by the renderer only to the current view's folder tab;
        # matched via the combined "folder-tab active" token check, but kept
        # here defensively per the plan's original allowlist.
        "active",
        # Term-category dot variant (.term-row .dot.article): dot_class() emits
        # it only when the package has book/article terms; the fixture has none
        # (Concepts/People/Tools only). Data-dependent, not structural drift.
        "article",
        # Regex artifact, not a selector: "editorial.html" inside a CSS comment
        # in the example's <style> matches the \.token pattern.
        "html",
    }
    dead -= allowed_dead
    assert not dead, f"classes styled by the shared stylesheet but absent from rendered briefing: {sorted(dead)}"


def test_rendered_transcript_structurally_matches_canonical_example(tmp_path):
    """Mirror of the briefing parity test for the transcript pair:
    examples/podcast-transcript.html's ids are the floor for
    annotated-transcript.html, and every class its <style> targets must be
    live in real output. Its stylesheet is a verbatim superset that also
    carries all briefing-view rules (the pair shares one stylesheet family),
    so class liveness is checked against BOTH rendered files — briefing-only
    classes are enforced via the sibling file instead of being grandfathered
    into a 40-entry allowlist."""
    import re
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    rendered = (tmp_path / "annotated-transcript.html").read_text(encoding="utf-8")
    briefing = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    example = (REPO / "examples" / "podcast-transcript.html").read_text(encoding="utf-8")

    # Every id= the canonical transcript example wires up must exist in the
    # rendered transcript (chapter anchors included — the fixture episode
    # mirrors the canonical fictional episode by design).
    example_ids = set(re.findall(r'\bid="([^"]+)"', example)) - {"episode-data"}
    rendered_ids = set(re.findall(r'\bid="([^"]+)"', rendered))
    missing = example_ids - rendered_ids
    assert not missing, f"canonical ids absent from rendered transcript: {sorted(missing)}"

    # Class liveness across the rendered pair (shared stylesheet family).
    style = example[example.find("<style>"):example.find("</style>")]
    styled_classes = set(re.findall(r"\.([a-z][a-z0-9-]{2,})\b", style))
    rendered_class_tokens = set(
        t
        for page in (rendered, briefing)
        for cs in re.findall(r'class="([^"]+)"', page)
        for t in cs.split()
    )
    dead = {c for c in styled_classes if c not in rendered_class_tokens}
    allowed_dead = {
        # JS-toggled state classes — never present on initial render.
        "inspector-hidden", "speaker-filtered", "current",
        # Data-dependent: .turn .speaker.continued is emitted only when the
        # same speaker has consecutive turns; the fixture alternates speakers
        # and chapter breaks reset the speaker label.
        "continued",
        # Data-dependent term-category dot variant (.term-row .dot.article):
        # emitted only for book/article terms; fixture has none.
        "article",
        # Regex artifact, not a selector: ".html" filename mentions inside CSS
        # comments match the \.token pattern.
        "html",
    }
    dead -= allowed_dead
    assert not dead, f"classes styled by the transcript stylesheet but absent from rendered pair: {sorted(dead)}"


def test_page_css_is_split_and_not_duplicated(tmp_path):
    """Both pages take the example's shared CSS once. Only the briefing takes
    the briefing CSS, and renderer-side CSS targets live selectors only."""
    import re
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    briefing = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    transcript = (tmp_path / "annotated-transcript.html").read_text(encoding="utf-8")
    for page in (briefing, transcript):
        assert page.count(rp.SHARED_CSS[0]) == 1 and page.count(rp.DARK_CLASS_BLOCK) == 1
        assert page.count("#theme-toggle:focus-visible") == 1
        assert page.count("@media (max-width: 820px) { #inspector-toggle { display: none; } }") == 1
    assert rp.BRIEFING_CSS[0] in briefing and rp.BRIEFING_CSS[0] not in transcript
    assert ".takeaway-tile" in briefing and ".takeaway-tile" not in transcript
    assert not hasattr(rp, "COMMON_OVERRIDES")

    live = set()
    for page in (briefing, transcript):
        live |= set(t for cs in re.findall(r'class="([^"]+)"', page) for t in cs.split())
        live |= set(re.findall(r'\bid="([^"]+)"', page))
    tokens = set(re.findall(r"[.#]([a-zA-Z][\w-]*)", rp.TRANSCRIPT_CSS + rp.BRIEFING_OVERRIDES))
    dead = tokens - live - {"continued", "inspector-hidden", "speaker-filtered", "current"}
    assert not dead, f"renderer CSS targeting nothing in rendered output: {sorted(dead)}"


def test_transcript_tools_and_copy_prompts(tmp_path):
    import re
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    briefing = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    transcript = (tmp_path / "annotated-transcript.html").read_text(encoding="utf-8")
    # Tools live in the reading column, so the topbar is the same on both pages.
    topbar = transcript[transcript.index('<header class="topbar">'):transcript.index("</header>")]
    assert "t-search" not in topbar and 'type="search" id="t-search"' in transcript
    assert transcript.count('class="turn"') == 6 and 'id="turn-6" data-speaker="Vikram Shah" data-ts="21:40"' in transcript
    assert re.findall(r'<button type="button" data-speaker="([^"]+)"', transcript) == ["Mara Ito", "Vikram Shah"]
    assert transcript.count('class="copy-quote"') == 6 and briefing.count('class="copy-quote"') == 2
    for page, name in ((briefing, "podcast-at-a-glance.html"), (transcript, "annotated-transcript.html")):
        assert f"const ARTIFACT = '{name}';" in page and 'id="quote-out"' in page
        assert "writeClipboard(prompt)" in page and "stateJSON(state)" in page
    # The examples carry the same scripts as the renderer.
    example = (REPO / "examples" / "podcast.html").read_text(encoding="utf-8")
    assert rp.COPY_PROMPT_JS.strip() in example and rp.BRIEFING_JS.strip() in example
    assert rp.TRANSCRIPT_JS.strip() in (REPO / "examples" / "podcast-transcript.html").read_text(encoding="utf-8")


def test_one_speaker_and_reserved_anchors(tmp_path):
    import shutil
    import subprocess
    pkg = json.loads(FIXTURE.read_text())
    for turn in pkg["turns"]:
        turn["speaker"] = "Solo <Host>"
    pkg["chapters"][1]["anchor_id"] = "turn-2"
    pkg["chapters"][2]["anchor_id"] = "t-search"
    source = tmp_path / "episode.package.json"
    source.write_text(json.dumps(pkg))
    rp = _load_renderer()
    assert rp.main([str(source), "-o", str(tmp_path)]) == 0
    page = (tmp_path / "annotated-transcript.html").read_text(encoding="utf-8")
    assert "t-speaker-clear" not in page.split("<script>")[0] and 'data-speaker="Solo &lt;Host&gt;"' in page
    assert page.count('id="turn-2"') == 1 and page.count('id="t-search"') == 1
    assert 'id="chapter-2"' in page and 'id="chapter-3"' in page
    node = shutil.which("node")
    if node:
        for name in ("podcast-at-a-glance.html", "annotated-transcript.html"):
            lint = subprocess.run(
                [node, "scripts/lint-artifact.mjs", str(tmp_path / name)],
                cwd=REPO,
                capture_output=True,
                text=True,
            )
            assert lint.returncode == 0, f"{name}: {lint.stdout}{lint.stderr}"


def test_pages_carry_no_local_path(tmp_path):
    """An absolute episode_dir in the package must not reach either page."""
    rp = _load_renderer()
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pkg["episode_dir"] = "/Users/someone/podcast-output/some-episode"
    package = tmp_path / "final" / "episode.package.json"
    package.parent.mkdir()
    package.write_text(json.dumps(pkg), encoding="utf-8")
    rp.main([str(package), "-o", str(tmp_path)])
    for name in ("podcast-at-a-glance.html", "annotated-transcript.html"):
        html = (tmp_path / name).read_text(encoding="utf-8")
        assert "/Users/" not in html and "~/Reports" not in html, name
        assert '"episode_dir":"some-episode"' in html, name


def test_pages_declare_the_podcast_shape(tmp_path):
    """Rendered pages must pass the skill's own lint, which reads the shape
    from <html data-shape>."""
    rp = _load_renderer()
    rp.main([str(FIXTURE), "-o", str(tmp_path)])
    for name in ("podcast-at-a-glance.html", "annotated-transcript.html"):
        assert '<html lang="en" data-shape="podcast">' in (tmp_path / name).read_text(encoding="utf-8")


def test_every_guest_gets_a_card_row_with_their_own_bio(tmp_path):
    """Two guests: both are named, each bio comes from that person's term
    entry, and the episode description is never reused as a bio."""
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pkg["episode"]["guests"] = ["Ada Park", "Sam Rivera"]
    pkg["episode"]["description"] = "EPISODE-DESCRIPTION-MARKER"
    pkg["terms"] = list(pkg.get("terms") or []) + [
        {"category": "person", "term": "Ada Park", "notes": "Chief designer at Example Co."},
    ]
    package = tmp_path / "episode.package.json"
    package.write_text(json.dumps(pkg), encoding="utf-8")
    rp = _load_renderer()
    rp.main([str(package), "-o", str(tmp_path)])
    html_text = (tmp_path / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    cards = html_text.split('<div class="label">About the guests</div>', 1)[1].split("</section>", 1)[0]
    assert "Ada Park" in cards and "Sam Rivera" in cards
    assert "Chief designer at Example Co." in cards
    assert "EPISODE-DESCRIPTION-MARKER" not in cards


def test_pair_repeats_edits_and_rollback(tmp_path, monkeypatch):
    rp = _load_renderer()
    args = [str(FIXTURE), "-o", str(tmp_path)]
    paths = [tmp_path / name for name in ("podcast-at-a-glance.html", "annotated-transcript.html")]
    paths[1].write_text("transcript draft")
    assert rp.main(args) == 1 and not paths[0].exists()
    assert paths[1].read_text() == "transcript draft"
    assert rp.main(args + ["--replace"]) == 0
    assert rp.main(args) == 0
    for i, path in enumerate(paths):
        path.write_text(f"edited page {i}")
    before = [p.read_bytes() for p in paths]
    assert rp.main(args) == 1
    assert before == [p.read_bytes() for p in paths]
    replace = rp.os.replace

    def fail_second(src, dest):
        if dest == paths[1]:
            raise OSError("synthetic second swap failure")
        replace(src, dest)

    monkeypatch.setattr(rp.os, "replace", fail_second)
    assert rp.main(args + ["--replace"]) == 1
    assert before == [p.read_bytes() for p in paths]


def test_pair_chapter_projection_and_navigation(tmp_path):
    import re
    rp = _load_renderer()
    pkg = json.loads(FIXTURE.read_text())
    pkg["episode"]["hosts"].append("Second Host")
    pkg["private"] = "NOT-FOR-PUBLICATION"
    pkg["turns"][0]["notes"] = {"path": "/Users/synthetic/archive"}
    pkg["chapters"].extend([
        {"turn_index": 1, "title": "Café #1", "anchor_id": "ch-thesis"},
        {"turn_index": 1, "title": "Café #1", "anchor_id": "é / ?"},
        {"turn_index": 3, "title": "No timestamp"},
        {"turn_index": 500, "title": "Unmapped"},
    ])
    source = tmp_path / "episode.json"
    source.write_text(json.dumps(pkg))
    public = tmp_path / "shared"
    assert rp.main([str(source), "-o", str(tmp_path)]) == 0
    assert rp.main([str(source), "--public", "-o", str(public)]) == 0
    for path in public.glob("*.html"):
        page = path.read_text()
        private = (tmp_path / path.name).read_text()
        assert "NOT-FOR-PUBLICATION" in private and "/Users/synthetic/archive" in private
        island = json.loads(re.search(r'id="episode-data" data-scope="public-v1">(.*?)</script>', page)[1])
        assert "private" not in island and "notes" not in island["turns"][0]
        assert "NOT-FOR-PUBLICATION" not in page and "/Users/" not in page
    briefing = (public / "podcast-at-a-glance.html").read_text()
    assert "Second Host (host)" in briefing and ">Second Host</div>" in briefing
    assert "rail and search" not in briefing
    for directory, first, second in [(public, "podcast-at-a-glance.html", "annotated-transcript.html"),
                                     (REPO / "examples", "podcast.html", "podcast-transcript.html")]:
        page, transcript = [(directory / name).read_text() for name in (first, second)]
        assert f'href="{second}"' in page and f'href="{first}"' in transcript
        ids = re.findall(r'\bid="([^"]+)"', transcript)
        assert len(ids) == len(set(ids))
        targets = re.findall(r'href="#([^"]+)"', transcript)
        assert targets and all(t in ids for t in targets)
        chapter_targets = [t for t in targets if t != "main"]
        if directory == public:
            assert len(chapter_targets) == len(pkg["chapters"]) - 1
            assert re.findall(r'href="annotated-transcript.html#([^"]+)"', page) == chapter_targets


def test_public_pair_serializes_and_preserves_modes(tmp_path):
    import fcntl
    import subprocess

    out = tmp_path / "public"
    out.mkdir()
    pages = [out / name for name in ("podcast-at-a-glance.html", "annotated-transcript.html")]
    for page in pages:
        page.write_text("edited")
        page.chmod(0o600)
    with (out / ".podcast.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with subprocess.Popen([sys.executable, RENDERER, FIXTURE, "--public", "--replace", "-o", out]) as proc:
            try:
                proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                assert all(p.read_text() == "edited" for p in pages)
            else:
                raise AssertionError("writer ignored held directory lock")
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
            assert proc.wait(timeout=5) == 0
    assert [p.stat().st_mode & 0o777 for p in pages] == [0o600, 0o600]
    assert not list(tmp_path.rglob("*.prior"))


def test_rollback_keeps_competing_page_and_prior(tmp_path, monkeypatch):
    rp = _load_renderer()
    out = tmp_path / "public"
    out.mkdir()
    first = out / "podcast-at-a-glance.html"
    second = out / "annotated-transcript.html"
    first.write_text("hand edit")
    second.write_text("second")
    replace = rp.os.replace

    def clash(src, dst):
        if dst == second:
            other = tmp_path / "other"
            other.write_text("winner")
            replace(other, first)
            raise OSError("second failed")
        replace(src, dst)

    monkeypatch.setattr(rp.os, "replace", clash)
    assert rp.main([str(FIXTURE), "--public", "--replace", "-o", str(out)]) == 1
    assert first.read_text() == "winner"
    assert not list(out.rglob("*.prior"))
    assert "hand edit" in [p.read_text() for p in tmp_path.rglob("*.prior")]


def test_create_rollback_does_not_unlink_competing_page(tmp_path, monkeypatch):
    rp = _load_renderer()
    first = tmp_path / "podcast-at-a-glance.html"
    link = rp.os.link

    def clash(src, dst):
        if dst.name == "annotated-transcript.html":
            other = tmp_path / "other"
            other.write_text("winner")
            other.replace(first)
            raise OSError("second failed")
        link(src, dst)

    monkeypatch.setattr(rp.os, "link", clash)
    assert rp.main([str(FIXTURE), "-o", str(tmp_path)]) == 1
    assert first.read_text() == "winner"


def test_failed_restore_retains_private_stage(tmp_path, monkeypatch, capsys):
    rp = _load_renderer()
    out = tmp_path / "public"
    out.mkdir()
    first = out / "podcast-at-a-glance.html"
    second = out / "annotated-transcript.html"
    first.write_text("hand edit")
    second.write_text("second")
    replace = rp.os.replace

    def fail(src, dst):
        if dst == second or src.name.endswith(".prior"):
            raise OSError("device error")
        replace(src, dst)

    monkeypatch.setattr(rp.os, "replace", fail)
    assert rp.main([str(FIXTURE), "--public", "--replace", "-o", str(out)]) == 1
    assert not list(out.rglob("*.prior"))
    prior = next(tmp_path.rglob(first.name + ".prior"))
    assert prior.read_text() == "hand edit"
    assert str(prior.parent) in capsys.readouterr().err


def test_create_race_eexist_leaves_no_recovery_stage(tmp_path, monkeypatch, capsys):
    rp = _load_renderer()
    out = tmp_path / "out"
    out.mkdir()
    link = rp.os.link

    def race(src, dst):
        if dst.name == "podcast-at-a-glance.html":
            dst.write_text("winner")
            raise FileExistsError(dst.name)
        link(src, dst)

    monkeypatch.setattr(rp.os, "link", race)
    assert rp.main([str(FIXTURE), "-o", str(out)]) == 1
    assert (out / "podcast-at-a-glance.html").read_text() == "winner"
    assert "Rollback incomplete" not in capsys.readouterr().err
    assert not list(out.glob(".podcast-*"))


def test_hero_illo_renders_safe_data_uri_and_rejects_svg_or_remote(tmp_path):
    rp = _load_renderer()
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    safe_src = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    pkg["illo"] = {"src": safe_src, "caption": "An instrument on the desk.", "credit": "illo · riso"}
    src = tmp_path / "with-illo.package.json"
    src.write_text(json.dumps(pkg), encoding="utf-8")

    out = tmp_path / "pub"
    assert rp.main([str(src), "--public", "-o", str(out)]) == 0
    briefing = (out / "podcast-at-a-glance.html").read_text(encoding="utf-8")
    assert 'class="card hero-illo"' in briefing
    assert safe_src in briefing
    assert "An instrument on the desk." in briefing
    assert "illo · riso" in briefing

    # Published lint must also accept a public podcast pair carrying a safe illo.
    import shutil
    import subprocess
    node = shutil.which("node")
    if node:
        for page in (out / "podcast-at-a-glance.html", out / "annotated-transcript.html"):
            assert subprocess.run([node, "bin/og-card.mjs", str(page), "--inject"],
                                  cwd=REPO, capture_output=True, text=True).returncode == 0
        lint = subprocess.run([node, "scripts/lint-artifact.mjs", "--published",
                               str(out / "podcast-at-a-glance.html")],
                              cwd=REPO, capture_output=True, text=True)
        assert lint.returncode == 0, lint.stdout + lint.stderr

    # Unsafe SVG or remote URLs must never render into HTML and must fail --public.
    for bad in ("data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=", "https://evil.example/art.png"):
        pkg["illo"] = {"src": bad, "caption": "bad", "credit": "illo"}
        bad_src = tmp_path / "bad-illo.package.json"
        bad_src.write_text(json.dumps(pkg), encoding="utf-8")
        bad_out = tmp_path / "bad_pub"
        assert rp.main([str(bad_src), "--public", "-o", str(bad_out)]) == 1
        priv_out = tmp_path / ("priv_" + ("svg" if "svg" in bad else "url"))
        assert rp.main([str(bad_src), "-o", str(priv_out)]) == 0
        assert "hero-illo" not in (priv_out / "podcast-at-a-glance.html").read_text(encoding="utf-8")
