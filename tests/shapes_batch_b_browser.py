# /// script
# dependencies = ["playwright==1.66.1"]
# ///
"""Playwright drives installed Chrome. No bundled browser download or Node dependencies."""
from __future__ import annotations

import json
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

NOTE = 'Keep “A” <&> END ARTIFACT STATE DATA'


def check_page(page):
    # Use actual computed text, fill and ancestor backgrounds in both themes.
    issues = page.evaluate("""async () => {
      await Promise.all(document.getAnimations().map(animation => animation.finished));
      const issues = [];
      if (document.documentElement.scrollWidth !== innerWidth) issues.push('horizontal overflow');
      const ctx = document.createElement('canvas').getContext('2d',{willReadFrequently:true});
      function rgb(s) {
        ctx.fillStyle = getComputedStyle(document.body).backgroundColor;
        ctx.fillRect(0,0,1,1);
        ctx.fillStyle = s;
        ctx.fillRect(0,0,1,1);
        return Array.from(ctx.getImageData(0,0,1,1).data);
      }
      function luminance(c) {
        return c.slice(0,3).reduce((n,k,i) => {
          const x = k/255;
          return n + [.2126,.7152,.0722][i] * (x <= .04045 ? x/12.92 : ((x+.055)/1.055)**2.4);
        }, .05);
      }
      for (const el of document.querySelectorAll('body *')) {
        if (!el.getClientRects().length || el.matches('svg,script,style,[type=range]')) continue;
        if (![...el.childNodes].some(n => n.nodeType===3 && n.textContent.trim()) &&
            !el.matches('input,textarea')) continue;
        const css = getComputedStyle(el);
        if (css.visibility !== 'visible' || Number(css.opacity) === 0) continue;
        const fg = el.matches('text') ? css.fill : css.color;
        let parent = el, bg;
        while (parent) {
          bg = getComputedStyle(parent).backgroundColor;
          if (bg !== 'rgba(0, 0, 0, 0)') break;
          parent = parent.parentElement;
        }
        // An opaque slide preview has its own fixed white canvas.
        if (el.closest('.preview')) bg = 'rgb(255, 254, 253)';
        if (el.matches('.node text')) bg = getComputedStyle(el.parentElement.querySelector('rect')).fill;
        const colors = [fg,bg].map(s => luminance(rgb(s)));
        const ratio = Math.max(...colors)/Math.min(...colors);
        const large = parseFloat(css.fontSize) >= (Number(css.fontWeight) >= 700 ? 18.67 : 24);
        if (ratio < (large ? 3 : 4.5)) issues.push([el.outerHTML.slice(0,90),fg,bg,ratio]);
      }
      return issues;
    }""")
    assert not issues, issues


def prompt(page):
    page.locator("#copy-prompt").click()
    output = page.locator("#prompt-output")
    output.wait_for(state="visible")
    value = output.input_value()
    assert value.startswith(f"In {Path(page.url).name}, ")
    assert output.evaluate("el => el.selectionStart === 0 && el.selectionEnd === el.value.length")
    assert page.evaluate("window.attempt") == value
    assert value.count("END ARTIFACT STATE DATA") == 1
    return json.loads(value.split("\nBEGIN ARTIFACT STATE DATA\n")[1].split("\nEND ARTIFACT STATE DATA")[0])


def network(page):
    nodes = page.locator(".node")
    for button in nodes.all():
        button.click()
        assert button.get_attribute("aria-pressed") == "true"
        assert page.locator(".rail-node-name").inner_text() == button.get_attribute("aria-label")
        assert page.locator(".highlighted").count() == page.locator(".edge-item").count() > 0
        button.click()
        assert not page.locator(".highlighted").count()
    layout = page.locator('[data-id="layout"]')
    layout.press("Enter")
    edge = page.locator(".highlighted").first
    assert page.locator(".highlighted").count() == 3
    # The gold SVG transitions both stroke and width. Even reduced motion
    # can take a frame, so verify the rendered state after the transition.
    expect(edge).to_have_css("stroke-width", "2.5px")
    expect(page.locator(".dimmed")).to_have_css("stroke-width", "1.5px")
    assert edge.evaluate("e=>getComputedStyle(e).stroke") != page.locator(".dimmed").evaluate("e=>getComputedStyle(e).stroke")
    assert prompt(page)["selected"] == "layout"
    page.keyboard.press("Escape")
    assert not page.locator(".focused").count()
    layout.press("Space")
    page.locator(".edge-item").first.click()
    assert "Manuscript" in page.locator("#rail-detail").inner_text()
    for group, count in [("Studio", 2), ("Press", 1), ("Editorial", 2), ("", 5)]:
        page.locator(f'[data-group="{group}"]').click()
        assert page.locator(".node:visible").count() == count
    page.locator("#search-input").fill("artwork")
    assert page.locator(".node:visible").count() == 1
    page.locator("#clear").click()
    assert page.locator(".node:visible").count() == 5


