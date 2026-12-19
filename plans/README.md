# Implementation Plans

## December 2026 review

Two failures on `ec1d69f` motivated these changes. A reader could lose notes even after seeing a save confirmation, and sticky controls could cover the triage board on short screens. Both escaped the static checks.

| Plan | Outcome | Priority | Effort | Dependencies | Status |
|---|---|---|---|---|---|
| [010](010-mobile.md) | Finish the task on a phone, Duo, tablet or desktop | P1 | L | Independent | DONE (f45de72) |
| [011](011-round-trip.md) | Preserve notes, edits and the correct file target | P1 | L | 010 for browser gate | DONE (391a986, a3353e3) |
| 012 | Check actual answers, interactions and exported state | P1 | L | 010 | Implemented; 13 shapes, two companions and ten primitives |
| 013 | Protect podcast pairs and validate the public copy | P1 | L | Independent | Implemented; explicit replace and public projection |
| 014 | Route by task and measure time to correct output | P2 | M | 011, 012 | Routing, cost estimates and both recipe loops implemented; controlled trials below; unrestricted agent trial pending |
| 015 | Preserve feedback identity and verify public companions and shape inventories | P1 | M | 012, 013 | Implemented |
| 016 | Reduce first-render context with structured document, podcast and research paths | P2 | M | 014 | Implemented; compare route estimates with `--fast` |
| 017 | Share inline controls and browser discovery | P1 | M | 015 | Implemented; standalone artifacts, checked by `make generated` |
| 018 | Derive pickers, galleries and worked inventories from contracts | P2 | M | 015 | Implemented; `make sync` |
| 019 | Validate a trusted candidate, updates and publication in one command | P1 | M | 015 | Implemented in `scripts/validate.mjs` |
| 020 | Measure matched synthetic model-to-artifact workflows | P2 | M | 014 | Baseline and rerun complete; no overall speedup demonstrated |

Use `make check` for the regular gates and `make browser-tasks` for interactive checks. The browser job exercises trusted repo examples in a fresh Chrome profile. The July update proposal below was partly implemented via `--against`; plan 011 requires an independent prior copy for that comparison.

Status on 2026-12-19: `make check` passes with 13 shapes, 10 primitives, publication sensitivity self-checks on all shipped pages, and canonical version 2.8.2. The dates and counts in the sections below record the runs when they happened; they are not current totals.

### Verification on 2026-12-14

Run `make browser-tasks BROWSER_TASK_FLAGS="--generated --round-trip"` to include generated document, research and podcast fixtures and require the round-trip module. Two consecutive runs each passed 29 pages at 17 sizes, 493 cases and 89 round-trip assertions. `make check` passed with 93 tests. `make phone` passed for all 17 top-level pages. Renamed document and checklist candidates passed lint against separate originals and reopened offline with the right filename, section and unstarred note.

For simulator Safari, run `node scripts/browser-tasks.mjs --serve 8765 --generated --round-trip` and open the printed loopback address on a booted simulator. Serve only trusted examples. The runner measures CSS viewports in same-origin frames. Also open a page directly at its repo path to inspect the native browser chrome.

Targeted Safari checks on the iPhone Duo (iOS 27.2), iPhone 18 Pro and iPad Pro 11-inch (27.0) exercised blocked storage, two-slide export, unmarked feedback, move/undo, graph selection, podcast rails and section copy. The phone also ran at the larger accessibility text setting. At 594x368 in Duo Safari, free height between pinned bars changed from 10 px to 368 px after scrolling, and from -86 px (overlap) to 368 px with denied clipboard access. A separate 834 px iPad grid overflow and a 385 px footnote overflow after resize were resolved.

Release follow-up: test physical folding, native rotation and multitasking, keyboard avoidance and VoiceOver independently. A frame resize is not a hardware or assistive technology test.

### Workflow measurements, 2026-12-14

The 012–014 suite exercises 33 pages at 17 sizes with generated fixtures. The two [edit recipes](../references/edit-recipes.md) export under denied clipboard access, merge into a cloned source document and reopen at 375 and 1180 px. These are synthetic interactions, not physical touch tests.

For that 2026-12-14 suite, the base skill went from roughly 7,789 to 7,407 tokens (characters / 4) relative to `ac20432`; the later 020 trials below measured the current 4,005-token skill. Use `uv run python scripts/perf_harness.py --route comparison --primitive comparison-matrix --design` to include example and reference reads. `make perf` times deterministic rendering separately.

### Validation for 017, 018 and 020

135 tests and 18 phone checks passed. Chrome and simulator Safari (iPhone Duo 27.2, iPhone 18 Pro 27.0 and iPad Pro 11-inch on 26.5 and 27.0) each passed 34 pages × 17 CSS sizes with 211 round-trip checks. The first run caught an unintended graph search match from gallery prose; using routing descriptions fixed it without changing the test. These are frame-based checks, not physical fold or rotation tests.

