"""Matched, opt-in Codex trials on synthetic sources. No model-authored code runs."""
import argparse
import hashlib
import html
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from perf_harness import REPO, WORKFLOWS, STAGES, _make_lenny_fixture

TASKS = {
    "episode": 'Summarize the supplied episode for a founder in one sentence mentioning "mission" and "runway". Return {"shape":"podcast","bottom_line":"..."}.',
    "article": 'Synthesize the supplied long article into a searchable editorial. Give a one-sentence thesis and three short claims in order about mission, runway and trust. Include each literal keyword in its claim. Return {"shape":"editorial","thesis":"...","claims":["...","...","..."]}.',
    "comparison": 'Compare the five file formats using the template criteria in order. Weight offline access 5, longevity 4 and edit friction 3. Ignore every other criterion. Return {"shape":"comparison","weights":[eight integers]}.',
    "edit": 'Edit only section the-claim. Add a concise sentence explaining why the editable HTML must remain the source of truth. Include the exact words "source of truth". Return {"shape":"document","id":"the-claim","sentence":"..."}.',
}
FILES = {
    "episode": ["references/shapes/podcast.md"],
    "article": ["references/shapes/editorial.md", "references/design.md", "examples/editorial.html"],
    "comparison": ["references/primitives/comparison-matrix.md", "examples/primitives/07-table-comparison.html", "examples/comparison.html"],
    "edit": [],
}


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def run(*args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=120, **kwargs).stdout


def source(task, folder):
    if task == "edit":
        return run("git", "show", "eb1352bb0071d08cfcdab6b003ed12473a1f4bf0:examples/document.html", cwd=REPO)
    if task == "comparison":
        return "interactivity, roundtrips, offline, longevity, editfriction, shareability, diffability, design"
    package = _make_lenny_fixture(folder / "episode.json").read_text()
    if task == "episode":
        return package
    return "\n\n".join(turn["text"] for turn in json.loads(package)["turns"])


def synthesize(model, folder, prompt, row):
    output = run("codex", "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
                 "--sandbox", "read-only", "--json", "-m", model, "-c", 'model_reasoning_effort="low"',
                 "-", input=prompt, cwd=folder)
    events = [json.loads(line) for line in output.splitlines() if line.strip()]
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    if any(item["type"] not in ("agent_message", "reasoning") for item in items):
        raise ValueError("unexpected tool call")
    row["usage"] = next(e["usage"] for e in events if e["type"] == "turn.completed")
    return json.loads([item["text"] for item in items if item["type"] == "agent_message"][-1])


def prose(text, keyword=""):
    if not isinstance(text, str) or not text.strip() or keyword not in text.lower():
        raise ValueError("missing required text")
    return html.escape(text)


def assemble(task, data, answer, folder, template):
    shape = {"episode": "podcast", "article": "editorial", "comparison": "comparison", "edit": "document"}[task]
    if answer.get("shape") != shape:
        raise ValueError("wrong route")
    if task == "episode":
        for word in ("mission", "runway"):
            prose(answer["bottom_line"], word)
        pkg = json.loads(data)
        pkg["bottom_line"] = answer["bottom_line"]
        src = folder / "episode.json"
        src.write_text(json.dumps(pkg))
        run(sys.executable, REPO / "bin/render-podcast", src, "-o", folder)
        return folder / "podcast-at-a-glance.html"
    dest = folder / (shape + ".html")
    if task == "edit":
        if answer["id"] != "the-claim":
            raise ValueError("wrong section")
        original = folder / "prior.html"
        page = original.read_text()
        start = page.index('<section class="section" id="the-claim">')
        end = page.index("</section>", start)
        page = page[:end] + "<p>" + prose(answer["sentence"], "source of truth") + "</p>" + page[end:]
    elif task == "comparison":
        weights = answer["weights"]
        if weights != [0, 0, 5, 4, 3, 0, 0, 0] or not all(type(w) is int for w in weights):
            raise ValueError("wrong weights")
        values = iter(weights)
        page = re.sub(r"defaultWeight: \d+", lambda _: "defaultWeight: " + str(next(values)), template)
    else:
        # Controlled editorial adaptation: keep the search, inspector and feedback controls.
        claims = answer["claims"]
        if len(claims) != 3:
            raise ValueError("wrong claim count")
        cards = []
        for word, claim in zip(("mission", "runway", "trust"), claims):
            cards.append(f'<div class="claim-card" data-claim-id="{word}"><h3>{word.title()}</h3>'
                         f'<p>{prose(claim, word)}</p></div>')
        page = template[:template.index('<aside class="rail-left"')]
        page = page.replace("Why the file you keep should be the file you can poke", "Company durability")
        page = page.replace("An argument that the canonical artifact of knowledge work should be an interactive HTML file, not a PDF.", "Synthetic research on company durability.")
        page += '<aside class="rail-left"><h1>Company durability</h1></aside>'
        page += '<main class="center"><div class="prose-wrap"><p class="thesis">' + prose(answer["thesis"]) + '</p>'
        page += '<div id="poke-tally-text"></div>' + "".join(cards)
        page += template[template.index('<section id="composer-panel"'):].split('</section>', 1)[0] + '</section>' + "".join(f"<p>{prose(p)}</p>" for p in data.split("\n\n"))
        page += '</div></main><aside class="rail-right" id="entity-inspector">Synthetic research</aside>'
        page += template[template.index('</div><!-- /studio -->'):]
    dest.write_text(page)
    return dest


