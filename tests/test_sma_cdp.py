"""Regression tests for the state-machine audit fixes (issues #27, #28, #32, #33).

Each test drives a real CLI or the exported reader, not a private helper.
Credential-shaped strings are assembled at run time so the file holds no token.
"""
from __future__ import annotations

import html.entities
import importlib.util
import json
import os
import re
import shutil
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
REAL_CHROME = Path(os.environ.get("PHONE_CHECK_CHROME") or
                   "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

pytestmark = pytest.mark.skipif(NODE is None, reason="node not available")
needs_chrome = pytest.mark.skipif(not REAL_CHROME.exists(), reason="real Chrome not installed")

TOKEN = "abcdefghij" + "klmnop" + "1234567890"
LIVE = "sk" + "_live_" + TOKEN
SPACE = re.compile(r"\s")


def node(*args, **kwargs):
    return subprocess.run([NODE, *map(str, args)], cwd=REPO, capture_output=True, text=True, **kwargs)


def js_kinds(strings):
    """Kind reported by the JS reader for each string, '' when it passes."""
    script = """
        import { sensitive } from './scripts/lib/publication.mjs';
        const input = JSON.parse(await new Promise(r => { let s = ''; process.stdin.on('data', c => s += c).on('end', () => r(s)); }));
        console.log(JSON.stringify(input.map(text => sensitive('<p>' + text + '</p>').replace(/^Sensitive | near line \\d+$/g, ''))));
    """
    result = node("--input-type=module", "-e", script, input=json.dumps(strings))
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def python_kinds(strings):
    """Kind reported by bin/render-podcast's reader for each string."""
    loader = SourceFileLoader("render_podcast_reader", str(REPO / "bin/render-podcast"))
    renderer = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(renderer)
    spec = json.loads((REPO / "contracts/public-sensitivity.json").read_text())
    rules = [(r["kind"], bool(r.get("stripUrls")), re.compile(r["pattern"], 0 if r.get("caseSensitive") else re.I))
             for r in spec["rules"]]
    kinds = []
    for text in strings:
        try:
            renderer._scan_public_text(text, "x", rules, set())
            kinds.append("")
        except renderer.SensitiveData as hit:
            kinds.append(hit.kind)
    return kinds


# --- #27: one sensitivity verdict from both readers -----------------------

PARITY = {
    "plain path": "/Users/" + "alice/x",
    "sol entity path": "&sol;Users&sol;alice&sol;x",
    "percent path": "%2FUsers%2Falice%2Fx",
    "lowbar credential": LIVE.replace("_", "&lowbar;"),
    "UnderBar credential": LIVE.replace("_", "&UnderBar;"),
    "UnderBar token": "ghp" + "&UnderBar;" + TOKEN + "abcdefghij",
    "lbrack loopback": "http://&lbrack;::1&rbrack;:8080/x",
    "lsqb loopback": "http://&lsqb;::1&rsqb;/x",
    "period private ip": "192&period;168&period;1&period;10",
    "nbsp bearer": "Authorization:&nbsp;Bearer&nbsp;" + TOKEN,
    "legacy nbsp bearer": "Authorization:&nbsp Bearer&nbsp" + TOKEN,
    "Tab bearer": "Authorization:&Tab;Bearer&Tab;" + TOKEN,
    "NewLine bearer": "Authorization:&NewLine;Bearer&NewLine;" + TOKEN,
    "colon bearer": "Authorization&colon; Bearer " + TOKEN,
    "double encoded": "&amp;sol;Users&amp;sol;alice&amp;sol;x",
    "commat url": "https://user:pw&commat;example.com/",
    "file url": "file&colon;///etc/passwd",
    "tilde entity is not a tilde": "see &tilde;/notes",
    "hyphen entity is not a hyphen": "xoxb&hyphen;" + TOKEN,
    "public council url": "https://www.local.gov.uk/about",
    "public internal subdomain": "https://docs.internal.example.com/",
    "tailnet host": "studio.tail1234.ts.net",
    "mdns host at sentence end": "Reach it at nas.local.",
    "internal host": "https://grafana.corp.internal/dash",
    "clean": "Nothing to see here.",
}
EXPECTED = {
    "tilde entity is not a tilde": "", "hyphen entity is not a hyphen": "", "clean": "",
    "public council url": "", "public internal subdomain": "",
    "tailnet host": "private network", "mdns host at sentence end": "private network",
    "internal host": "private network", "nbsp bearer": "credential", "UnderBar credential": "credential",
    "lbrack loopback": "private network",
}


def test_sensitivity_readers_agree_on_encoded_strings():
    names = list(PARITY)
    js = dict(zip(names, js_kinds([PARITY[n] for n in names])))
    py = dict(zip(names, python_kinds([PARITY[n] for n in names])))
    assert js == py
    for name, kind in EXPECTED.items():
        assert js[name] == kind, name


def test_js_reader_decodes_every_ascii_or_space_entity():
    """Each HTML5 entity that expands to ASCII or white space, placed inside a path or a header."""
    names, strings = [], []
    for name, value in html.entities.html5.items():
        if not name.endswith(";") or not all(ord(ch) < 128 or SPACE.match(ch) for ch in value):
            continue
        names.append(name)
        if value == "/":
            strings.append(f"&{name}Users&{name}todd&{name}x")
        elif value == "_":
            strings.append(LIVE.replace("_", "&" + name))
        elif value == ":":
            strings.append(f"Authorization&{name} Bearer {TOKEN}")
        elif SPACE.match(value):
            strings.append(f"Authorization:&{name}Bearer&{name}{TOKEN}")
        else:
            strings.append(f"note &{name} then /Users/" + f"alice&{name}/x and &{name}192.168.1.10")
    assert len(names) > 40
    js, py = js_kinds(strings), python_kinds(strings)
    assert [(n, k) for n, k in zip(names, js)] == [(n, k) for n, k in zip(names, py)]
    assert all(js[names.index(n)] for n in ("sol;", "UnderBar;", "colon;", "nbsp;", "Tab;", "NewLine;"))


def published_pair(tmp_path, extra=""):
    """A public podcast pair with cards, in tmp_path/pub. Skips without uv or Chrome."""
    out = tmp_path / "pub"
    render = subprocess.run(["uv", "run", "python", "bin/render-podcast", "tests/fixtures/episode.package.json",
                             "--public", "-o", str(out)], cwd=REPO, capture_output=True, text=True)
    assert render.returncode == 0, render.stderr
    for name in ("podcast-at-a-glance.html", "annotated-transcript.html"):
        page = out / name
        if extra and name.startswith("podcast"):
            page.write_text(page.read_text().replace("</main>", extra + "</main>", 1))
        card = node("bin/og-card.mjs", page, "--inject")
        assert card.returncode == 0, card.stderr
    return out / "podcast-at-a-glance.html"


@needs_chrome
def test_published_lint_blocks_entity_hidden_token_and_passes_public_host(tmp_path):
    page = published_pair(tmp_path, '<p>Source: <a href="https://www.local.gov.uk/about">council page</a>.</p>')
    clean = node("scripts/lint-artifact.mjs", "--published", page)
    assert clean.returncode == 0, clean.stdout
    page.write_text(page.read_text().replace("</main>", "<pre>Authorization:&nbsp;Bearer&nbsp;" + TOKEN + "</pre></main>", 1))
    hidden = node("scripts/lint-artifact.mjs", "--published", page)
    assert hidden.returncode == 1 and "Sensitive credential" in hidden.stdout
    assert TOKEN not in hidden.stdout


# --- #28: the bytes that were linted are the bytes that pass -----------------

@needs_chrome
def test_validate_rejects_a_candidate_changed_after_lint(tmp_path):
    page = tmp_path / "document.html"
    shutil.copy(REPO / "examples/document.html", page)
    changed = page.read_text().replace("</main>", "<p>Added after the lint step.</p></main>", 1)
    assert changed != page.read_text()
    run = subprocess.Popen([NODE, "scripts/validate.mjs", str(page)], cwd=REPO, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    seen = []
    for line in run.stdout:
        seen.append(line)
        if "pass · 0 fail" in line:
            page.write_text(changed)  # lint is done; the phone check has not reported yet
            break
    rest, err = run.communicate(timeout=60)
    assert any("pass · 0 fail" in line for line in seen), "".join(seen) + err
    assert run.returncode == 2, "".join(seen) + rest + err
    assert "document.html changed during validation" in err

    steady = node("scripts/validate.mjs", page)
    assert steady.returncode == 0, steady.stdout + steady.stderr


def test_against_compares_the_bytes_it_linted(tmp_path):
    """The candidate is a pipe that can be read once. A second read would never return."""
    import threading
    source = (REPO / "examples/dashboard.html").read_text()
    prior = tmp_path / "prior.html"
    prior.write_text(source)
    candidate = tmp_path / "dashboard.html"
    os.mkfifo(candidate)

    def feed():
        with open(candidate, "w") as pipe:
            pipe.write(source.replace('id="row-count"', 'id="row-total"'))

    writer = threading.Thread(target=feed, daemon=True)
    writer.start()
    result = node("scripts/lint-artifact.mjs", "--against", prior, candidate, timeout=20)
    writer.join(5)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "dropped ids: row-count" in result.stdout


# --- #32: cancel, per-case limits and case isolation in the browser runners ----

HEAD = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>t</title></head><body>')
PHONE = "scripts/phone-check.mjs"


def page(folder, name, body):
    path = folder / name
    path.write_text(HEAD + body + "</body></html>")
    return path


def commands_mentioning(text):
    listing = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True).stdout
    return [line for line in listing.splitlines() if text in line]


def wait_for(test, seconds=20):
    import time
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if test():
            return True
        time.sleep(0.1)
    return False


def cancel_and_check(command, tmp_path, prefix, cwd=REPO):
    """Start a runner, wait for its Chrome, send SIGTERM, and require a clean stop."""
    import signal
    temp = tmp_path / "t"
    temp.mkdir()
    marker = str(temp.resolve())
    run = subprocess.Popen([NODE, *map(str, command)], cwd=cwd, env={**os.environ, "TMPDIR": marker},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert wait_for(lambda: list(temp.glob(prefix + "*")) and commands_mentioning("user-data-dir=" + marker)), \
            "Chrome did not start"
        import time
        time.sleep(1.5)
        run.send_signal(signal.SIGTERM)
        assert run.wait(15) == 143
        clean = wait_for(lambda: not commands_mentioning(marker) and not list(temp.glob(prefix + "*")), 8)
        assert clean, (commands_mentioning(marker)[:3], list(temp.iterdir()))
    finally:
        run.kill()
        subprocess.run(["pkill", "-9", "-f", marker])


@needs_chrome
def test_sigterm_stops_phone_check_and_removes_its_profile(tmp_path):
    ok = page(tmp_path, "ok.html", "<p>fine</p>")
    hang = page(tmp_path, "hang.html", "<script>for(;;){}</script>")
    cancel_and_check([PHONE, ok, hang], tmp_path, "phone-check-")


@needs_chrome
def test_sigterm_on_validate_stops_the_phone_check_child(tmp_path):
    candidate = tmp_path / "document.html"
    shutil.copy(REPO / "examples/document.html", candidate)
    sizes = ",".join(f"{300 + n}x700" for n in range(300))
    cancel_and_check(["scripts/validate.mjs", "--sizes", sizes, candidate], tmp_path, "phone-check-")


@needs_chrome
def test_sigterm_stops_browser_tasks_and_its_chrome(tmp_path):
    cancel_and_check(["scripts/browser-tasks.mjs", "--fixtures"], tmp_path, "browser-tasks-")


@needs_chrome
def test_hanging_page_is_named_and_measured_rows_survive(tmp_path):
    ok = page(tmp_path, "ok.html", "<p>fine</p>")
    hang = page(tmp_path, "hang.html", "<script>for(;;){}</script>")
    after = page(tmp_path, "after.html", "<p>never reached</p>")
    result = node(PHONE, ok, hang, after, env={**os.environ, "PHONE_CHECK_CASE_TIMEOUT": "2500"}, timeout=45)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "hang.html" in result.stderr and "375x812" in result.stderr
    assert result.stdout.count("PASS") == 1 and "ok.html" in result.stdout


@needs_chrome
def test_late_error_fails_alone_and_in_a_batch(tmp_path):
    late = page(tmp_path, "late.html", '<script>setTimeout(() => { throw new Error("late failure"); }, 100)</script>')
    ok = page(tmp_path, "ok.html", "<p>fine</p>")
    for args in ([late], [late, "--sizes", "375x812,594x368"], [ok, late]):
        result = node(PHONE, *args)
        assert result.returncode == 1 and "late failure" in result.stdout, result.stdout + result.stderr


@needs_chrome
def test_cookies_and_databases_do_not_cross_batch_cases(tmp_path):
    setter = page(tmp_path, "setter.html", '<script>document.cookie = "seen=1; path=/"</script>')
    reader = page(tmp_path, "reader.html",
                  '<script>if (document.cookie.includes("seen=1")) throw new Error("cookie leaked")</script>')
    result = node(PHONE, setter, reader, setter, reader)
    assert result.returncode == 0, result.stdout + result.stderr


@needs_chrome
def test_rows_are_printed_when_the_screenshot_cannot_be_installed(tmp_path):
    ok = page(tmp_path, "ok.html", "<p>fine</p>")
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"old")
    probe = tmp_path / "chrome"
    probe.write_text('#!/bin/sh\nprintf changed > "$SHOT"\nexec "$REAL_CHROME" "$@"\n')
    probe.chmod(0o755)
    env = {**os.environ, "PHONE_CHECK_CHROME": str(probe), "REAL_CHROME": str(REAL_CHROME), "SHOT": str(shot)}
    result = node(PHONE, ok, "--screenshot", shot, env=env)
    assert result.returncode == 2 and "Output changed during render" in result.stderr
    assert "PASS" in result.stdout and "screenshot:" not in result.stdout
    assert shot.read_bytes() == b"changed"
    as_json = node(PHONE, ok, "--screenshot", shot, "--json", env=env)
    assert as_json.returncode == 2 and json.loads(as_json.stdout)["pass"] is True


def repo_copy(tmp_path):
    copy = tmp_path / "repo"
    shutil.copytree(REPO, copy, ignore=shutil.ignore_patterns(".git", "node_modules", ".venv", "__pycache__"))
    return copy


@needs_chrome
def test_browser_tasks_names_a_module_that_does_not_parse(tmp_path):
    copy = repo_copy(tmp_path)
    module = copy / "scripts/round-trip-tasks.mjs"
    module.write_text(module.read_text() + "\nexport const broken = ;\n")
    result = subprocess.run([NODE, "scripts/browser-tasks.mjs", "--fixtures"], cwd=copy, capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 2 and "round-trip-tasks.mjs" in result.stderr, result.stderr


@needs_chrome
def test_browser_tasks_reports_a_module_that_throws_on_load(tmp_path):
    copy = repo_copy(tmp_path)
    module = copy / "scripts/round-trip-tasks.mjs"
    module.write_text(module.read_text() + "\nthrow new Error('boom at load');\n")
    result = subprocess.run([NODE, "scripts/browser-tasks.mjs", "--fixtures"], cwd=copy, capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 2 and "boom at load" in result.stderr, result.stderr


# --- #33: argument guard, pair consistency, named errors, card freshness -----

LINT = "scripts/lint-artifact.mjs"
BRIEFING, TRANSCRIPT = "podcast-at-a-glance.html", "annotated-transcript.html"


@pytest.mark.parametrize("value", ["", "--json", "-x"])
def test_against_needs_a_real_prior(tmp_path, value):
    candidate = tmp_path / "checklist.html"
    shutil.copy(REPO / "examples/checklist.html", candidate)
    result = node(LINT, "--against", value, candidate)
    assert result.returncode == 2 and "usage" in result.stderr


def render_pair(out, package="tests/fixtures/episode.package.json", *flags):
    result = subprocess.run(["uv", "run", "python", "bin/render-podcast", str(package), *flags, "-o", str(out)],
                            cwd=REPO, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_mixed_private_pair_fails_plain_lint(tmp_path):
    first, second, mixed = tmp_path / "one", tmp_path / "two", tmp_path / "mixed"
    render_pair(first)
    package = json.loads((REPO / "tests/fixtures/episode.package.json").read_text())
    package["episode"]["title"] = "Second edition"
    package["claims"].pop()
    edited = tmp_path / "second.package.json"
    edited.write_text(json.dumps(package))
    render_pair(second, edited)
    assert node(LINT, first / BRIEFING, first / TRANSCRIPT).returncode == 0
    mixed.mkdir()
    shutil.copy(second / BRIEFING, mixed)
    shutil.copy(first / TRANSCRIPT, mixed)
    for name in (BRIEFING, TRANSCRIPT):
        result = node(LINT, mixed / name)
        assert result.returncode == 1 and "different #episode-data" in result.stdout, result.stdout
    alone = tmp_path / "alone"
    alone.mkdir()
    shutil.copy(second / BRIEFING, alone)
    assert node(LINT, alone / BRIEFING).returncode == 0


def edit(path, old, new):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, 1))


def card_source(path):
    import hashlib
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


@needs_chrome
def test_published_pair_accepts_top_and_names_each_fault(tmp_path):
    briefing = published_pair(tmp_path, '<p><a href="#top">Back to top</a></p>')
    transcript = briefing.with_name(TRANSCRIPT)

    def lint():
        return node(LINT, "--published", briefing).stdout

    assert node(LINT, "--published", briefing, transcript).returncode == 0, lint()
    original = briefing.read_text(), transcript.read_text()

    edit(briefing, '<a href="#top">', '<a href="annotated-transcript.html#no-such-chapter">')
    assert "annotated-transcript.html#no-such-chapter has no target" in lint()
    briefing.write_text(original[0])

    edit(transcript, "</main>", "<p>Backup host 192.168.1." + "10</p></main>")
    assert "sibling annotated-transcript.html" in lint() and "private network" in lint()
    transcript.write_text(original[1])

    edit(transcript, '"schema"', '"schema_version":9,"schema"')
    assert "different #episode-data" in lint() or "public contract" in lint()
    transcript.write_text(original[1])

    edit(briefing, ' data-scope="public-v1"', "")
    assert 'data-scope="public-v1"' in lint()
    briefing.write_text(original[0])

    transcript.unlink()
    assert "sibling annotated-transcript.html is missing" in lint()


@needs_chrome
def test_published_lint_checks_the_card_source_hash(tmp_path):
    import re

    briefing = published_pair(tmp_path)
    # published_pair() runs og-card --inject, which now stamps <meta name="og-card-source" content="sha256:...">
    assert 'name="og-card-source"' in briefing.read_text()
    fresh = node(LINT, "--published", briefing)
    assert fresh.returncode == 0, fresh.stdout

    edit(briefing, "</main>", "<p>Edited after the card was made.</p></main>")
    stale = node(LINT, "--published", briefing)
    assert stale.returncode == 1 and "og-card-source" in stale.stdout

    briefing.write_text(
        re.sub(r'name="og-card-source" content="sha256:[0-9a-f]{64}"', 'name="og-card-source" content="sha256:xyz"', briefing.read_text())
    )
    malformed = node(LINT, "--published", briefing)
    assert malformed.returncode == 1 and "og-card-source" in malformed.stdout
