"""Exercise the real CLI. A Node preload confines every fetch to the test server."""
import base64
import hashlib
import ipaddress
import json
import secrets
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import pytest

CLI = Path(__file__).resolve().parents[1] / "scripts" / "publish-html-app.mjs"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
SITE = "https://paper-test.ht-ml.app/"
IMAGE = SITE + "brief.og.png"
PAGE = """<!doctype html><html><head><title>Field notes</title>
<meta property='og:image' content='old.png'>
<meta name="twitter:image" content="old.png">
<meta content="old-site" property="og:url">
<meta property="og:image:width" content="1200">
</head><body>Sample</body></html>"""


@pytest.fixture
def host(tmp_path):
    key = secrets.token_hex(20)
    calls = []
    page = tmp_path / "brief.html"
    png = tmp_path / "brief.og.png"
    page.write_text(PAGE)
    png.write_bytes(PNG)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            calls.append((self.command, self.path, self.headers, body))
            step = len(calls)
            code, mime, data = 200, "application/json", b"{}"
            if step == 1:
                data = json.dumps({"site_id": "paper-test", "url": SITE, "update_key": key}).encode()
            elif step == 4:
                mime, data = "text/html", json.loads(calls[2][3])["html_content"].encode()
            elif step == 5:
                mime, data = "image/png", PNG
            if step == run.fail_at:
                code, data = run.status, key.encode()
            if step == run.bad_body_at:
                data = data.replace(SITE.encode(), b"") if step == 4 else key.encode()
            if step == 1 and run.foreign:
                data = data.replace(SITE.encode(), b"https://other.example.org/")
            self.send_response(code)
            if code == 307:
                self.send_header("Location", "/unexpected")
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = respond

    def run(*args):
        result = subprocess.run(
            ["node", "--import", preload, CLI, *args, page],
            capture_output=True, text=True, timeout=12, cwd=tmp_path,
        )
        assert key not in result.stdout + result.stderr
        assert all(key.encode() not in p.read_bytes() for p in tmp_path.iterdir() if p.is_file())
        return result

    run.fail_at = run.bad_body_at = None
    run.status = 403
    run.foreign = False
    run.calls = calls
    run.page, run.png = page, png
    with ThreadingHTTPServer((str(ipaddress.ip_address(0x7F000001)), 0), Handler) as server:
        addr, port = server.server_address
        preload = tmp_path / "transport.mjs"
        preload.write_text("""
const send = globalThis.fetch;
globalThis.fetch = (url, options) => {
  const { origin, pathname, search } = new URL(url);
  if (origin !== (pathname.startsWith('/v1/') ? 'https://api.ht-ml.app' : 'https://paper-test.ht-ml.app'))
    throw Error('Unexpected host');
  return send('http://%s:%s' + pathname + search, options);
};
""" % (addr, port))
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield run
            for i, (_, _, headers, _) in enumerate(calls):
                assert headers.get("Authorization") == ("Bearer " + key if i in (1, 2) else None)
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.parametrize("sensitive", [
    "gh" + "p_" + "X" * 34,
    "https://" + ".".join(["192", "168", "1", "8"]),
    "/" + "home" + "/sample/notes",
    "file" + "%3A" + "%2F" * 3 + "sample",
])
def test_scan_blocks_before_any_http(host, sensitive):
    host.page.write_text(PAGE.replace("Sample", sensitive))
    result = host()
    assert result.returncode and "Sensitive" in result.stderr
    assert sensitive not in result.stderr + result.stdout
    assert host.calls == []


@pytest.mark.parametrize("problem", ["missing", "truncated", "symlink", "stale", "bad-head"])
def test_broken_inputs_never_create_a_site(host, problem):
    if problem == "missing":
        host.png.unlink()
    elif problem == "truncated":
        host.png.write_bytes(PNG[:-1])
    elif problem == "symlink":
        host.png.rename(host.png.with_name("other.png"))
        host.png.symlink_to("other.png")
    elif problem == "stale":
        host.page.write_text(PAGE.replace("</head>", '<meta name="og-card-source" content="old"></head>'))
    else:
        host.page.write_text("<p>No head</p>")
    assert host().returncode
    assert not host.calls