### Controlled trials

2026-12-14, baseline `c58ff4f`, optimized `0df8510`. Five serial attempts per workload per revision, rotating task order. All 40 passed on the first attempt. Seconds from input preparation through validation and a Chrome task probe. Ranges are min to max. Stage medians need not add to the total median.

| Workload | Before median (range) | After median (range) | Synthesis median | Validation median |
|---|---:|---:|---:|---:|
| 220-turn episode to linked pair | 6.514 (6.194–9.478) | 7.521 (6.479–11.678) | 4.681 → 5.973 | 1.973 → 1.405 |
| Searchable article and feedback | 7.654 (7.098–9.528) | 7.280 (6.976–11.592) | 6.242 → 6.205 | 1.334 → 1.225 |
| Weighted file-format comparison | 5.644 (4.846–7.445) | 5.648 (5.159–8.306) | 4.184 → 4.712 | 1.239 → 0.999 |
| Existing document section edit | 5.562 (5.255–6.352) | 5.726 (5.304–6.267) | 4.394 → 4.494 | 1.135 → 1.008 |

Always-loaded skill: ~6,874 → ~4,005 tokens (characters / 4, −41.7%). Reported model input: 959,081 → 904,817 tokens (−5.7%). Total elapsed: 132.47 → 141.36 seconds (+6.7%). No demonstrated overall speedup. Validation medians fell but synthesis dominated. Runs were sequential batches, not interleaved; provider-managed cached input differed (181,888 → 364,416 tokens). Small samples and service variability limit attribution.

**Reproduce.** Use a full clone containing `eb1352b` (fixed prior), a clean tracked checkout, Chrome, Node, uv and a signed-in Codex CLI. Live runs send synthetic inputs and public skill material to the model and consume usage. Run the first command on the baseline, the second on the candidate, and compare the two local reports. Choose new filenames for repeats.

```sh
uv run --managed-python python scripts/benchmark.py --model gpt-6.1-sol --output perf/reports/before.jsonl
uv run --managed-python python scripts/benchmark.py --model gpt-6.1-sol --output perf/reports/after.jsonl
uv run --managed-python python scripts/benchmark.py --compare perf/reports/before.jsonl perf/reports/after.jsonl
```

Each fresh, read-only CLI session returns constrained JSON. The runner supplies the route and fixed reference reads, assembles trusted HTML, then tests chapter targets, search and notes, weight changes or the section prompt. It does not execute model-generated code or assess prose quality, routing judgment, research, or autonomous file editing. No retries; each subprocess has a 120-second timeout. Failures count against completion and are excluded from successful timings. Compare requires matched workload, trial, model, cache policy and source/task digest.

For unrestricted agent trials, run `uv run python scripts/perf_harness.py --trials /tmp/rah-trials.csv` to create a blank local sheet. Alternate revisions in the given order, fresh sessions with the same model and cache policy and identical prompt/fixture hashes per task. Record seconds spent preparing source, synthesizing, reading references, generating and validating, repair count, elapsed time from request to first validated and task-correct output (or failure cutoff), and passed (1/0). Include failures. Rerun the command for medians, ranges and completion counts. Do not infer generation speed from the CLI or context estimates.

## July 2026 archive

Generated by the improve skill on 2026-07-12, from a standard-depth audit of the repo at commit `e0278cb` (vetted findings: 4 parallel audit agents, every cited line re-verified by the advisor). Execute in the order below unless dependencies say otherwise. Each executor: read the plan fully before starting, honor its STOP conditions, and update your row when done.

All quality gates were green at planning time: `uv run --with pytest pytest tests/ -q` (21 passed), `uv run python scripts/perf_harness.py --check` (clean), `node scripts/check-tokens.mjs` (clean), `node scripts/review-contracts.mjs` (25 files pass).

## Execution order & status

