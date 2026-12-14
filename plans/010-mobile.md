# Plan 010: Test and recover usable space on phones and Duo

2026-12-14 | main `ec1d69f` | P1 | L (3-4 days) | medium risk | high confidence | independent

**Start here.** Run `git diff --stat ec1d69f..HEAD -- scripts/phone-check.mjs scripts/browser-tasks.mjs tests/test_phone_check.py Makefile .github/workflows/ci.yml examples index.html references/design.md bin/render-podcast` from the repo root. Compare changed paths with the evidence below and stop if the assumptions no longer hold. Limit edits to these paths and the specific behaviors below. Run each check before moving on. New commands named in the steps are deliverables, not existing gates.

## Why this matters

At 594x368, scrolling `examples/triage-board.html:82,365` leaves 57 px between sticky bars in Chromium and 10 px in simulator Safari. With clipboard access denied, the Chromium fallback overlapped the top bar by 39 px. A reader cannot see what they are moving. The old 375 px width test passes. `scripts/phone-check.mjs:163-164` uses `const failed = overflow || result.smallControls.length > 0;`. Keep its isolated iframe and JSON interface, including exit 2 when Chrome is missing.

## Steps

1. Extend `scripts/phone-check.mjs:38,74-118` with explicit height and wider widths, retaining 375 as default. Add a batched `scripts/browser-tasks.mjs` for **trusted repo examples only**. Reuse same-origin frame measurement with a temporary profile. Await layout after each action and report file, size, action, actual and expected value. Cover scroll, resize without reload, clipped interactive content versus intentional internal scrolling, unobscured hit targets and JS errors. Use `tests/test_phone_check.py:35-68` pattern `report = json.loads(r.stdout)`. Add failing fixtures for hidden overflow, covered controls and a thrown handler plus a passing scrollable table. Run `uv run --with pytest==9.2.0 pytest tests/test_phone_check.py -q`. All pass on Chrome. Missing browser must never count as a successful task run.
2. Add `make browser-tasks` including root, `examples/*.html` and `examples/primitives/*.html`. Test 320x568, 375x812, 390x844, 382x580/618, 594x368/406, 669x867/902, 951x585/620, 385x571/609, 820x1180, 1180x820 and 1440x900. See [WebKit](https://webkit.org/blog/18486/). Sweep geometry first, then target tasks at the riskiest sizes. Run `make browser-tasks` before fixes. Expect 27 main pages at 16 sizes on this revision and named failures for triage, document and sparkline. Do not hardcode inventory as the discovery mechanism.
3. At short heights collapse sticky chrome or return it to normal flow in triage, timeline and dashboard. Include the export fallback in flow. Restore document section copy on touch (`examples/document.html:955` currently sets `display: none`). Fix 320 px overflow in root, document and 02 bar, and clipping in 03 sparkline. Bring visible fields to 16 px on touch widths including 951 in dashboard, document, timeline, comparison, network-map, triage, editorial, checklist, root and primitives 02/05/06/07/09. Update `references/design.md:12`. Run `make browser-tasks`. Require zero page overflow, no covered active controls and at least half the 594x368 screen free from pinned bars during triage, including fallback. A third-party keyboard is outside this assertion.
4. Test `examples/network-map.html:954,989,1057-1066` by selecting a node and resizing 951 to 382. Preserve selection when still eligible, intersect query and cluster filters. Hide the rail at 951, resize to 669 and return for both podcast pages (`examples/podcast.html:544` and `examples/podcast-transcript.html:402`). Restore access without erasing desktop preference. Verify generated equivalents in `bin/render-podcast`. Run `make browser-tasks` twice. Both runs pass with identical task counts. Add a separate browser CI job with an explicit Chrome path. Keep `make check` browser-independent.
5. Run `xcrun simctl list devices available` on a Mac with the Duo runtime. Open the local examples in simulator Safari. Record actual viewport, scroll to a card, move it, deny copy and select the fallback. Exercise rotation, split layout, keyboard, larger text and VoiceOver where supported. Record unsupported checks as pending real-device tests. Do not equate iframe resizing with a fold.

## Boundaries and maintenance

No UA-based Duo layout, feature-flag dependency, new JS runtime dependency or design change. Stop if testing would require executing arbitrary input with privileged file access. Coordinate changes to podcast rail code with 013. Keep one browser session per batch where practical and add future pages by discovery.

## Done criteria

`make browser-tasks` must exit 0 with no silently omitted files or sizes. Include before/after measurements of available triage space and a Safari checklist with observed vs pending results.

Run `make check` (all gates green, no new skips), `make phone` with Chrome (exit 0) and `git diff --check` (empty). Use uv for Python and Node 18+ built-ins for shipped scripts. Match the inline, offline HTML and fixed design tokens in `DESIGN.md`. Keep regression fixtures synthetic. Report any blocked verification. Update the row in `plans/README.md` with the result unless the reviewer manages it. Leave release stamping, installed copies and publishing to the maintainer.
