# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.63.0"]
# ///
"""Real-browser behavior and layout checks on final hero-attached artifacts.

Verifies desktop (1440x900) and all 4 iPhone Duo viewports (382x580, 594x368,
669x867, 951x585) on final built editorial, document, and bare/captioned
comparison outputs with realistic 1200x675 hero JPEGs, plus document table-edge
alignment.
"""
from __future__ import annotations

from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

VIEWPORTS = [
    (1440, 900),
    (382, 580),
    (594, 368),
    (669, 867),
    (951, 585),
]


def check_artifact(browser, html_path: Path, shape: str, hero_sel: str, expected_w: int = 0, expected_h: int = 0) -> None:
    for w, h in VIEWPORTS:
        context = browser.new_context(viewport={"width": w, "height": h})
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(html_path.as_uri())

        # 0px horizontal overflow across desktop + all 4 Duo viewports.
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 0, f"{shape} ({html_path.name}) @ {w}x{h}: horizontal overflow {overflow}px"

        # Hero image loaded cleanly with expected natural dimensions and stays within viewport.
        dims = page.locator(hero_sel).evaluate(
            "img => ({ complete: img.complete, nw: img.naturalWidth, nh: img.naturalHeight, right: Math.round(img.getBoundingClientRect().right) })"
        )
        assert dims["complete"] and dims["nw"] > 0 and dims["nh"] > 0, (
            f"{shape} ({html_path.name}) @ {w}x{h}: hero image did not decode ({dims})"
        )
        if expected_w and expected_h:
            assert dims["nw"] == expected_w and dims["nh"] == expected_h, (
                f"{shape} ({html_path.name}) @ {w}x{h}: unexpected natural size {dims}"
            )
        assert dims["right"] <= w + 1, f"{shape} ({html_path.name}) @ {w}x{h}: hero exceeds viewport ({dims})"

        # Theme toggle is visibly rendered at top of viewport and strictly above hero art.
        toggle = page.locator("#theme-toggle")
        expect(toggle).to_be_visible()
        toggle_box = toggle.bounding_box()
        hero_box = page.locator(hero_sel).bounding_box()
        assert toggle_box and hero_box, f"{shape} @ {w}x{h}: missing bounding boxes"
        assert toggle_box["y"] >= 0 and toggle_box["y"] + toggle_box["height"] <= h, (
            f"{shape} @ {w}x{h}: #theme-toggle not in initial viewport ({toggle_box})"
        )
        assert toggle_box["y"] + toggle_box["height"] <= hero_box["y"] + 2, (
            f"{shape} @ {w}x{h}: #theme-toggle buried below hero ({toggle_box} vs {hero_box})"
        )

        # On desktop, document must NOT hijack .mobile-toc-bar.
        if shape == "document" and w >= 1200:
            mob_display = page.locator(".mobile-toc-bar").evaluate("el => getComputedStyle(el).display")
            assert mob_display == "none", f"document @ {w}x{h}: .mobile-toc-bar should stay hidden on desktop"

        # Clicking #theme-toggle genuinely switches dataset.themeMode AND computed colors.
        modes = []
        bgs = []
        for _ in range(3):
            toggle.click()
            modes.append(page.evaluate("document.documentElement.dataset.themeMode"))
            bgs.append(page.evaluate("getComputedStyle(document.body).backgroundColor"))
        assert set(modes) == {"light", "dark", "auto"}, f"{shape} @ {w}x{h}: unexpected theme cycle {modes}"
        assert bgs[modes.index("light")] != bgs[modes.index("dark")], (
            f"{shape} @ {w}x{h}: light and dark background colors identical ({bgs})"
        )

        # Post-scroll behavior: editorial topbar stays fixed when w > 820 and h > 500,
        # and unsticks to static on narrow (<=820px) or short landscape (<=500px) viewports.
        if shape == "editorial":
            page.evaluate("window.scrollTo(0, 600)")
            scrolled_box = toggle.bounding_box()
            topbar_pos = page.locator(".topbar").evaluate("el => getComputedStyle(el).position")
            if w > 820 and h > 500:
                assert topbar_pos in ("sticky", "fixed"), f"editorial @ {w}x{h}: topbar not fixed ({topbar_pos})"
                assert scrolled_box and 0 <= scrolled_box["y"] <= 80, (
                    f"editorial @ {w}x{h}: #theme-toggle not accessible after scroll ({scrolled_box})"
                )
            else:
                assert topbar_pos == "static", f"editorial @ {w}x{h}: topbar should unstick on compact viewport"

        assert not errors, f"{shape} ({html_path.name}) @ {w}x{h}: runtime JS errors: {errors}"
        context.close()


def check_document_table_alignment(browser, example_doc: Path) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.goto(example_doc.as_uri())
    edges = page.evaluate("""() => {
      const left = sel => Math.round(document.querySelector(sel).getBoundingClientRect().left);
      return {
        prose: left('.section p'),
        tools: left('.table-tools'),
        wrap: left('.table-wrap'),
      };
    }""")
    assert edges["tools"] == edges["prose"], f"table-tools misaligned: {edges}"
    assert edges["wrap"] == edges["prose"], f"table-wrap misaligned: {edges}"
    context.close()


def main() -> None:
    chrome, editorial_html, document_html, cmp_bare_html, cmp_cap_html, example_doc = sys.argv[1:7]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome)
        try:
            check_artifact(browser, Path(editorial_html), "editorial", ".hero-art img", 1200, 675)
            check_artifact(browser, Path(document_html), "document", ".doc-hero img", 1200, 675)
            check_artifact(browser, Path(cmp_bare_html), "comparison", ".svg-bar", 1200, 675)
            check_artifact(browser, Path(cmp_cap_html), "comparison", ".hero-art img", 1200, 675)
            check_document_table_alignment(browser, Path(example_doc))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