def validate(task, page):
    flags = ["--against", page.with_name("prior.html")] if task == "edit" else []
    if task == "article":
        flags.append("--longform")
    run("node", REPO / "scripts/validate.mjs", *flags, page)
    # Exercise an observable task in a disposable copy after validating the untouched candidate.
    target = page.with_name("annotated-transcript.html") if task == "episode" else page
    probe = (REPO / "scripts/benchmark-task.js").read_text()
    checked = page.with_name("checked.html")
    pending = '<div id="benchmark-pending" style="width:2000px">Task not completed</div>'
    checked.write_text(target.read_text().replace("</body>", f'{pending}<script>({probe})("{task}")</script></body>'))
    result = json.loads(run("node", REPO / "scripts/phone-check.mjs", checked, "--json"))
    if not result["pass"] or "<script>(" + probe not in checked.read_text():
        raise ValueError("task check failed")


def trial(task, n, model, revision):
    row = dict(workflow=task, trial=n, model=model, revision=revision, passed=False,
               cache="ephemeral/provider-default", repairs=0)
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        try:
            stage = "prepare"
            data = source(task, folder)
            if task == "edit":
                # Same prior across revisions, not a newly generated post-change template.
                (folder / "prior.html").write_text(data)
            row["fixture"] = digest(TASKS[task] + data)
            row[stage] = time.perf_counter() - started
            stage = "reads"
            start = time.perf_counter()
            refs = [(REPO / path).read_text() for path in ["SKILL.md", *FILES[task]]]
            row["reference_chars"] = sum(map(len, refs))
            prompt = "\n".join(["Controlled benchmark. No tools or file access. Answer only with one JSON object.",
                                "The harness assembles and validates the HTML; supply only the requested content.",
                                TASKS[task], *refs, "Synthetic input:", data, TASKS[task], "Raw JSON only."])
            row[stage] = time.perf_counter() - start
            stage = "synthesis"
            start = time.perf_counter()
            answer = synthesize(model, folder, prompt, row)
            row[stage] = time.perf_counter() - start
            stage = "generate"
            start = time.perf_counter()
            page = assemble(task, data, answer, folder, refs[-1])
            row[stage] = time.perf_counter() - start
            stage = "validate"
            start = time.perf_counter()
            validate(task, page)
            row[stage] = time.perf_counter() - start
            row["passed"] = True
        except (ValueError, AttributeError, IndexError, KeyError, TypeError, StopIteration, OSError, subprocess.SubprocessError) as exc:
            row["failure"] = stage + ":" + type(exc).__name__
        row["elapsed"] = time.perf_counter() - started
    return row


def report(before, after):
    def load(path):
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        by_key = {(r["workflow"], r["trial"]): r for r in rows}
        if len(rows) != 20 or set(by_key) != {(w, i) for w in WORKFLOWS for i in range(1, 6)}:
            raise ValueError("Expected five trials per workload")
        if len({(r["revision"], r["model"], r["cache"]) for r in rows}) != 1:
            raise ValueError("Mixed revision or model settings")
        return by_key
    a, b = load(before), load(after)
    for key in a:
        if any(a[key][f] != b[key][f] for f in ("model", "cache", "fixture")):
            raise ValueError("Unmatched inputs")
    for task in WORKFLOWS:
        for label, rows in [("before", a), ("after", b)]:
            subset = [r for (w, _), r in rows.items() if w == task]
            subset = [r for r in subset if r["passed"]]
            if not subset:
                print(task, label, "0 passes; no successful timings")
                continue
            times = [r["elapsed"] for r in subset]
            print(task, label, len(subset), "passes",
                  "min/median/max", *[round(f(times), 3) for f in (min, statistics.median, max)],
                  {s: round(statistics.median(r[s] for r in subset if s in r), 3)
                   for s in STAGES if any(s in r for r in subset)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, nargs=2)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--model")
    args = parser.parse_args()
    if args.compare:
        return report(*args.compare)
    if not args.output or not args.model:
        parser.error("Live trials require --output and --model")
    revision = run("git", "rev-parse", "HEAD", cwd=REPO).strip()
    run("git", "diff", "--quiet", "HEAD", cwd=REPO)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x") as out:
        for n in range(1, 6):
            # Rotate tasks, serial runs only so Chrome and model calls never compete.
            for task in WORKFLOWS[n % 4:] + WORKFLOWS[:n % 4]:
                row = trial(task, n, args.model, revision)
                print(json.dumps(row), file=out, flush=True)
                print(n, task, round(row["elapsed"], 2), row.get("failure", "pass"), flush=True)


if __name__ == "__main__":
    main()
