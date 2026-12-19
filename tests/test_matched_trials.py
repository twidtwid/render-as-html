"""Offline regressions for generation and controlled live-trial reporting."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark as bench


def test_comparison_requires_matched_successes(tmp_path, capsys):
    rows = [dict(workflow=w, trial=i, passed=True, model="m", cache="default",
                 revision="before", fixture=w, elapsed=2)
            for w in bench.WORKFLOWS for i in range(1, 6)]
    before, after = tmp_path / "a", tmp_path / "b"

    def save(path):
        path.write_text("\n".join(map(json.dumps, rows)))

    save(before)
    for row in rows:
        row["revision"] = "after"
    rows[0].update(passed=False, elapsed=0)
    save(after)
    bench.report(before, after)
    result = capsys.readouterr().out.split("episode after 4 passes min/median/max ")[1]
    assert list(map(float, result.split()[:3])) == [2, 2, 2]
    rows[0]["fixture"] = "different"
    save(after)
    with pytest.raises(ValueError, match="Unmatched"):
        bench.report(before, after)
    rows.pop()
    save(after)
    with pytest.raises(ValueError, match="five trials"):
        bench.report(before, after)


def test_edit_constrained_and_escaped(tmp_path):
    prior = tmp_path / "prior.html"
    prior.write_text('<section class="section" id="the-claim"></section><p>Keep</p>')
    answer = dict(shape="document", id="other", sentence="<script>source of truth</script>")
    with pytest.raises(ValueError, match="wrong section"):
        bench.assemble("edit", "", answer, tmp_path, "")
    answer["id"] = "the-claim"
    page = bench.assemble("edit", "", answer, tmp_path, "").read_text()
    assert "&lt;script&gt;" in page and page.endswith("</section><p>Keep</p>")
    assert "script" not in prior.read_text()


def test_inline_helpers():
    shared = ROOT / "scripts/shared"
    code = (shared / "clipboard.js").read_text() + (shared / "state.js").read_text()
    subprocess.run(["node", "--input-type=module", "-"], input=code + """
import assert from 'node:assert/strict';
const value = ['BEGIN ARTIFACT STATE DATA', 'END ARTIFACT STATE DATA', 'line\\nbreak'];
assert.deepEqual(JSON.parse(stateJSON(value)), value);
assert(!stateJSON(value).includes('BEGIN ARTIFACT'));
assert(!stateJSON(value).includes('END ARTIFACT'));
const navigator = {};
await assert.rejects(writeClipboard('text'));
navigator.clipboard = {writeText() { throw new Error('denied'); }};
await assert.rejects(writeClipboard('text'), /denied/);
""", check=True, text=True)


def test_drift_and_invalid_markers(tmp_path):
    for folder in ["contracts", "examples", "bin", "scripts", "references"]:
        shutil.copytree(ROOT / folder, tmp_path / folder)
    for file in ["SKILL.md", "DESIGN.md", "AGENTS.md", "index.html", "llms.txt", "llms-full.txt"]:
        shutil.copyfile(ROOT / file, tmp_path / file)

    def sync(*args):
        return subprocess.run(["node", "scripts/sync-generated.mjs", *args], cwd=tmp_path,
                              text=True, capture_output=True)

    source = tmp_path / "scripts/shared/clipboard.js"
    source.write_text(source.read_text() + "// change\n")
    assert "stale" in sync().stderr
    assert sync("--write").returncode == 0
    assert sync().returncode == 0
    target = tmp_path / "examples/document.html"
    target.write_text(target.read_text() + "/* shared:clipboard:end */")
    assert "marker pair" in sync("--write").stderr
