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
    transcript_example = (REPO / "examples" / "podcast-transcript.html").read_text(encoding="utf-8")
    copy_function = rp.COPY_PROMPT_JS[rp.COPY_PROMPT_JS.index("function copyPrompt"):].strip()
    assert copy_function in transcript_example and rp.TRANSCRIPT_JS.strip() in transcript_example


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
        html = (tmp_path / name).read_text(encoding="utf-8")
        assert '<html lang="en" data-shape="podcast" data-builder="render-as-html"' in html


def test_every_guest_appears_in_masthead_and_terms_without_duplicate_bio_card(tmp_path):
    """Two guests: both appear in the masthead strip, their bio appears in
    the People terms list with no redundant bottom profile-card, and the
    episode description is never reused as a bio."""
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
    masthead = html_text[html_text.index('<header class="masthead">'):html_text.index("</header>", html_text.index('<header class="masthead">'))]
    aside = html_text[html_text.index('<aside class="col-inspector"'):html_text.index("</aside>")]
    assert "Ada Park" in masthead and "Sam Rivera" in masthead
    assert "Chief designer at Example Co." in aside
    assert "profile-card" not in html_text
    assert "EPISODE-DESCRIPTION-MARKER" not in aside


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
    assert '<li class="person-pill" data-role="host"><span class="role-tag">Host</span>Second Host</li>' in briefing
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
            # The chapter map lists every mapped chapter twice (SVG segment, then
            # pill), both in transcript order, and nothing else links a chapter.
            links = re.findall(r'href="annotated-transcript.html#([^"]+)"', page)
            segments = re.findall(r'<a class="chapter-seg" href="annotated-transcript.html#([^"]+)"', page)
            pills = re.findall(r'<a class="chapter-pill" href="annotated-transcript.html#([^"]+)"', page)
            assert segments == pills and links == segments + pills
            assert sorted(pills) == sorted(chapter_targets)
            assert pills[:3] == ["ch-thesis", "chapter-4", "chapter-5"]  # turn order, ties in package order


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
    assert "illo-credit" not in briefing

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


# ── Rich briefing: masthead, chapter map, pins, filters, composer ──────────

BANNED_CHROME = (
    "Copy turn", "audio navigation", "overflow: auto", "max-height: 360px", "TOPIC LENSES", "Topic Lenses",
    "Conversation arc", "CONVERSATION ARC", "Who's talking", "WHO'S TALKING", "AT A GLANCE", "Speaker share",
    "Built for",
)
TINY_PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="


def _render(work, pkg=None):
    """Render the fixture (or a changed copy) into work/out. Returns (module, briefing, transcript)."""
    rp = _load_renderer()
    work.mkdir(parents=True, exist_ok=True)
    source = FIXTURE
    if pkg is not None:
        source = work / "episode.package.json"
        source.write_text(json.dumps(pkg), encoding="utf-8")
    out = work / "out"
    assert rp.main([str(source), "-o", str(out)]) == 0
    return rp, (out / "podcast-at-a-glance.html").read_text(encoding="utf-8"), \
        (out / "annotated-transcript.html").read_text(encoding="utf-8")


def test_no_banned_chrome_strings(tmp_path):
    _, briefing, transcript = _render(tmp_path)
    pages = {
        "podcast-at-a-glance.html": briefing,
        "annotated-transcript.html": transcript,
        "examples/podcast.html": (REPO / "examples/podcast.html").read_text(encoding="utf-8"),
        "examples/podcast-transcript.html": (REPO / "examples/podcast-transcript.html").read_text(encoding="utf-8"),
        "bin/render-podcast": RENDERER.read_text(encoding="utf-8"),
    }
    for name, text in pages.items():
        for banned in BANNED_CHROME:
            assert banned not in text, f"{name}: banned chrome string {banned!r}"


def test_masthead_sits_above_the_grid(tmp_path):
    _, briefing, _ = _render(tmp_path)
    start = briefing.index('<header class="masthead">')
    masthead = briefing[start:briefing.index("</header>", start)]
    assert start < briefing.index('<div class="studio">')
    assert '<p class="kicker">Files of Record (fictional) · 2026-04-12 · 47 min</p>' in masthead
    assert "<h1>The instrument you keep</h1>" in masthead and briefing.count("<h1") == 1
    assert '<p class="summary">A fictional episode' in masthead
    assert '<li class="person-pill" data-role="host"><span class="role-tag">Host</span>Mara Ito</li>' in masthead
    assert '<li class="person-pill" data-role="guest"><span class="role-tag">Guest</span>Vikram Shah</li>' in masthead
    # The old left rail is gone: main column and inspector only.
    assert "col-episode" not in briefing and "episode-hero" not in briefing


