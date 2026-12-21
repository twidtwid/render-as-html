"""Five first-render paths, validated with the same Chrome used for publication."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
SHAPES = ("network-map", "calculator", "itinerary", "deck-review", "visual-compare")
NODE = shutil.which("node")
CHROME = os.getenv("PHONE_CHECK_CHROME") or shutil.which("google-chrome") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
browser = pytest.mark.skipif(not Path(CHROME).is_file(), reason="Chrome required")
pytestmark = pytest.mark.skipif(not NODE, reason="Node required")


def spec(shape):
    return json.loads((FIXTURES / f"{shape}.json").read_text())


def node(*args, data=None, ok=True):
    result = subprocess.run([NODE, *args], cwd=ROOT, text=True, capture_output=True,
                            input=json.dumps(data) if data is not None else None, timeout=90)
    assert (result.returncode == 0) == ok, result.stdout + result.stderr
    return result.stdout


@pytest.mark.parametrize("shape", SHAPES)
def test_gold_first_render_and_stdin(shape, tmp_path):
    page = tmp_path / "fresh.html"
    via = tmp_path / "nested" / page.name
    via.parent.mkdir()
    node(f"scripts/build-{shape}.mjs", FIXTURES / f"{shape}.json", page)
    node("scripts/build-artifact.mjs", "--shape", shape, "-", via, data=spec(shape))
    html = page.read_text()
    assert html == via.read_text()
    assert f'data-shape="{shape}"' in html and '<link rel="icon" href="data:,">' in html
    assert 'const ARTIFACT_PATH = "fresh.html"' in html and str(tmp_path) not in html
    assert re.search(r'<footer[^>]*><span>fresh\.html</span>', html)
    parts = json.loads(node("scripts/extract-scaffold.mjs", shape, "--json"))["parts"]
    assert all(value in html for value in parts.values())
    for shared in ("state", "clipboard"):
        assert (ROOT / f"scripts/shared/{shared}.js").read_text().strip() in html
    node("scripts/lint-artifact.mjs", page)
    node(f"scripts/build-{shape}.mjs", "-", page, data=spec(shape), ok=False)
    assert page.read_text() == html


@pytest.mark.parametrize("shape", SHAPES)
def test_plain_text_and_hero(shape, tmp_path):
    payload = spec(shape)
    hostile = '</script><script>alert("raw")</script>'
    payload.update(title=hostile, heroAlt=hostile, heroImage=spec("deck-review")["slides"][2]["image"])
    field, key = {"calculator": ("inputs", "label"), "itinerary": ("days", "title"),
                  "network-map": ("nodes", "label"), "visual-compare": ("pairs", "title"),
                  "deck-review": ("slides", "body")}[shape]
    payload[field][0][key] = hostile
    page = tmp_path / "safe.html"
    node(f"scripts/build-{shape}.mjs", "-", page, data=payload)
    html = page.read_text()
    assert hostile not in html and "&lt;/script&gt;" in html
    assert f'<img class="svg-bar" src="{payload["heroImage"]}"' in html
    jpeg = spec("deck-review")["slides"][1]["image"]
    (tmp_path / "cover.jpg").write_bytes(base64.b64decode(jpeg.split(",")[1]))
    payload["heroImage"] = "cover.jpg"
    file = tmp_path / "input.json"
    file.write_text(json.dumps(payload))
    local = tmp_path / "local.html"
    node(f"scripts/build-{shape}.mjs", file, local)
    assert jpeg in local.read_text() and "cover.jpg" not in local.read_text()
    payload[field].append(payload[field][0])
    rejected = tmp_path / "rejected.html"
    node(f"scripts/build-{shape}.mjs", "-", rejected, data=payload, ok=False)
    assert not rejected.exists()


@pytest.mark.parametrize("shape,path,value", [
    ("network-map", ("nodes", 0, "url"), "javascript:alert(1)"),
    ("network-map", ("edges", 0, "to"), "unknown"),
    ("network-map", ("nodes",), [dict(id=str(i), label=str(i)) for i in range(31)]),
    ("network-map", ("edges",), [{"from": "layout", "to": "proof"}] * 31),
    ("calculator", ("breakdown", 0, "factors"), ["unknown"]),
    ("calculator", ("breakdown", 0, "weight"), "alert(1)"),
    ("calculator", ("inputs", 0, "value"), 91),
    ("calculator", ("presets", 0, "values"), {"copies": 999}),
    ("calculator", ("inputs", 0, "step"), 0),
    ("calculator", ("breakdown", 1, "factors"), ["copies"]),
    ("calculator", ("presets", 1, "values"), {"copies": 10}),
    ("itinerary", ("days", 0, "items", 0, "url"), "https://" + "name:pass" + "@example.org"),
    ("itinerary", ("days", 0, "items", 0, "status"), "__proto__"),
    ("itinerary", ("days", 0, "items", 0, "cost"), -20),
    ("itinerary", ("days", 1, "items", 0, "id"), "tour"),
    ("deck-review", ("slides", 1, "image"), "data:image/jpeg;base64,AAAA"),
    ("deck-review", ("slides", 1, "alt"), ""),
    ("deck-review", ("slides", 1, "image"), spec("deck-review")["slides"][2]["image"].replace("png", "jpeg")),
    ("visual-compare", ("pairs", 1, "after", "image"), "data:image/svg+xml;base64,AAAA"),
    ("visual-compare", ("pairs", 0, "before", "image"), "https://example.org/image.png"),
    ("visual-compare", ("pairs", 0, "after", "image"), "data:image/png;base64,iVBORw0KGgo="),
    *[(s, ("heroImage",), "data:image/png;base64,AAAA") for s in SHAPES],
])
def test_invalid_specs_fail_closed(tmp_path, shape, path, value):
    payload = item = spec(shape)
    for key in path[:-1]:
        item = item[key]
    item[path[-1]] = value
    page = tmp_path / "invalid.html"
    node("scripts/build-artifact.mjs", "--shape", shape, "-", page, data=payload, ok=False)
    assert not page.exists()


@browser
@pytest.mark.parametrize("shape", SHAPES)
def test_validate_published_og_and_timing(tmp_path, shape):
    page = tmp_path / f"{shape}.html"
    sizes = ("1440x900", "375x812", "594x368")
    log = node("scripts/build-artifact.mjs", "--shape", shape, "--validate", "--inject-og",
               "--published", "--sizes", ",".join(sizes), "--no-illo", "-", page, data=spec(shape))
    assert all(f"viewport {size}" in log for size in sizes)
    assert "WARN" not in log and "⚠" not in log
    timing = re.search(r"Build ([\d.]+) ms · OG \+ validation ([\d.]+) ms · total ([\d.]+) ms", log)
    build, validate, total = map(float, timing.groups())
    assert 0 < build < 1000 and validate > 0 and abs(total - build - validate) < .005
    assert re.search(r"OG capture [\d.]+ ms", log)
    card = page.with_suffix(".og.png")
    assert struct.unpack(">II", card.read_bytes()[16:24]) == (1200, 630)
    assert page.read_text().count(f'content="{card.name}"') == 2
    node("scripts/lint-artifact.mjs", "--published", page)


@browser
def test_validation_flags_pass_through(tmp_path):
    payload = spec("itinerary")
    payload["subtitle"] = "Internal " + ".".join(map(str, [10, 3, 2, 1]))
    page = tmp_path / "flagged.html"
    args = ["scripts/build-artifact.mjs", "--shape", "itinerary", "--longform", "--published",
            "--sizes", "594x368,1440x900"]
    node(*args, "-", page, data=payload, ok=False)
    assert not page.with_suffix(".og.png").exists()
    allowed = tmp_path / "allowed.html"
    log = node(*args, "--allow-sensitive", "private network", "-", allowed, data=payload)
    assert "viewport 594x368" in log and "viewport 1440x900" in log and "viewport 375x812" not in log
    assert "sensitivity override active" in log
    # A compact calculator must still honor the long-form size floor.
    out = node("scripts/build-artifact.mjs", "--shape", "calculator", "--validate", "--longform",
               "-", tmp_path / "small.html", data=spec("calculator"), ok=False)
    assert "long-form floor" in out


@browser
def test_chrome_controls_and_contrast(tmp_path):
    pages = []
    for shape in SHAPES:
        page = tmp_path / f"{shape}.html"
        payload = spec(shape)
        payload.update(heroImage=spec("deck-review")["slides"][2]["image"], heroAlt="Sample mark")
        node("scripts/build-artifact.mjs", "--shape", shape, "-", page, data=payload)
        pages.append(page)
    subprocess.run(["uv", "run", "tests/shapes_batch_b_browser.py", CHROME, *pages],
                   cwd=ROOT, check=True, timeout=240)