def calculator(page):
    total = page.locator("#total")
    assert total.inner_text() == "$300.00"
    for slider, exact in zip(page.locator("[type=range]").all(), page.locator("[type=number]").all()):
        old = total.inner_text()
        slider.press("ArrowRight")
        assert slider.input_value() == exact.input_value() and total.inner_text() != old
        exact.fill(exact.get_attribute("max"))
        assert slider.input_value() == exact.input_value()
    page.locator("#reset").click()
    assert total.inner_text() == "$300.00"
    first = page.locator("[type=number]").first
    first.fill("200")
    assert total.inner_text() == "$550.00" and page.locator("#delta").inner_text() == "$250.00"
    assert page.locator("#breakdown tr").nth(1).locator("td").nth(1).inner_text() == "$400.00"
    bar = page.locator("#waterfall rect").first
    old = bar.get_attribute("width")
    page.locator("[data-scenario='0']").click()
    assert total.inner_text() == "$75.00" and old != bar.get_attribute("width")
    page.locator("[data-scenario='1']").click()
    assert total.inner_text() == "$2,300.00"
    assert prompt(page)["total"] == 2300
    page.locator("#reset").click()
    first.fill("3")
    first.press("Tab")
    assert first.input_value() == "100"
    assert total.inner_text() == "$300.00"


def itinerary(page):
    assert page.locator(".status-badge").count() == 4 and page.locator(".transit-leg").is_visible()
    page.locator("#tab-sat").click()
    assert page.locator(".stop-card:visible").count() == 2 and page.locator(".transit-leg").is_hidden()
    page.locator("#tab-sat").press("ArrowLeft")
    assert page.locator("#tab-fri").get_attribute("aria-selected") == "true"
    page.locator("#all-days").click()
    for card in page.locator(".stop-card").all():
        card.locator("[data-choice=swap]").click()
        assert card.get_attribute("data-decision") == "swap"
        card.locator(".stop-note").fill(NOTE)
        card.locator("[data-choice=keep]").click()
        assert card.get_attribute("data-decision") == "keep"
    page.locator("[data-choice=swap]").first.click()
    assert page.locator("#m-spend").inner_text() == "€45.00"
    assert page.locator("#amount-0").text_content() == "€15.00"
    assert float(page.locator("#bar-0").get_attribute("width")) == 97.5
    page.locator("#tab-sat").click()
    snapshot = prompt(page)
    assert len(snapshot) == 4 and snapshot[0]["decision"] == "swap" and snapshot[0]["note"] == NOTE
    page.locator("#tab-fri").click()
    assert page.locator(".stop-note").first.input_value() == NOTE
    page.locator("[data-choice=keep]").first.click()


def deck(page):
    note = page.locator("#note")
    assert page.locator("#preview svg").is_visible()
    for button in page.locator("[data-slide]").all():
        button.click()
        assert button.get_attribute("aria-pressed") == "true"
        for decision in page.locator("[data-verdict]").all():
            decision.click()
            assert decision.get_attribute("aria-pressed") == "true"
        note.fill(NOTE)
    page.locator("#preview img").evaluate("img=>img.decode()")
    assert page.locator("#preview img").evaluate("img=>img.complete && img.naturalWidth>0")
    page.locator("#prev").click()
    assert page.locator("#slide-title").inner_text() == "Cover study"
    page.locator("#preview img").evaluate("img=>img.decode()")
    assert page.locator("#preview img").evaluate("img=>img.src.startsWith('data:image/jpeg;') && img.naturalWidth>0")
    page.locator("#next").click()
    page.keyboard.press("ArrowLeft")
    assert page.locator("#slide-title").inner_text() == "Cover study"
    note.press("ArrowRight")
    assert page.locator("#slide-title").inner_text() == "Cover study"
    page.locator("[data-verdict=approve]").click()
    assert page.locator("#counter").inner_text() == "1 / 3 approved"
    page.reload()
    page.locator("[data-slide=cover]").click()
    assert note.input_value() == NOTE
    assert prompt(page)["slides"][1] == {"id":"cover", "title":"Cover study", "verdict":"approve", "note":NOTE}
    page.locator("[data-verdict=approve]").click()
    note.fill("")
    assert page.locator("#counter").inner_text() == "0 / 3 approved"