def test_long_title_and_missing_fields_degrade_cleanly(tmp_path):
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pkg["episode"]["short_title"] = "A very long episode title that keeps going well past sixty-four characters in all"
    for key in ("hosts", "guests", "description", "published_at", "duration_seconds", "podcast_title"):
        pkg["episode"].pop(key, None)
    _, briefing, _ = _render(tmp_path, pkg)
    assert "<h1 data-long>" in briefing
    for absent in ('class="kicker"', 'class="summary"', 'class="people-strip"', 'class="card profile-card"',
                   'class="chapter-axis"'):
        assert absent not in briefing, absent


def test_thesis_card_and_illo_showcase(tmp_path):
    _, briefing, _ = _render(tmp_path / "plain")
    showcase = briefing[briefing.index('<div class="showcase">'):briefing.index('<section class="card chapter-map">')]
    assert '<section class="card thesis-card">' in showcase and "hero-illo" not in briefing
    example = (REPO / "examples/podcast.html").read_text(encoding="utf-8")
    thesis_rule = example[example.index(".thesis-card {"):example.index("}", example.index(".thesis-card {"))]
    assert "border-left: 4px solid var(--accent);" in thesis_rule
    # With an illo the two sit side by side from 821px. Without one there is no second column.
    side_by_side = "@media (min-width: 821px) { .showcase { grid-template-columns:"
    assert side_by_side not in briefing
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pkg["illo"] = {"src": TINY_PNG}
    _, with_illo, _ = _render(tmp_path / "illo", pkg)
    assert side_by_side in with_illo
    assert with_illo.index('<section class="card thesis-card">') < with_illo.index('<figure class="card hero-illo">') \
        < with_illo.index('<section class="card chapter-map">')


def test_chapter_map_is_proportional_and_deterministic(tmp_path):
    import re
    rp = _load_renderer()
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pkg["turns"] = pkg["turns"] + pkg["turns"]            # 12 turns
    pkg["chapters"][1]["turn_index"] = 1                   # spans: 1, 3 and 8 turns
    card = rp.render_chapter_map(pkg, "47 min")
    assert card == rp.render_chapter_map(pkg, "47 min")
    assert [span["turns"] for span in rp.chapter_spans(pkg)] == [1, 3, 8]
    rects = [(float(x), float(w)) for x, w in re.findall(r'<rect x="([\d.]+)" y="0" width="([\d.]+)" height="40"/>', card)]
    widths = [w for _, w in rects]
    assert len(rects) == 3 and widths[0] < widths[1] < widths[2]
    assert abs(widths[2] / widths[1] - 8 / 3) < 0.01
    assert abs(rects[-1][0] + widths[-1] - 1000) < 0.2    # the bar is filled edge to edge
    assert all(abs(b[0] - (a[0] + a[1]) - 4) < 0.11 for a, b in zip(rects, rects[1:]))
    assert 'data-readout="02 · Apps vs instruments · 08:30 · 3 turns"' in card
    assert 'aria-label="Chapter 1: The thesis, 00:00, 1 turn"' in card
    assert '<a class="chapter-pill" href="annotated-transcript.html#ch-roundtrip" data-chapter="3">' in card
    assert '<div class="chapter-axis"><span>00:00</span><span>47 min</span></div>' in card
    assert "3 chapters · 12 turns" in card
    # A chapter with no turns of its own still gets a visible, selectable segment.
    pkg["chapters"].append({"turn_index": 1, "title": "Same turn", "anchor_id": "ch-same"})
    tiny = rp.render_chapter_map(pkg)
    assert min(float(w) for w in re.findall(r'width="([\d.]+)" height="40"', tiny)) >= 30
    # No mapped chapter: no card, and the page still renders.
    pkg["chapters"] = []
    assert rp.render_chapter_map(pkg) == ""
    _, briefing, _ = _render(tmp_path, pkg)
    assert 'class="card chapter-map"' not in briefing and 'id="composer"' in briefing


