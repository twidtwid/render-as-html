# Plan 011: Keep reader changes through export, edit and reopen

2026-12-14 | main `ec1d69f` | P1 | L (2-4 days) | high migration risk | high confidence | start now, use 010 for browser verification

**Start here.** Run `git diff --stat ec1d69f..HEAD -- examples SKILL.md references/shapes/deck-review.md scripts/lint-artifact.mjs scripts/browser-tasks.mjs tests/test_linters.py tests/test_extract_scaffold.py` from the repo root. Compare changed paths with the evidence below and stop if the assumptions no longer hold. Limit edits to these paths and the specific behaviors below. Run each check before moving on. New commands named in the steps are deliverables, not existing gates.

## Why this matters

The HTML is the document an agent updates. The user must be able to hand off precise edits without losing a note or targeting an example. In `examples/deck-review.html:226-234,325-330`, `catch (err) {}` silently discards write failures, then the UI says Saved. The checklist drops notes via `unmarked.push({ title });` (`examples/checklist.html:826-840`). `examples/document.html:1530` embeds `const ARTIFACT_PATH = 'examples/document.html';`. `SKILL.md:365` asks for a verbatim script copy.

## Steps

1. Make active session notes authoritative after initial load. Report durable save only on success, keep failed writes available to slide navigation, badge, clear, email preview and manual copy. Give new decks and slides stable IDs. Preserve old storage without silently reassigning ordinal notes. Document what persists locally and what encryption covers in `references/shapes/deck-review.md`. Reconcile the sample SVG and real preview/script formats at lines 47-54. Test by blocking storage then entering two distinct notes and moving between slides. Run `node scripts/lint-artifact.mjs examples/deck-review.html`. It must pass and both notes must appear once in the manual export, with no durable-save claim. With storage enabled check reload, reorder and same-title distinct decks.
2. Preserve starred and unstarred notes, explicit clears and stable item IDs in checklist. In `examples/triage-board.html:855-903,965-990` preserve source index and position for every move, including within a column. Serialize free text as data with unambiguous escaped line breaks and both boundary markers. Test duplicate titles, multiline notes containing marker text, move then undo, and denied clipboard. Use the deck pattern at `examples/deck-review.html:335-342` that focuses and selects the visible output on rejection. Run `node scripts/lint-artifact.mjs examples/checklist.html examples/triage-board.html`. Both pass. Compare exported IDs, notes, positions and clear actions with the input state.
3. Update `SKILL.md:21,39-46,350-365` to capture an immutable prior copy before editing, write a candidate with the intended basename in a separate directory, lint against the prior, then replace only after successful validation. Stamp filenames at build time, including extracted document scaffolds. Keep path-free identity in hosted copies. Audit all examples with prompt actions. Human-facing deck email and developer comments need no forced agent prompt. Run `uv run --with pytest==9.2.0 pytest tests/test_extract_scaffold.py -q`. Add a renamed artifact case expecting its own filename and no example target in the actual action.
4. Tighten `scripts/lint-artifact.mjs:135-137,195-240`. Reject the same physical file as its own baseline, including aliases. Allow identical content at distinct paths. Distinguish real IDs from `data-id`, check both markers and mismatched known literal targets for actual prompt actions, and preserve valid prose samples. Update the deliberate same-file expectation at `tests/test_linters.py:388` and add positive and negative fixtures following lines 398-419. Run `uv run --with pytest==9.2.0 pytest tests/test_linters.py -q`. All pass. Explicitly document the changed CLI behavior.
5. Add the above cases to `scripts/browser-tasks.mjs` from 010. Rehearse a renamed document and a checklist edit in temporary copies. Export, apply only the delta to HTML, run `node scripts/lint-artifact.mjs --against prior/review.html candidate/review.html` in a fixture using the resolved linter path, then reopen cleanly. Expect exit 0 and stable IDs, notes and working copy controls. Run `make browser-tasks` and expect no failures.

## Boundaries and maintenance

No change to encryption algorithms, no upload, no implicit send or global persistence layer. Stop if legacy notes cannot be mapped safely. Keep them recoverable and ask for migration policy. Do not delete existing storage on a parse error. New copy controls need denied-permission and round-trip fixtures.

## Done criteria

Zero lost notes during navigation, no false durable-save state, zero mismatched targets in tested prompts, and an exact move/undo round trip. Never promise persistence across reload when storage is denied.

Run `make check` (all gates green, no new skips), `make phone` with Chrome (exit 0) and `git diff --check` (empty). Use uv for Python and Node 18+ built-ins for shipped scripts. Match the inline, offline HTML and fixed design tokens in `DESIGN.md`. Keep regression fixtures synthetic. Report any blocked verification. Update the row in `plans/README.md` with the result unless the reviewer manages it. Leave release stamping, installed copies and publishing to the maintainer.