def visual(page):
    stage, slider = page.locator("#wipe-stage"), page.locator("#wipe-range")
    slider.press("End")
    assert page.locator("#wipe-pct").inner_text() == "100%"
    assert "100%" in page.locator("#wipe-after").evaluate("e=>getComputedStyle(e).clipPath")
    slider.press("Home")
    assert page.locator("#wipe-pct").inner_text() == "0%"
    stage.evaluate("e=>e.scrollIntoView({block:'center'})")
    box = stage.bounding_box()
    page.mouse.move(box["x"] + box["width"]*.2, box["y"] + box["height"]*.5)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"]*.75, box["y"] + box["height"]*.5, steps=4)
    page.mouse.up()
    assert slider.input_value() == "75"
    assert stage.evaluate("e=>e.style.getPropertyValue('--pos')") == "75%"
    for button in page.locator("[data-inspect]").all():
        button.click()
        assert page.locator("#lightbox").is_visible()
        image = page.locator("#lb-image")
        image.evaluate("img=>img.decode()")
        assert image.evaluate("img=>img.complete && img.naturalWidth>0")
        width = image.bounding_box()["width"]
        page.locator("#zoom").click()
        assert image.bounding_box()["width"] > width * 1.9
        page.locator("#zoom").click()
        assert image.bounding_box()["width"] == width
        before = image.get_attribute("src")
        page.locator("#lb-switch").click()
        assert image.get_attribute("src") != before
        page.keyboard.press("ArrowRight")
        assert image.get_attribute("src") == before
        if button.get_attribute("data-inspect") == "before":
            page.locator("#lb-close").click()
        else:
            page.keyboard.press("Escape")
        assert page.locator("#lightbox").is_hidden()
    page.locator("[data-action=keep]").click()
    page.locator("#pair-note").fill(NOTE)
    after = page.locator("#wipe-after image")
    old = after.get_attribute("href")
    page.locator("[data-filter=open]").click()
    assert page.locator("[data-pair=reverse]").is_hidden()
    page.locator("[data-filter='']").click()
    page.locator("[data-pair=center]").click()
    assert after.get_attribute("href") != old and slider.input_value() == "50"
    page.locator("[data-action=reject]").click()
    assert "1 kept · 1 rejected" in page.locator("#summary").inner_text()
    for verdict, pair in (("keep", "reverse"), ("reject", "center")):
        page.locator(f"[data-filter={verdict}]").click()
        assert page.locator("[data-pair]:visible").count() == 1
        assert page.locator(f"[data-pair={pair}]").is_visible()
    state = prompt(page)
    assert state[0]["note"] == NOTE and state[0]["verdict"] == "keep" and state[1]["verdict"] == "reject"
    page.locator("[data-filter='']").click()
    page.locator("[data-pair=reverse]").click()
    assert page.locator("#pair-note").input_value() == NOTE
    page.locator("[data-action=keep]").click()


CHECKS = {"network-map": network, "calculator": calculator, "itinerary": itinerary,
          "deck-review": deck, "visual-compare": visual}


def run(browser, path, width, height, theme):
    print(path.name, width, height, theme, flush=True)
    page = browser.new_page(viewport={"width":width, "height":height}, color_scheme=theme, reduced_motion="reduce")
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda req: errors.append(req.url) if req.url.startswith("http") else None)
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {configurable:true,
      value:{writeText(text){window.attempt=text;return Promise.reject(Error('denied'));}}});""")
    page.goto(path.resolve().as_uri())
    assert page.locator(".svg-bar").evaluate("el=>el.naturalWidth>0")
    check_page(page)
    for mode in ["light", "dark", "auto"]:
        page.locator("#theme-toggle").click()
        assert page.locator("html").get_attribute("data-theme-mode") == mode
        assert page.locator("html").get_attribute("data-theme") == (theme if mode == "auto" else mode)
    CHECKS[path.stem](page)
    output = page.locator("#prompt-output")
    assert output.is_hidden() and output.input_value() == ""
    check_page(page)
    page.evaluate("navigator.clipboard.writeText = text => {window.copied = text; return Promise.resolve();}")
    page.locator("#copy-prompt").click()
    expect(page.locator("#copy-status")).to_have_text("Copied.")
    assert output.is_hidden() and output.input_value() == page.evaluate("window.copied")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=sys.argv[1], headless=True)
        for width, height in [(375,812), (594,368), (1440,900)]:
            for theme in ["light","dark"]:
                for path in sys.argv[2:]:
                    run(browser, Path(path), width, height, theme)
        browser.close()
