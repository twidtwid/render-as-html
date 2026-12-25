"""Standalone renderers, dispatcher parity and real Chrome publication."""
from __future__ import annotations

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
SHAPES = ("timeline", "runbook", "triage-board", "developer", "execution-log")
CHROME = (os.getenv("PHONE_CHECK_CHROME") or shutil.which("google-chrome")
          or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
SIZES = "1440x900,375x812,594x368"


def node(*args, spec=None, ok=True):
    result = subprocess.run(["node", *args], cwd=ROOT, input=json.dumps(spec) if spec else None,
                            capture_output=True, text=True, timeout=90)
    assert (result.returncode == 0) == ok, result.stdout + result.stderr
    return result.stdout


def fixture(shape):
    return json.loads((FIXTURES / f"{shape}.json").read_text())


@pytest.mark.parametrize("shape", SHAPES)
def test_stdin_scaffold_and_escaping(tmp_path, shape):
    spec = fixture(shape)
    attack = '</script><script>alert("unsafe")</script>'
    valid_png = fixture("deck-review")["slides"][2]["image"]
    spec.update(title=attack, heroAlt=attack, heroImage=valid_png)
    (tmp_path / "spec.json").write_text(json.dumps(spec))
    target = tmp_path / "report.html"
    node(f"scripts/build-{shape}.mjs", tmp_path / "spec.json", target)
    other = tmp_path / "other"
    other.mkdir()
    node("scripts/build-artifact.mjs", "--shape", shape, "-", other / target.name, spec=spec)
    html = target.read_text()
    assert html == (other / target.name).read_text()
    assert attack not in html and "&lt;/script&gt;" in html and spec["heroImage"] in html
    assert str(tmp_path) not in html and "report.html</footer>" in html
    parts = json.loads(node("scripts/extract-scaffold.mjs", shape, "--json"))["parts"]
    assert parts["css"] in html
    node(f"scripts/build-{shape}.mjs", "-", target, spec=spec, ok=False)
    assert html == target.read_text()


@pytest.mark.parametrize("shape", SHAPES)
def test_reject_unsafe_sources_before_write(tmp_path, shape):
    target = tmp_path / "report.html"
    for url in ("javascript:alert(1)", "https:///broken", "https://example.org/\npath"):
        node(f"scripts/build-{shape}.mjs", "-", target, spec=dict(fixture(shape), sourceUrl=url), ok=False)
        assert not target.exists()


@pytest.mark.parametrize("shape,path,value", [
    ("timeline", ("eras", 0, "events", 0, "date"), "2026-02-30"),
    ("timeline", ("eras", 0, "events", 0, "url"), "data:text/html,unsafe"),
    ("runbook", ("steps", 1, "commands"), [None]),
    ("runbook", ("steps", 1, "commands"), "echo nope"),
    ("triage-board", ("columns",), []),
    ("triage-board", ("cards", 1, "id"), "shelter"),
    ("triage-board", ("cards", 0, "column"), "missing"),
    ("triage-board", ("budget", "limit"), -1),
    ("developer", ("files", 0, "lines", 1, "finding", "severity"), "other"),
    ("execution-log", ("events", 0, "level"), "other"),
])
def test_invalid_shape_data(tmp_path, shape, path, value):
    spec = obj = fixture(shape)
    for part in path[:-1]:
        obj = obj[part]
    obj[path[-1]] = value
    target = tmp_path / "bad.html"
    node(f"scripts/build-{shape}.mjs", "-", target, spec=spec, ok=False)
    assert not target.exists()


@pytest.mark.skipif(not Path(CHROME).is_file(), reason="Chrome required")
def test_publish_and_interact(tmp_path):
    for shape in SHAPES:
        target = tmp_path / f"{shape}.html"
        log = node("scripts/build-artifact.mjs", "--shape", shape, "--validate", "--inject-og",
                   "--published", "--no-illo", "--sizes", SIZES, "-", target, spec=fixture(shape))
        assert all(f"viewport {size}" in log for size in SIZES.split(","))
        timing = re.search(r"Build ([\d.]+) ms · OG \+ validation ([\d.]+) ms · total ([\d.]+) ms", log)
        assert timing and all(float(n) > 0 for n in timing.groups()), log
        print(shape, timing.group())
        assert struct.unpack(">II", target.with_suffix(".og.png").read_bytes()[16:24]) == (1200, 630)
        assert target.read_text().count(f'content="{shape}.og.png"') == 2
    subprocess.run(["uv", "run", "--script", "tests/shapes_batch_a_browser.py", CHROME, tmp_path],
                   cwd=ROOT, check=True, timeout=150)


@pytest.mark.parametrize("count", [2, 3, 4, 5, 6])
def test_board_column_limits_without_meter(tmp_path, count):
    spec = fixture("triage-board")
    del spec["budget"]
    spec["columns"] = (spec["columns"] + [
        {"id": f"extra{i}", "title": f"Extra {i}"} for i in range(3)
    ])[:count]
    spec["cards"] = spec["cards"][:1]
    out = tmp_path / "board.html"
    valid = 3 <= count <= 5
    node("scripts/build-triage-board.mjs", "-", out, spec=spec, ok=valid)
    if valid:
        assert out.read_text().count('class="col"') == count
        assert "<meter" not in out.read_text()
    else:
        assert not out.exists()