| Plan | Title | Priority | Effort | Depends on | Status |
|------|-------|----------|--------|------------|--------|
| 001 | Release v2.6.3: version sync + CHANGELOG + check-versions gate + gallery/README drift fixes | P1 | S | — | DONE (278d7c3; 11th version site examples/primitives.html found+fixed during execution) |
| 002 | CI workflow + `make check` single entry point + package.json engines + review-contracts tests | P1 | S | 001 | DONE (cbb0e93; incl. authorized step-1a lint-gate scoping: --reference flag + button-context copy-as-prompt trigger) |
| 003 | og-card.mjs hardening: browser discovery, safe temp dir, honest `--inject`, tests | P2 | S | — | DONE (cc5ff8b) |
| 004 | render-podcast input hardening: clean error contract + href scheme allow-list + tests | P2 | S | — | DONE (e31a9ea) |
| 005 | Perf harness honest metrics: references/ as the deferred load, slim committed baseline | P2 | S | — | DONE (382a6a9) |
| 006 | Tighten feature-floor vocabulary, dead-control scan, hex matching in the QA gates | P2 | M | 005 | DONE (4b65691; gallery pages reclassified to --reference — they had zero real interactivity) |
| 007 | SKILL.md §Design system progressive disclosure → references/design.md | P3 | M | 005 | DONE (70dfe42; 1,004-tok reduction — plan projected ≥1.2k, in-scope content only weighed ~1,022; accepted) |
| 008 | render-podcast ↔ canonical-example parity enforcement + VERSION constant | P3 | M | 001, 004 | DONE (859da1c; dark-block swap was dead code — deleted, replaced with a loud drift assertion) |
| 009 | Single-source the HTML-check vocabulary (shared JS lib + JS/Python parity test) | P3 | M | 002, 006 | DONE (5b4af3f) |

Status values: TODO | IN PROGRESS | DONE | BLOCKED (with one-line reason) | REJECTED (with one-line rationale — finding fixed independently or approach abandoned)

## Dependency notes

- **002 requires 001** — the CI workflow runs `scripts/check-versions.mjs`, which 001 creates.
- **006 requires 005** — 005 slims `perf/baseline.json` to gated fields; 006's re-measure/verify steps assume that format (and 005's honest labels make 006's before/after table meaningful).
- **007 requires 005** — the token move only shows up honestly after the deferred-load metric is fixed, and 007 must rebank the (slim) baseline.
- **008 requires 004** — both edit `bin/render-podcast`; 004 is smaller and lands first. 008 also uses 001's check-versions gate for its VERSION constant.
- **009 requires 002 and 006** — 002 adds the review-contracts characterization tests 009 refactors under; 006 finalizes the vocabulary so 009 consolidates once.
- 003 is fully independent; run any time.
- **Version bumps**: 001 stamps v2.6.3. Later plans that ship user-visible behavior (006, 007 especially) should get their own patch bump + CHANGELOG entry at merge time per the maintainer's always-bump rule — the executor notes it; the operator cuts tags on `main`.
- **After any merge**, the operator propagates to the two installed copies (`~/.claude/skills/render-as-html`, `~/.codex/skills/render-as-html`) per the maintainer workflow — outside executor scope.

## Direction options (not planned — for the maintainer to weigh)

Two grounded strategic directions surfaced by the audit, deliberately NOT turned into plans (they are design spikes, not mechanical work — say the word and a spike plan gets written):

- **A. First-class artifact UPDATE contract.** "update this HTML" is an advertised trigger (`SKILL.md:4`). The update guidance lives in `SKILL.md:75` and `SKILL.md:173`, and `lint-artifact.mjs` is stateless/single-file. Plan 013/019 added `--against prior.html` (it fails on dropped ids, copy-as-prompt and all inline scripts), but a dedicated "Updating an existing artifact" section is still unwritten, and the diff mode does not warn on every dropped working control or orphaned localStorage key. Spike: an update section in SKILL plus a richer `--against` diff mode.
- **B. Inline JSON source island for all shapes.** The podcast path already proves it (`episode-data` island → deterministic re-render); editorial computes rich intermediates (entities, themes, chapter summaries) and throws them away. An `application/json` island would make updates lossless and copy-as-prompt exact — at the cost of artifact size and extending the publish-time sensitivity scan to the island. Prototype on `editorial` first.

## Findings considered and rejected

- **index.html / examples/index.html page weight** (perf): one-time gallery loads, self-contained by design — not worth optimizing.
- **Committed-tree exposure scan** (security): clean — no `/Users/` paths, internal hostnames, private IPs, or credentials in any tracked file; `_clean_path()` in the harness already guards baseline.json. Nothing to do.
- **review-contracts.mjs vacuous-pass audit** (correctness): its checks are filesystem-driven and fail loudly on missing files; no silent-pass modes found. (It WAS untested — that's plan 002, not a checker bug.)
- **Making design tokens configurable**: explicitly rejected by `DESIGN.md` ("the design is not a variable") — recorded so nobody re-proposes it.
- **README "nine primitives" / "thirteen artifacts" drift**: checked — README is already correct ("ten", and thirteen is accurate for its definition); the real drift was in `examples/index.html:82` (plan 001) . README's only gap was the missing og-card bullet (also plan 001).
- **Full one-language unification of the three checkers**: rejected in favor of plan 009's shared-JS-lib + parity-test — the Python harness must stay runnable without Node, and the linters without Python.
