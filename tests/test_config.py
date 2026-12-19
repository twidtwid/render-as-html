"""Tests for scripts/config.mjs — publish destination and illo defaults/env overrides."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")


def _run(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    full_env = {
        k: v for k, v in os.environ.items()
        if not k.startswith("RENDER_AS_HTML_")
    }
    if env:
        full_env.update(env)
    return subprocess.run(
        [NODE, "scripts/config.mjs", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        env=full_env,
    )


def test_defaults_without_config_file(tmp_path: Path):
    cfg = tmp_path / "missing.json"
    r = _run("show", "--json", env={"RENDER_AS_HTML_CONFIG": str(cfg)})
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["config_exists"] is False
    assert data["destination"] == "local"
    assert data["requires_public_scan"] is False
    assert data["illo"] == {"enabled": True, "character": "cadence"}
    assert data["sources"]["illo.enabled"] == "default"
    assert data["sources"]["illo.character"] == "default"


@pytest.mark.parametrize("dest,expected_public", [
    ("local", False),
    ("tailscale-internal", False),
    ("tailscale-funnel", True),
    ("ht-ml.app", True),
    ("fly-sprite", True),
    ("cloudflare-pages", True),
    ("github-pages", True),
])
def test_all_seven_destinations_supported_and_custom_rejected(tmp_path: Path, dest: str, expected_public: bool):
    cfg = tmp_path / "config.json"
    r = _run("init", "--destination", dest, env={"RENDER_AS_HTML_CONFIG": str(cfg)})
    assert r.returncode == 0, r.stderr
    r2 = _run("show", "--json", env={"RENDER_AS_HTML_CONFIG": str(cfg)})
    assert r2.returncode == 0
    data = json.loads(r2.stdout)
    assert data["destination"] == dest
    assert data["requires_public_scan"] is expected_public

    bad = _run("init", "--destination", "custom", env={"RENDER_AS_HTML_CONFIG": str(cfg)})
    assert bad.returncode == 2
    assert "Unknown destination" in bad.stderr


def test_env_overrides_illo_disable_character_and_destination(tmp_path: Path):
    cfg = tmp_path / "config.json"
    assert _run(
        "init", "--destination", "tailscale-internal", "--illo", "true", "--character", "cadence",
        env={"RENDER_AS_HTML_CONFIG": str(cfg)},
    ).returncode == 0

    r = _run(
        "show", "--json",
        env={
            "RENDER_AS_HTML_CONFIG": str(cfg),
            "RENDER_AS_HTML_ILLO": "0",
            "RENDER_AS_HTML_ILLO_CHARACTER": "pitz",
            "RENDER_AS_HTML_DESTINATION": "cloudflare-pages",
        },
    )
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["illo"] == {"enabled": False, "character": "pitz"}
    assert data["destination"] == "cloudflare-pages"
    assert data["requires_public_scan"] is True
    assert data["sources"]["illo.enabled"] == "env"
    assert data["sources"]["illo.character"] == "env"
    assert data["sources"]["destination"] == "env"


def test_set_nested_destination_options_and_validation(tmp_path: Path):
    cfg = tmp_path / "config.json"
    env = {"RENDER_AS_HTML_CONFIG": str(cfg)}
    assert _run("set", "destination", "fly-sprite", env=env).returncode == 0
    assert _run("set", "destinations.fly-sprite.visibility", "private", env=env).returncode == 0
    assert _run("set", "destinations.fly-sprite.base_url", "https://demo.sprites.dev", env=env).returncode == 0

    data = json.loads(_run("show", "--json", env=env).stdout)
    assert data["requires_public_scan"] is False
    assert data["destination_settings"]["base_url"] == "https://demo.sprites.dev"

    # Fixed-visibility destination rejects visibility override.
    bad_vis = _run("set", "destinations.ht-ml.app.visibility", "private", env=env)
    assert bad_vis.returncode == 2

    # Invalid env value fails cleanly with exit 2.
    bad_env = _run("show", env={**env, "RENDER_AS_HTML_ILLO": "maybe"})
    assert bad_env.returncode == 2
