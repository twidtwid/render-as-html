# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.66.1"]
# ///
"""Playwright Chrome verification for right-sidebar toggles, developer widescreen order, and Duo landscape."""
from __future__ import annotations

import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

DUO_SIZES = ((382, 580), (594, 368), (669, 867), (951, 585))


def settle_layout(page):
    page.evaluate(
        "() => document.fonts.ready.then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))"
    )


def assert_no_overflow(page, label):
    settle_layout(page)
    m = page.evaluate(
        "() => ({sw: document.documentElement.scrollWidth, iw: innerWidth, cw: document.documentElement.clientWidth})"
    )
    assert m["sw"] <= m["iw"], f"{label}: scrollWidth={m['sw']} > innerWidth={m['iw']} (clientWidth={m['cw']})"


def test_sidebar_toggle(browser, cfg):
    path = Path(cfg["path"]).resolve()
    name = cfg["name"]
    rail_sel = cfg["rail"]
    main_sel = cfg["main"]
    wide_w, wide_h = cfg["wide"]
    narrow_w, narrow_h = cfg["narrow"]
    print(f"sidebar {name} wide={wide_w}x{wide_h} narrow={narrow_w}x{narrow_h}", flush=True)

    ctx = browser.new_context(viewport={"width": wide_w, "height": wide_h}, reduced_motion="reduce")
    page = ctx.new_page()
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(path.as_uri())
    page.evaluate("localStorage.clear()")
    page.reload()

    btn = page.locator("#inspector-toggle")
    rail = page.locator(rail_sel)
    main = page.locator(main_sel)

    assert btn.is_visible(), f"{name}: toggle should be visible at {wide_w}px"
    ctrl = btn.get_attribute("aria-controls")
    assert ctrl and page.locator(f"#{ctrl}").count() == 1, f"{name}: invalid aria-controls={ctrl!r}"
    assert btn.get_attribute("aria-expanded") == "true", f"{name}: expected aria-expanded=true"
    assert btn.get_attribute("aria-pressed") == "false", f"{name}: expected aria-pressed=false"
    assert rail.is_visible(), f"{name}: rail {rail_sel} should start visible"

    before_w = main.bounding_box()["width"]

    # Developer widescreen column order: diffs LEFT & WIDER than findings right sidebar
    if cfg.get("check_dev_order"):
        diff_box = main.bounding_box()
        rail_box = rail.bounding_box()
        assert diff_box["x"] < rail_box["x"], f"{name}: diffs ({diff_box}) must be left of findings ({rail_box})"
        assert diff_box["width"] > rail_box["width"], f"{name}: diffs ({diff_box}) must be wider than findings ({rail_box})"

    # 1. Click to hide sidebar
    btn.click()
    assert rail.is_hidden(), f"{name}: rail should hide after click"
    assert btn.get_attribute("aria-expanded") == "false"
    assert btn.get_attribute("aria-pressed") == "true"
    after_w = main.bounding_box()["width"]
    assert after_w > before_w + 40, f"{name}: primary content should expand ({before_w} -> {after_w})"
    assert_no_overflow(page, f"{name}: overflow when hidden")

    # 2. Reload persists hidden state from localStorage
    page.reload()
    assert rail.is_hidden(), f"{name}: hidden state must persist across reload"
    assert btn.get_attribute("aria-expanded") == "false"
    assert btn.get_attribute("aria-pressed") == "true"

    # 3. At narrow/Duo viewport below breakpoint, toggle is hidden AND stacked rail stays visible
    page.set_viewport_size({"width": narrow_w, "height": narrow_h})
    assert btn.is_hidden(), f"{name}: toggle must be hidden at {narrow_w}x{narrow_h}"
    assert rail.is_visible(), f"{name}: stacked rail must stay visible at {narrow_w}x{narrow_h} even when persisted hidden"
    assert_no_overflow(page, f"{name}: overflow at {narrow_w}x{narrow_h}")

    # 4. Return to desktop wide, click again to restore, verify reload persists open state
    page.set_viewport_size({"width": wide_w, "height": wide_h})
    assert rail.is_hidden(), f"{name}: rail should still be hidden back at {wide_w}px"
    btn.click()
    assert rail.is_visible(), f"{name}: rail should restore on second click"
    assert btn.get_attribute("aria-expanded") == "true"
    assert btn.get_attribute("aria-pressed") == "false"
    page.reload()
    assert rail.is_visible(), f"{name}: restored state must persist across reload"

    # 5. Check all 4 Duo sizes for 0px horizontal overflow
    for w, h in DUO_SIZES:
        page.set_viewport_size({"width": w, "height": h})
        assert_no_overflow(page, f"{name}: overflow at Duo {w}x{h}")

    assert not errors, f"{name}: pageerrors {errors}"
    ctx.close()


def test_duo_sticky_unstick(browser, cfg):
    path = Path(cfg["path"]).resolve()
    name = cfg["name"]
    bar_sel = cfg["bar"]
    print(f"duo-unstick {name} {bar_sel}", flush=True)

    ctx = browser.new_context(viewport={"width": 594, "height": 368}, reduced_motion="reduce")
    page = ctx.new_page()
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(path.as_uri())

    if cfg.get("unlock"):
        page.evaluate("document.body.classList.remove('locked')")

    pos = page.locator(bar_sel).first.evaluate("el => getComputedStyle(el).position")
    assert pos == "static", f"{name}: expected {bar_sel} position=static at 594x368, got {pos!r}"
    for w, h in DUO_SIZES:
        page.set_viewport_size({"width": w, "height": h})
        assert_no_overflow(page, f"{name}: overflow at Duo {w}x{h}")
    assert not errors, f"{name}: pageerrors {errors}"
    ctx.close()


def main():
    chrome = sys.argv[1]
    manifest = json.loads(Path(sys.argv[2]).read_text())
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            for item in manifest["sidebars"]:
                test_sidebar_toggle(browser, item)
            for item in manifest["unstick"]:
                test_duo_sticky_unstick(browser, item)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