def test_takeaways_lead_in_and_pins():
    rp = _load_renderer()
    assert rp.split_lead("Memory is the moat. Teams that keep one file recover faster.") == \
        ("Memory is the moat.", "Teams that keep one file recover faster.")
    assert rp.split_lead("Ship the file: a link beats a screenshot.") == ("Ship the file:", "a link beats a screenshot.")
    for whole in (
        "One sentence only, with nothing after it.",
        "Costs fell a lot, e.g. Storage dropped by half in a year.",
        "Per researcher M. Sato the format matters more than the content.",
        "Yes. No.",                                        # too short to stand alone
        "Version 2.5 shipped without the export step",
    ):
        assert rp.split_lead(whole) == ("", whole), whole
    html = rp.render_takeaways(["Memory is the moat. Teams <win>.", {"takeaway": "Plain one."}])
    assert html.count('class="takeaway-tile"') == 2
    assert "<p><strong>Memory is the moat.</strong> Teams &lt;win&gt;.</p>" in html
    assert "<p>Plain one.</p>" in html
    assert 'class="pin-btn" data-pin="takeaway:2" aria-pressed="false" aria-label="Pin takeaway 2">+ pin</button>' in html


def test_claims_topic_filter_needs_two_topics():
    rp = _load_renderer()
    claims = [{"topic": "A & B", "claim": "x", "evidence": "e"}, {"topic": "C", "claim": "y"}, {"topic": "A & B", "claim": "z"}]
    row, cards = rp.render_claims(claims)
    assert 'class="chip-row claim-filter"' in row
    assert 'data-topic="" aria-pressed="true">All <span class="count">3</span>' in row
    assert 'data-topic="A &amp; B" aria-pressed="false">A &amp; B <span class="count">2</span>' in row
    assert cards.count('class="claim-card"') == 3 and cards.count('data-topic="A &amp; B"') == 2
    assert cards.count('class="copy-quote"') == 3 and 'data-pin="claim:3"' in cards
    assert '<p class="evidence"><strong>Evidence:</strong> e</p>' in cards and cards.count('class="evidence"') == 1
    row, cards = rp.render_claims([{"topic": "Only", "claim": "x"}, {"topic": "Only", "claim": "y"}])
    assert row == "" and cards.count('class="claim-card"') == 2


def test_entity_inspector_search_chips_and_bar(tmp_path):
    import re
    pkg = json.loads(FIXTURE.read_text(encoding="utf-8"))
    pkg["terms"] += [
        {"category": "company", "name": "Example Co", "notes": "n"},
        {"category": "organization", "name": "Example Org", "notes": "n"},
        {"category": "book", "name": "A Book", "notes": "n"},
        {"category": "article", "name": "An Article", "notes": "n"},
        {"category": "unknown-kind", "name": "Odd", "notes": "n"},
    ]
    _, briefing, _ = _render(tmp_path / "all", pkg)
    aside = briefing[briefing.index('<aside class="col-inspector"'):briefing.index("</aside>")]
    assert '<input type="search" id="term-search"' in aside and 'aria-label="Search terms"' in aside
    chip = r'class="chip" data-cat="([a-z]+)" aria-pressed="(true|false)">([^<]+) <span class="count">(\d+)</span>'
    assert re.findall(chip, aside) == [
        ("all", "true", "All", "9"), ("person", "false", "People", "1"), ("organization", "false", "Organizations", "2"),
        ("concept", "false", "Concepts", "2"), ("tool", "false", "Tools", "2"), ("reading", "false", "Books &amp; articles", "2"),
    ]
    bar = re.search(r'<svg class="cat-bar"[^>]*aria-label="([^"]+)">(.*?)</svg>', aside, re.S)
    assert bar[1] == "Terms by category: 1 People, 2 Organizations, 2 Concepts, 2 Tools, 2 Books &amp; articles"
    assert re.findall(r'<rect data-cat="([a-z]+)"', bar[2]) == ["person", "organization", "concept", "tool", "reading"]
    assert re.findall(r'<p class="group-label">([^<]+)</p>', aside) == [
        "People", "Organizations", "Concepts", "Tools", "Books &amp; articles"]
    assert re.findall(r'data-pin="term:(\d+)"', aside) == [str(n) for n in range(1, 10)]
    # Read-next follows the inspector card in the same rail (no redundant profile-card).
    assert aside.index('id="term-search"') < aside.index('class="next-list"')
    assert 'class="card profile-card"' not in aside
    # Only groups with terms get a chip.
    _, plain, _ = _render(tmp_path / "plain")
    assert re.findall(r'class="chip" data-cat="([a-z]+)"', plain) == ["all", "person", "concept", "tool"]


