# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.63.0"]
# ///
"""Check the actual file:// output in the system Chrome, without a browser download."""
import json
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright


def prompt(page):
    page.click("#copy-prompt")
    fallback = page.locator("#fallback")
    expect(fallback).to_be_visible()
    value = fallback.input_value()
    assert value.startswith("In " + page.locator("footer").inner_text())
    return json.loads(value.split("BEGIN ARTIFACT STATE DATA\n")[1].split("\nEND ARTIFACT STATE DATA")[0])


def hit(page, selector):
    target = page.locator(selector + "[data-hit]")
    expect(target).to_be_in_viewport()
    expect(target).to_be_focused()
    assert target.evaluate("el => getComputedStyle(el).outlineStyle") == "solid"


def timeline(page):
    expect(page.locator("time .event-timestamp").first).to_be_visible()
    assert page.locator("time").first.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    for i in (1, 0):
        page.click(f'[data-era="{i}"]')
        hit(page, f"#era-{i}")
    assert prompt(page)["selected"]["jump"] == "Trial"
    for i, count in enumerate((2, 1, 1)):
        page.click(f'[data-topic="{i}"]')
        hit(page, ".event-card")
        expect(page.locator(".event-row:visible")).to_have_count(count)
        expect(page.locator("#fallback")).to_be_hidden()
    page.click('[data-topic="all"]')
    expect(page.locator(".event-row:visible")).to_have_count(3)


def runbook(page):
    for i, box in enumerate(page.locator(".step-checkbox").all()):
        box.check()
        expect(page.locator("#step-counter")).to_have_text(f"{i + 1} of 2 complete")
    assert all(step["done"] for step in prompt(page))
    page.locator(".step-checkbox").first.uncheck()
    expect(page.locator("#fallback")).to_be_hidden()
    for block in page.locator(".code-block-wrap").all():
        block.locator("button").click()
        expect(block.locator("textarea")).to_have_value(block.locator("code").text_content())


def search(page, query, count):
    page.keyboard.press("/")
    expect(page.locator("#query")).to_be_focused()
    page.fill("#query", query)
    expect(page.locator("mark:visible")).to_have_count(count)
    page.keyboard.press("Escape")
    expect(page.locator("mark")).to_have_count(0)
    page.fill("#query", "no such entry")
    expect(page.locator("#matches")).to_contain_text("0 of")
    page.click("#clear")
    expect(page.locator("#query")).to_have_value("")


def triage(page):
    card = page.locator('[data-id="signs"]')
    now = page.locator('[data-col="now"]')
    search(page, "shelter", 1)
    card.locator("select").select_option("now")
    expect(now.locator(".col-count")).to_have_text("2")
    expect(page.locator("#spent")).to_have_text("7 / 6 over budget")
    card.locator("textarea").fill("Review <b>next</b>")
    page.fill("#query", "roof")
    state = prompt(page)
    assert any(c["id"] == "signs" and c["column"] == "now" and c["note"] == "Review <b>next</b>"
               for c in state["cards"])
    page.click("#reset")
    expect(page.locator("#fallback")).to_be_hidden()
    expect(page.locator("#query")).to_have_value("")
    expect(card.locator("textarea")).to_have_value("")
    expect(page.locator("#spent")).to_have_text("4 / 6")
    page.click("#undo")
    expect(card.locator("textarea")).to_have_value("Review <b>next</b>")
    page.click("#undo")
    expect(card.locator("textarea")).to_have_value("")
    page.click("#undo")
    expect(card.locator("select")).to_have_value("next")
    expect(page.locator("#undo")).to_be_disabled()
    if page.viewport_size["width"] == 1440:
        card.locator("h3").drag_to(now.locator(".col-body"))
        expect(now.locator(".col-count")).to_have_text("2")
        expect(card.locator("select")).to_have_value("now")
        page.click("#undo")
        expect(now.locator(".col-count")).to_have_text("1")


def developer(page):
    for i, link in enumerate(page.locator(".rail-file").all()):
        link.click()
        hit(page, f"#file-{i}")
    for level in ("critical", "warning", "nit"):
        page.click(f'[data-filter="{level}"]')
        expect(page.locator(".finding-card:visible")).to_have_count(1)
        expect(page.locator(".annotation:visible")).to_have_count(1)
        link = page.locator(".finding-card:visible a")
        link.click()
        hit(page, link.get_attribute("href"))
        assert prompt(page)["filter"] == level
    page.click('[data-filter="all"]')
    expect(page.locator(".finding-card:visible")).to_have_count(3)
    expect(page.locator("#fallback")).to_be_hidden()


def log(page):
    search(page, "[WEST]", 2)
    for level in ("ok", "error", "warn", "info"):
        page.click(f'[data-filter="{level}"]')
        expect(page.locator("tbody tr:visible")).to_have_count(1)
        expect(page.locator(".pill:visible")).to_have_text(level)
    page.fill("#query", "[west]")
    expect(page.locator("mark:visible")).to_have_count(1)
    assert prompt(page) == {"filter": "info", "query": "[west]"}
    page.click('[data-filter="all"]')
    expect(page.locator("#fallback")).to_be_hidden()
    expect(page.locator("mark:visible")).to_have_count(2)


def main(browser):
    checks = {"timeline": timeline, "runbook": runbook, "triage-board": triage,
              "developer": developer, "execution-log": log}
    for w, h in ((375, 812), (594, 368), (1440, 900)):
        page = browser.new_page(viewport={"width": w, "height": h}, color_scheme="dark")
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true})")
        for shape, check in checks.items():
            print(shape, w, flush=True)
            page.goto((Path(sys.argv[2]) / f"{shape}.html").as_uri())
            for theme in ("light", "dark", "auto"):
                page.click("#theme-toggle")
                expect(page.locator("html")).to_have_attribute("data-theme-mode", theme)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            check(page)
            # Exercise the successful copy path after testing denied clipboard access.
            page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async text => { window.copied = text; }}
            })""")
            page.click("#copy-prompt")
            expect(page.locator("#copy-status")).to_have_text("Copied.")
            assert page.evaluate("window.copied").startswith(f"In {shape}.html,")
            expect(page.locator("#fallback")).to_be_hidden()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors
        page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=sys.argv[1])
        main(browser)
        browser.close()
