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


@pytest.mark.parametrize("args", [
    ("init", "--output-dir", "--theme"),
    ("init", "--project", "--illo"),
    ("set", "output_dir", "--theme"),
])
def test_flag_is_not_a_value(tmp_path, args):
    cfg = tmp_path / "config.json"
    assert _run(*args, env={"RENDER_AS_HTML_CONFIG": str(cfg)}).returncode == 2
    assert not cfg.exists()


def test_output_dir_default_has_default_source(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text('{"output_dir":"   "}')
    data = json.loads(_run("show", "--json", env={"RENDER_AS_HTML_CONFIG": str(cfg)}).stdout)
    assert data["output_dir"] == "~/Reports"
    assert data["sources"]["output_dir"] == "default"


@pytest.mark.parametrize("args", [("init", "--output-dir", "new"), ("set", "output_dir", "new")])
def test_rejected_config_preserves_snapshot(tmp_path, args):
    cfg = tmp_path / "config.json"
    env = {"RENDER_AS_HTML_CONFIG": str(cfg)}
    cfg.write_text('{"theme":"light"}')
    result = _run(*args, env={**env, "RENDER_AS_HTML_ILLO": "invalid"})
    assert result.returncode == 2
    assert cfg.read_text() == '{"theme":"light"}'
    cfg.write_text('{"theme":"invalid"}')
    assert _run(*args, env=env).returncode == 2
    assert cfg.read_text() == '{"theme":"invalid"}'
    assert _run("set", "theme", "dark", env=env).returncode == 0


def test_failed_rename_cleans_private_candidate(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text("{}")
    preload = tmp_path / "fail.cjs"
    preload.write_text("require('node:fs').renameSync = () => {throw Error('failed swap')};")
    result = _run("set", "theme", "dark", env={
        "RENDER_AS_HTML_CONFIG": str(cfg), "NODE_OPTIONS": f'--require="{preload}"',
    })
    assert result.returncode == 2 and "failed swap" in result.stderr
    assert cfg.read_text() == "{}"
    assert not list(tmp_path.glob("config.json.tmp-*"))


@pytest.mark.parametrize("args", [("set", "illo.enabled", "false"), ("init", "--illo", "false")])
def test_config_waits_before_reading_and_merges_after_unlock(tmp_path, args):
    cfg = tmp_path / "config.json"
    lock = tmp_path / "config.json.lock"
    cfg.write_text('{"theme":"light"}')
    env = {k: v for k, v in os.environ.items() if not k.startswith("RENDER_AS_HTML_")}
    env["RENDER_AS_HTML_CONFIG"] = str(cfg)
    lock.write_text(f"{os.getpid()}:held\n")
    try:
        with subprocess.Popen([NODE, "scripts/config.mjs", *args], cwd=REPO, env=env) as proc:
            try:
                proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                cfg.write_text('{"theme":"dark"}')
            else:
                pytest.fail("writer ignored held config lock")
            finally:
                lock.unlink(missing_ok=True)
            assert proc.wait(timeout=5) == 0
    finally:
        lock.unlink(missing_ok=True)
    saved = json.loads(cfg.read_text())
    assert saved["theme"] == "dark" and saved["illo"]["enabled"] is False
    assert not lock.exists()


def test_config_works_without_uv_on_path(tmp_path):
    cfg = tmp_path / "sub" / "config.json"
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path),
        "RENDER_AS_HTML_CONFIG": str(cfg),
    }
    res = subprocess.run([NODE, "scripts/config.mjs", "set", "theme", "dark"],
                         cwd=REPO, env=env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert json.loads(cfg.read_text())["theme"] == "dark"
    assert not (tmp_path / "sub" / "config.json.lock").exists()


def test_invalid_input_creates_no_dir_or_lock(tmp_path):
    cfg = tmp_path / "fresh" / "config.json"
    res = _run("init", "--theme", "bogus", env={"RENDER_AS_HTML_CONFIG": str(cfg)})
    assert res.returncode == 2
    assert not cfg.parent.exists()