def test_composer_markup_and_script_contract(tmp_path):
    import re
    rp, briefing, transcript = _render(tmp_path)
    main = briefing[briefing.index('<div class="col-main">'):briefing.index('<aside class="col-inspector"')]
    composer = main[main.index('<section class="card composer" id="composer"'):]
    assert composer.count("<section") == 1                 # the composer is the last card of the main column
    assert re.findall(r'data-preset="([^"]+)"', composer) == ["Deep-dive", "Fact-check", "Action plan", "Write memo"]
    for needle in ('<ul class="pin-tray" id="pin-tray"', 'id="pin-empty"', '<textarea class="composer-note" id="composer-note"',
                   '<label class="composer-label" for="composer-note">', 'id="composer-copy">Copy follow-up prompt</button>',
                   'id="composer-clear" hidden>'):
        assert needle in composer, needle
    assert '<a class="composer-jump" id="composer-jump" href="#composer" hidden>' in briefing
    assert '<template id="pin-chip-template"><li class="pin-chip">' in briefing
    assert "composer" not in transcript and "pin-btn" not in transcript
    js = rp.BRIEFING_JS
    # One prompt through the shared helper: single-line state JSON, fallback only on a clipboard error.
    assert "copyPrompt(copy, 'write a follow-up from these pinned briefing items.'" in js
    assert "function copyPrompt(button, action, state, request)" in rp.COPY_PROMPT_JS
    assert r"'BEGIN ARTIFACT STATE DATA\n' + stateJSON(state) + '\nEND ARTIFACT STATE DATA" in rp.COPY_PROMPT_JS
    assert rp.COPY_PROMPT_JS.count("out.hidden = false") == 1
    assert rp.COPY_PROMPT_JS.index(".catch(") < rp.COPY_PROMPT_JS.index("out.hidden = false")
    # Storage is always guarded.
    lines = [line.strip() for line in js.splitlines() if "localStorage." in line]
    assert len(lines) == 2 and all(line.startswith("try {") and line.endswith("catch (e) {}") for line in lines)
    # '/' focuses the term search, Escape clears it.
    assert "event.key !== '/'" in js and "event.key === 'Escape'" in js and "field.focus()" in js
    # Every id the script looks up exists in the page.
    wanted = re.findall(r"getElementById\('([^']+)'\)", js)
    assert len(wanted) >= 8 and all(f'id="{name}"' in briefing for name in wanted)


def _contrast(a: str, b: str) -> float:
    def lum(hex_color):
        channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, bl = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_pressed_controls_keep_aa_contrast_on_hover():
    """Regression: hovering a pressed speaker chip gave accent text on the ink
    ground (#8a3a1a on #1a1815, 2.28:1). A pressed control keeps paper text on
    hover, on a ground that meets WCAG AA in light and in dark."""
    import re
    rp = _load_renderer()
    example = (REPO / "examples/podcast.html").read_text(encoding="utf-8")
    transcript_example = (REPO / "examples/podcast-transcript.html").read_text(encoding="utf-8")
    light = dict(re.findall(r"--([a-z0-9-]+):(#[0-9a-f]{6})", example[example.index(":root {"):example.index("--font-serif")]))
    dark = dict(re.findall(r"--([a-z0-9-]+):(#[0-9a-f]{6})", rp.DARK_CLASS_BLOCK))
    assert round(_contrast("#8a3a1a", "#1a1815"), 2) == 2.28        # the measured bug
    rules = {
        '.t-tools button[aria-pressed="true"]:hover:enabled': (rp.TRANSCRIPT_CSS, transcript_example),
        '.chip[aria-pressed="true"]:hover': (example,),
        '.pin-btn[aria-pressed="true"]:hover': (example,),
    }
    for selector, sheets in rules.items():
        for sheet in sheets:
            body = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", sheet)
            assert body, selector
            color = re.search(r"(?<![-\w])color:\s*var\(--([a-z0-9-]+)\)", body[1])[1]
            ground = re.search(r"background:\s*var\(--([a-z0-9-]+)\)", body[1])[1]
            assert color == "paper" and "opacity" not in body[1]
            for theme in (light, dark):
                assert _contrast(theme[color], theme[ground]) >= 4.5, (selector, ground)
    # The plain hover rule still sets accent text; the pressed rule outranks it.
    assert ".t-tools button:hover:enabled { border-color: var(--accent); color: var(--accent); }" in rp.TRANSCRIPT_CSS

