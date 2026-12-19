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
    "plain path": "/Users/" + "todd/x",
    "sol entity path": "&sol;Users&sol;todd&sol;x",
    "percent path": "%2FUsers%2Ftodd%2Fx",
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
    "double encoded": "&amp;sol;Users&amp;sol;todd&amp;sol;x",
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
            strings.append(f"note &{name} then /Users/" + f"todd&{name}/x and &{name}192.168.1.10")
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
