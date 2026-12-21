"""Browser regression suite for right-sidebar toggles, developer column order, and Duo unstick."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
CHROME = (os.getenv("PHONE_CHECK_CHROME") or shutil.which("google-chrome")
          or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
NODE = shutil.which("node")
browser = pytest.mark.skipif(not Path(CHROME).is_file() or not NODE, reason="Chrome and Node required")


def _build(shape: str, out: Path) -> Path:
    subprocess.run([NODE, f"scripts/build-{shape}.mjs", str(FIXTURES / f"{shape}.json"), str(out)],
                   cwd=ROOT, check=True, capture_output=True, text=True, timeout=60)
    return out


@browser
def test_right_sidebar_toggles_developer_order_and_duo_unstick(tmp_path):
    gen_net = _build("network-map", tmp_path / "network-map.html")
    gen_dev = _build("developer", tmp_path / "developer.html")
    gen_dash = _build("dashboard", tmp_path / "dashboard.html")
    gen_ed = _build("editorial", tmp_path / "editorial.html")
    gen_run = _build("runbook", tmp_path / "runbook.html")
    gen_log = _build("execution-log", tmp_path / "execution-log.html")
    gen_deck = _build("deck-review", tmp_path / "deck-review.html")

    pod_dir = tmp_path / "podcast"
    pod_dir.mkdir()
    subprocess.run([sys.executable, str(ROOT / "bin" / "render-podcast"),
                    str(FIXTURES / "episode.package.json"), "-o", str(pod_dir)],
                   cwd=ROOT, check=True, capture_output=True, text=True, timeout=60)
    gen_pod = pod_dir / "podcast-at-a-glance.html"
    gen_tr = pod_dir / "annotated-transcript.html"

    manifest = {
        "sidebars": [
            {"name": "example:network-map", "path": str(ROOT / "examples/network-map.html"),
             "rail": "#rail", "main": ".graph-area", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "built:network-map", "path": str(gen_net),
             "rail": "#rail", "main": ".graph-area", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "example:developer", "path": str(ROOT / "examples/developer.html"),
             "rail": "#findings-rail", "main": ".review-layout > :first-child",
             "wide": [1600, 900], "narrow": [1440, 900], "check_dev_order": True},
            {"name": "built:developer", "path": str(gen_dev),
             "rail": "#findings-rail", "main": ".review-layout > :first-child",
             "wide": [1600, 900], "narrow": [1440, 900], "check_dev_order": True},
            {"name": "example:dashboard", "path": str(ROOT / "examples/dashboard.html"),
             "rail": "#charts-rail", "main": ".dash-grid > .panel", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "built:dashboard", "path": str(gen_dash),
             "rail": "#charts-rail", "main": ".dash-grid > section.panel", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "example:editorial", "path": str(ROOT / "examples/editorial.html"),
             "rail": "#entity-inspector", "main": "main.center", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "built:editorial", "path": str(gen_ed),
             "rail": "#entity-inspector", "main": "main.center", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "example:podcast", "path": str(ROOT / "examples/podcast.html"),
             "rail": "#entity-inspector", "main": ".col-main", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "built:podcast", "path": str(gen_pod),
             "rail": "#entity-inspector", "main": ".col-main", "wide": [1440, 900], "narrow": [951, 585]},
            {"name": "example:podcast-transcript", "path": str(ROOT / "examples/podcast-transcript.html"),
             "rail": "#chapter-rail", "main": ".transcript-body", "wide": [1440, 900], "narrow": [669, 867]},
            {"name": "built:podcast-transcript", "path": str(gen_tr),
             "rail": "#chapter-rail", "main": ".transcript-body", "wide": [1440, 900], "narrow": [669, 867]},
        ],
        "unstick": [
            {"name": "example:runbook", "path": str(ROOT / "examples/runbook.html"), "bar": "#sticky-header"},
            {"name": "built:runbook", "path": str(gen_run), "bar": "#sticky-header"},
            {"name": "example:podcast", "path": str(ROOT / "examples/podcast.html"), "bar": ".topbar"},
            {"name": "built:podcast", "path": str(gen_pod), "bar": ".topbar"},
            {"name": "example:execution-log", "path": str(ROOT / "examples/execution-log.html"), "bar": ".topbar"},
            {"name": "built:execution-log", "path": str(gen_log), "bar": "thead th"},
            {"name": "example:deck-review", "path": str(ROOT / "examples/deck-review.html"), "bar": ".topbar", "unlock": True},
            {"name": "built:deck-review", "path": str(gen_deck), "bar": ".topbar"},
        ],
    }
    manifest_file = tmp_path / "manifest.json"
    manifest_file.write_text(json.dumps(manifest))
    subprocess.run(["uv", "run", "--script", str(ROOT / "tests/sidebar_toggles_browser.py"),
                    CHROME, str(manifest_file)], cwd=ROOT, check=True, timeout=240)