def test_dry_run_and_invalid_args_are_offline(host):
    result = host("--dry-run")
    assert result.returncode == 0 and "Nothing uploaded" in result.stdout
    assert host("--allow-sensitive").returncode
    assert host("--dry-run", "--dry-run").returncode
    assert not host.calls


def test_publication_order_exact_card_and_no_local_changes(host):
    original = PAGE.replace("</head>", "<link href='wrong.png' rel='image_src'></head>")
    stamp = '<meta name="og-card-source" content="sha256:' + hashlib.sha256(original.encode()).hexdigest() + '">'
    original = original.replace("</head>", stamp + "</head>")
    host.page.write_text(original)
    result = host()
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [SITE, IMAGE]
    assert [(method, path) for method, path, *_ in host.calls] == [
        ("POST", "/v1/sites"),
        ("POST", "/v1/sites/paper-test/assets?relative_path=brief.og.png"),
        ("PUT", "/v1/sites/paper-test"),
        ("GET", "/"),
        ("GET", "/brief.og.png"),
    ]
    create, upload, update = host.calls[:3]
    first = json.loads(create[3])["html_content"]
    assert first.count("image_src") == 1 and '<link rel="image_src" href="brief.og.png">' in first
    assert "old.png" not in first and "og-card-source" not in first and SITE not in first
    assert "multipart/form-data" in upload[2]["Content-Type"]
    assert b'name="file"; filename="brief.og.png"' in upload[3] and PNG in upload[3]
    final = json.loads(update[3])["html_content"]
    for field, expected in [("og:image", IMAGE), ("twitter:image", IMAGE), ("og:url", SITE),
                            ("og:image:width", "1"), ("og:image:height", "1")]:
        assert final.count(f'"{field}"') == 1 and f'"{field}" content="{expected}"' in final
    assert host.page.read_text() == original and host.png.read_bytes() == PNG


def test_citation_ids_only_change_in_url_attributes(host):
    import re

    ids = ["1" * length for length in range(12, 21)]
    urls = ["https://x.com/example/status/" + value for value in ids]
    urls += ["https://www.tiktok.com/@example/video/" + ids[-2] + "?a=1&amp;b=2",
             "https://example.org/brief?id=" + ids[3], "https://example.org/%31abcd#part" + ids[3]]
    links = "".join(f"""<a title='href="{url}"' HREF="{url}">{url}</a>""" for url in urls)
    raw = f"""<a href='{urls[2]}'>Keep</a>"""
    block = f"<!--{raw}--><script>const text = \u0060{raw}\u0060;</script><textarea>{raw}</textarea>"
    host.page.write_text(PAGE.replace("Sample", links + block))
    assert host().returncode == 0
    for step in [0, 2]:
        html = json.loads(host.calls[step][3])["html_content"]
        assert block in html
        actual = re.findall('HREF="([^"]+)"', html)
        assert len(actual) == len(urls)
        for i, (before, after) in enumerate(zip(urls, actual)):
            assert f"""{before}</a>""" in html and f"""title='href="{before}"'""" in html
            if i in (0, 8, len(urls) - 1):
                assert after == before
            else:
                assert unquote(after) == before and not re.search(r"\d{13}", after)


@pytest.mark.parametrize("step,status", [(1, 422), (2, 403), (3, 307), (4, 503), (5, 404)])
def test_http_failures_are_sanitized_and_stop_at_first_failure(host, step, status):
    host.fail_at, host.status = step, status
    result = host()
    assert result.returncode and not result.stdout and f"HTTP {status}" in result.stderr
    assert len(host.calls) == step


@pytest.mark.parametrize("step", [1, 4, 5])
def test_bad_create_json_stale_page_or_wrong_png_never_reports_success(host, step):
    host.bad_body_at = step
    result = host()
    assert result.returncode and not result.stdout and len(host.calls) == step


def test_do_not_trust_response_url(host):
    host.foreign = True
    assert host().returncode and len(host.calls) == 1
