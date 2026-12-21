# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.63.0"]
# ///
"""Test generated briefs via file URLs, including the persisted reader preference."""
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright


def check(page, url, sizes):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    rows = page.locator("#evidence-table tbody tr:visible")
    more = page.locator("#t-more")
    toggle = page.locator("#rail-toggle")
    rail = page.locator("#rail-right")
    query = page.locator("#t-filter")

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    for size in sizes.split(","):
        w, h = map(int, size.split("x"))
        page.set_viewport_size(dict(width=w, height=h))
        page.goto(url)
        fits()
        page.evaluate("window.scrollTo({top: 240, behavior: 'instant'})")
        bottom = page.locator(".topbar").evaluate("el => el.getBoundingClientRect().bottom")
        assert (bottom <= 0) == (h <= 500), (size, bottom)
        page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        assert page.locator("main > figure.hero-illo + header").count() == 1
        assert page.locator(".hero-illo img").evaluate("el => el.naturalWidth > 0 && el.width <= innerWidth")
        assert toggle.is_visible() == rail.is_visible() == (w >= 1280)
        initial = 6 if w <= 640 else 13
        expect(rows).to_have_count(initial)
        if w <= 640:
            expect(more).to_have_text("Show all 13 items")
            expect(more).to_have_attribute("aria-expanded", "false")
            assert more.bounding_box()["height"] >= 40
            more.press("Enter")
            expect(rows).to_have_count(13)
            expect(more).to_have_text("Show fewer")
            expect(more).to_have_attribute("aria-expanded", "true")
            fits()
            more.click()
            expect(rows).to_have_count(6)
        else:
            expect(more).to_be_hidden()
        query.fill("sample")
        expect(rows).to_have_count(13)
        expect(more).to_be_hidden()
        page.locator('[data-filter="x"]').click()
        expect(rows).to_have_count(7)
        page.locator("#t-clear").click()
        expect(rows).to_have_count(7)
        query.fill("item 6")
        expect(rows).to_have_count(1)
        page.locator("#filter-clear").click()
        expect(rows).to_have_count(1)
        query.fill("item 12")
        expect(rows).to_have_count(1)
        query.fill("")
        expect(rows).to_have_count(initial)
        page.locator('[data-filter="x"]').click()
        expect(rows).to_have_count(7)
        page.locator("#filter-clear").click()
        expect(rows).to_have_count(initial)
        fits()

    expect(toggle).to_have_attribute("aria-controls", "rail-right")
    def width():
        return page.locator("main").bounding_box()["width"]

    original = width()
    for theme in ("auto", "light", "dark"):
        expect(page.locator("html")).to_have_attribute("data-theme-mode", theme)
        expect(toggle).to_have_text("Hide sidebar")
        toggle.click()
        expect(rail).to_be_hidden()
        expect(toggle).to_have_attribute("aria-expanded", "false")
        expect(toggle).to_have_attribute("aria-pressed", "false")
        assert width() > original
        fits()
        page.reload()
        expect(rail).to_be_hidden()
        expect(toggle).to_have_text("Show sidebar")
        assert width() > original
        page.set_viewport_size(dict(width=382, height=580))
        expect(toggle).to_be_hidden()
        expect(page.locator(".glance-inline")).to_be_visible()
        expect(rows).to_have_count(6)
        page.set_viewport_size(dict(width=1440, height=900))
        toggle.click()
        expect(rail).to_be_visible()
        expect(toggle).to_have_attribute("aria-expanded", "true")
        assert width() == original
        expect(toggle).to_have_attribute("aria-pressed", "true")
        fits()
        page.click("#theme-toggle")
    page.set_viewport_size(dict(width=382, height=580))
    expect(rows).to_have_count(6)
    page.emulate_media(media="print")
    expect(rows).to_have_count(13)
    page.emulate_media(media="screen")
    expect(rows).to_have_count(6)
    more.click()
    query.fill("item 12")
    expect(rows).to_have_count(1)
    query.fill("")
    expect(rows).to_have_count(13)
    more.click()
    page.set_viewport_size(dict(width=641, height=580))
    expect(rows).to_have_count(13)
    page.set_viewport_size(dict(width=640, height=580))
    expect(rows).to_have_count(6)
    page.goto(Path(sys.argv[3]).as_uri())
    expect(rows).to_have_count(6)
    expect(more).to_be_hidden()
    # A blocked storage API must not prevent toggling in this tab.
    page.add_init_script("Object.defineProperty(window, 'localStorage', {get() {throw Error('blocked')}})")
    page.set_viewport_size(dict(width=1280, height=900))
    page.reload()
    toggle.click()
    expect(rail).to_be_hidden()
    toggle.click()
    expect(rail).to_be_visible()
    fits()
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=sys.argv[1])
        check(browser.new_page(reduced_motion="reduce", has_touch=True), Path(sys.argv[2]).as_uri(), sys.argv[4])
        browser.close()
