# Changelog

Newest first. Format loosely follows [Keep a Changelog](https://keepachangelog.com/).

## Unreleased

- **Reports default to `editorial`.** The shape table now names assessments, audits, reviews and research briefings. `document` is for plans, specs and reference text.
- **The shape label is checked.** A new page that declares `document` or `editorial` fails validation without the template's theme button. With `--against`, an older page gets a warning instead.
- **`document` has a top bar.** The theme button stays in a bar at the top at every width, above the hero picture. Wide tables start at the left edge of the text.
- **Theme button added** to the design system page, the example gallery and the checklist.

## [3.2.0] - 2026-12-21

- **Build 15 page shapes from JSON.** Pass a file or pipe JSON into `scripts/build-artifact.mjs`. Use `--validate --inject-og` to check the page and generate its social card in one Chrome session. The paired podcast pages still use `bin/render-podcast` (#47, #48, #50–#53).
- **Follow editorial sources.** The byline links to the publication, sidebar jumps respect active filters, and selecting an entity highlights its mentions in the text (#48, #49).
- **Read research briefs on a phone.** `last30days` accepts an inline PNG or JPEG through `heroImage`. On screens up to 640 px wide, the evidence table starts with six rows. Expand it or filter by source, voice or keyword to search every row. The search field no longer shows sample topics (#53).
- **Make room for the main text.** Pages with a right sidebar now offer **Hide sidebar** and **Show sidebar** and remember the choice in local storage. On wide developer pages, the diff stays on the left and findings on the right. At 594×368 in Duo landscape, headers scroll away to leave more room for reading (#53, #54).

## 3.1.0 — 2026-12-20

- **Examples.** Added calculator, itinerary and visual comparison pages, plus line chart, waterfall, heatmap, Gantt and flow diagram primitives. The catalog now has 16 page shapes and 15 primitives (#38).
- **Reading and review.** Added a follow-up composer to documents and optional inline hero illustrations to podcast briefings. Updated the podcast inspector and fixed single-speaker transcripts. Examples now use more of a wide display and scroll as a single page (#26, #40–44).
- **Sharing.** Social cards use artwork and page content. The configuration CLI saves publishing destinations and illustration preferences (#24–25).
- **Reliability.** Hardened paired podcast replacement, screenshot and image validation, configuration updates, browser checks and saved review state. See the [state-machine audit](docs/state-machines.md) (#37).
- **Agent documentation.** Added a [contributor guide](AGENTS.md), [documentation index](llms.txt) and [full Markdown bundle](llms-full.txt). The site and galleries advertise the index to agents (#39).

## 3.0.0 — 2026-12-19

- **Aligned `last30days` shape with `/last30days` v5.0.1:** `scripts/build-last30days.py` now supports all 32 v5 sources and `SEARCH_ALIAS` mappings (with accessible glyphs + labels), audience register badges (`default`/`exec`/`eli5`/`creator`), story uncertainty badges (`single-source`/`thin-evidence`), optional comparison head-to-head tables, hiring/patent signal blocks, inline SVG theme icons (fixing the iOS glyph bug), and guidance on `build-last30days.py` vs. `last30days --emit=html`.
- **Unified 3-way Auto/Light/Dark theme (`scripts/shared/theme.js`):** Shared `<head>` anti-FOUC + inline SVG toggle (`localStorage['render-as-html.theme']` with `l30-theme` migration) across `last30days`, podcast pair, the 4 formerly light-only pages (`deck-review`, `execution-log`, `alternatives`, `config`), and `examples/primitives.html` (with live iframe theme sync).
- **Podcast transcript instrument & CSS slimming (`bin/render-podcast`):** Split shared vs. briefing CSS (dropping `COMMON_OVERRIDES` duplication; cutting `podcast-transcript.html` CSS from 24.2 KB to 15.4 KB while preserving `#episode-data` pair equality), and added in-transcript `<mark>` search, speaker filter chips, per-turn copy-quote-as-prompt, and briefing claim copy.
- **Single-Chrome validation & lint guards:** Batched multi-file / `--sizes 375x812,594x368` Chrome runner in `scripts/phone-check.mjs` + `scripts/validate.mjs --screenshot` passthrough (~8× faster `make phone`), dashboard scaffold markers (`extract-scaffold.mjs`), and new `lint-artifact.mjs` guards (dead `#anchor`, `--against` `data-shape` & `localStorage` key preservation with `--allow-dropped-key`, bare `outline: none`, and `--accent-2` text-contrast checks).
- **Universal `@media print`, WCAG AA a11y, `stateJSON()` copy-as-prompt, keyboard search & mobile TOC:** Added `@media print`, `:focus-visible`, `prefers-reduced-motion`, skip links, and `aria-live="polite"` across all shapes/primitives; fixed WCAG AA `--accent-2` text contrast; migrated 6 legacy copy-as-prompt shapes onto single-line `stateJSON()`; added `/` focus & `Escape` clear to `scripts/shared/search.js`; added collapsible `mobile-toc` to `index.html`, `document.html` (+ `build-document.mjs`), and `editorial.html`; trimmed all 4 oversized reference contracts below 1,500 tokens (0 `make perf` warnings).

- **Breaking:** Raised declared Node engine floor in `package.json` from `>=18` to `>=22` (oldest active LTS); CI now runs Node 24 LTS, Python 3.14, `uv 0.14.0`, and commit-SHA-pinned actions with read-only permissions.
- **Breaking:** `examples/deck-review.html` now passes `statusHtml` through an allow-list sanitizer (`p`, `strong`, `em`, `ul`, `ol`, `li`, `br`, `b`, `i`, `h3`, `code`, `div.callout`, `a[href^="http(s)://"]`), escapes slide `body` as plain text, and restricts `accent` to `#rrggbb`.
- Added shared `contracts/public-sensitivity.json` screening across `bin/render-podcast --public`, `scripts/lint-artifact.mjs --published`, `scripts/validate.mjs --published`, and `scripts/review-contracts.mjs` (covering local paths, private/tailnet networks, URL credentials, secret tokens, encoded/tag-split forms, and PII warnings without echoing values; repeatable `--allow-sensitive <kind>` override).
- Hardened local file and screenshot boundaries (`scripts/lib/local-files.mjs`, `bin/og-card.mjs`, `scripts/phone-check.mjs`, `scripts/validate.mjs`): canonicalize parent directories while rejecting file-boundary symlinks, stage `.png` screenshots in a private temp dir, validate CLI flags strictly, and fix `phone-check.mjs` symlink invocation.
- Replaced hardcoded `og:site_name` in `bin/render-podcast` with `--site-name` (defaulting to the podcast title or `render-as-html`), escaped dynamic markup in `examples/timeline.html`, fixed entity-splitting search highlights, and switched shipped network examples to RFC 5737 documentation IPs.
- Refresh README, DESIGN, SKILL and the reference contracts: fix stale step references, register lists, builder counts and tool descriptions, and tighten prose. Record the GitHub and local-install audit with the release docs.
- Share clipboard, prompt-state, search and podcast-theme logic at build time. Generate picker tables, galleries and worked shape inventories from the contracts.
- Shorten always-loaded instructions and add matched, opt-in model-to-artifact trials. The first comparison used fewer input tokens but did not show an overall speedup.

## 2.8.2 — 2026-12-14

- Preserve unvoted editorial notes and stable feedback IDs. Check example shape inventories against the registry and verify public podcast fields, companion links and image signatures.
- Build a new document from a compact text spec with `scripts/build-document.mjs`. Use `--fast` with the route harness to estimate builder context.
- Run `node scripts/validate.mjs candidate.html` for static and Chrome checks of trusted artifacts, including startup exceptions and rejected promises.

- Reader tasks now cover every shape and primitive. Comparisons report ties and missing weights, the runbook exports displayed step numbers, and chart, table and log state track the visible data.
- Podcast builds stage both files and refuse changed output without `--replace`. Generate reviewed copies with `--public` in a separate folder; published lint checks both card tags and local image availability.
- Routed the picker by reader task. Added two editable recipes, per-route reading costs and a matched-run timing sheet.

- **Added `last30days` shape** for a finished `/last30days` research run. It is built from a spec JSON by `scripts/build-last30days.py` (stdlib only), never hand-written. Layout is mobile-first: a sticky top bar with a Contents menu and an Auto/Light/Dark theme toggle (saved in `localStorage`), a scroll-spy contents rail from 980px, and an at-a-glance rail from 1280px. Features: a short-version box, a one-tap source filter, numbered stories with source chips and copy-as-prompt, pulled quotes, a claims scorecard, prediction-market odds, a sortable per-source bar chart, a filterable and sortable evidence table that becomes cards on a phone, a watch list with batch copy-as-prompt, follow-up prompts, and the engine footer. Gold file `examples/last30days.html` is built from `examples/last30days.spec.json`; contract in `references/shapes/last30days.md`.

## 2.8.1 — 2026-12-03

Phone fixes and podcast-renderer agreement with podcastify (2026-12).

- **`bin/render-podcast` output now passes the skill's own lint.** Both pages declare `<html data-shape="podcast">`; before, every rendered page failed `lint-artifact.mjs` with "missing data-shape".
- **`bin/render-podcast` shows every guest.** A two-guest episode showed one guest, with the episode description in place of a bio. Each guest now gets a row, and a bio comes only from that person's own entry in the package `terms`.
- **`examples/editorial.html` no longer scrolls sideways on a phone.** The base grid track was a bare `1fr`, which grows to its widest unbreakable child (610px content in a 375px viewport). It is now `minmax(0, 1fr)`.
- **`examples/execution-log.html` search field is 16px**, so iOS does not zoom the page on focus.
- Added `make phone`: runs `scripts/phone-check.mjs` over the gallery and every example. It needs a local Chrome, so it is not part of `make check`.
- Pinned the test runner (`pytest==9.2.0`) and moved CI to Node 22 (Node 20 is past end of life).

## 2.8.0 — 2026-07-26

Shape refresh: two recent real-world artifact patterns are now first-class contracts.

- **Added `execution-log` shape** for observed runs, branch telemetry, CI/build state, agent workflows, and other phase-plus-event-stream artifacts. It composes the existing `log-stream` primitive rather than adding a duplicate primitive.
- **Added `deck-review` shape** for slide approval/preview workflows: status memo, slide preview, talk track, local per-slide notes, send-back export, and an optional WebCrypto encrypted payload gate.
- Added canonical synthetic examples for both new shapes, keeping private source content out of the public repo.
- Refreshed the gallery, dashboard, concept graph, document example, README, and version surfaces so they agree on twelve page shapes, ten primitives, and hybrid register usage.
- Extended the performance harness with shape registration coverage so future shape additions cannot skip the example, reference, gallery, or `SKILL.md` wiring.

## 2.7.1 — 2026-07-14

The gallery eats its own cooking.

v2.7.0's tightened feature floor exposed something embarrassing: `examples/index.html` and `examples/primitives.html` — the two pages that *showcase* interactive artifacts — contained zero `<script>`, `<button>`, or `<input>` elements. They had been clearing the "≥3 HTML-native features" bar purely because the words "search," "filter," and "toggle" appeared in their prose. They were reclassified as reference surfaces as a stopgap. Now they're actual instruments:

- **Example gallery**: live search across every shape/title/description with in-place `<mark>` highlighting, multi-select register chips (reading / instrument / briefing / sub-pattern / reference), a live count that always reports against all 12, a visible clear on every filter, and an empty state. 0 → 4 real HTML-native features.
- **Primitives reference**: search across all ten contracts (pick-when / required / interaction / avoid), chart-vs-table chips, a scroll-spy that marks the primitive you're reading in the contents, live count, visible clear, empty state. 1 → 5 real features.
- **The `--reference` carve-out is gone for both.** Every page under `examples/` now faces the full artifact gate; only the single-primitive frames in `examples/primitives/` (which showcase one feature in isolation by design) still skip the floor. A test locks this in.

Also fixed: `review-contracts.mjs`'s copy-as-prompt trigger used a regex that spanned unrelated elements (`<button…[anything]…copy as prompt…</button>`), so any button plus a prose mention of the phrase anywhere later on the page falsely demanded the state delimiter. It's now a per-button scan, matching `lint-artifact.mjs`. This surfaced the moment the primitives page gained its first button — the fix ships with a regression test. Stale "Nine canonical primitives" in that page's meta description corrected to Ten.

Every control was verified by driving the real pages in a headless browser, not just by passing the linter.

## 2.7.0 — 2026-07-13

Eight audit-driven improvement plans, executed and reviewed. Nothing in the artifact contract changed; the quality gates around it got materially stricter, and the always-loaded context got smaller.

**Quality gates**

- **CI, at last.** `.github/workflows/ci.yml` runs `make check` on every push to `main` and every PR. `make check` is the single answer to "does the repo pass?" — pytest, the perf harness, and the four Node linters, in one command.
- **The feature floor now measures markup, not prose.** The "≥3 HTML-native features" gate was matching the *words* "search", "filter", "toggle", "sort", and "highlight" anywhere on the page — including in prose and CSS. The five detectors are now anchored to real markup and behavior (`type="search"`, `data-sort`, `aria-pressed`, `scrollIntoView`, `classList.add/toggle(`, …). Consequence, and it's the honest one: `examples/index.html` and `examples/primitives.html` were clearing the artifact floor on phantom matches — they have no interactive markup at all — and are now linted as reference surfaces (`--reference`) rather than artifacts. The 13 shape examples all still clear the floor on real features.
- **Dead-control scan widened** to `querySelectorAll` and compound selectors (`querySelector('#chart .bar')` was silently unchecked). **Token drift check** now sees 3-, 4-, and 8-digit hex, not only 6-digit.
- **copy-as-prompt delimiter check** no longer fires on a prose mention of the phrase — only on a real control.
- **One vocabulary, machine-enforced.** The shared HTML-invariant rules (required meta, feature table, external-resource patterns) live in `scripts/lib/html-checks.mjs`, imported by both Node linters. `scripts/perf_harness.py` keeps a deliberate Python mirror (the harness must run without Node) and a new parity test fails the suite if the two ever drift.
- **Version drift** is gated by `scripts/check-versions.mjs` (added in 2.6.3): SKILL.md frontmatter is canonical and every release surface must match.

**Correctness**

- `bin/render-podcast`: URLs from the episode package are scheme-checked before becoming live `href`s (a `javascript:`/`data:` URL in scraped show-notes was previously rendered as a clickable anchor). Malformed or `episode`-less packages now exit 1 with a one-line message instead of a traceback.
- `bin/render-podcast` ↔ canonical-example parity is now tested: every id and styled class the examples wire up must appear in real rendered output. The dark-mode `@media`→`body.dark` rewrite was **dead code** — the example stopped using `prefers-color-scheme` some releases ago — so it's deleted and replaced with an assertion that fails loudly if the example's palette block drifts.
- `bin/og-card.mjs`: discovers Chrome/Chromium (env override + candidate probe) instead of hardcoding one macOS path; uses a unique temp dir and cleans it up on failure; and `--inject` no longer reports success while injecting nothing when the artifact has no `twitter:card` tag.

**Context load**

- `SKILL.md` §Design system's deep contract (sticky-rail collapse invariant, density metrics, interactivity rules) moved to `references/design.md`, loaded on demand via the preflight `READ:`. SKILL.md drops ~1,000 tokens (12,621 → 11,617) off every invocation.
- The perf harness stopped lying about deferral: it was counting SKILL.md-internal sections as "on-demand reference" (a claimed 34% that loads every time). It now measures `references/` as the real deferred load, and `perf/baseline.json` carries only the fields the gates actually check.

## 2.6.3 — 2026-07-12

- Added `scripts/check-versions.mjs` — version-drift checker: SKILL.md frontmatter is the canonical version; every release surface (README, index.html, gallery/primitives/podcast example footers, `bin/render-podcast`) must carry the same string. Gated by a new test in `tests/test_linters.py`.
- Introduced this CHANGELOG.
- Corrected the example-gallery primitives card: ten canonical primitives (scatter was missing from the count and the list).
- README "What's in here" now documents `bin/og-card.mjs`.
- This version also stamps the previously-unversioned feature set shipped in `e0278cb` past the v2.6.2 tag: artifact lint gate (dead-script + dead-control + og:image checks in `scripts/lint-artifact.mjs`), `bin/og-card.mjs` social-card generator, scatter primitive (10th), per-shape reference contracts (`references/shapes/*.md`), and `DESIGN.md` canonical tokens + `scripts/check-tokens.mjs`.

## 2.6.2 — 2026-05-31

- Added Architecture diagram to README.

## 2.6.1 — 2026-05-30

- Progressive disclosure of primitive + editorial contracts (compact inline stubs in SKILL.md; full contracts load on demand from `references/`).

## 2.6.0 — 2026-05-30

- Podcast contract split + harness audits.

## 2.5.0 — 2026-05-30

- Contract/QA hardening + perf harness (`scripts/perf_harness.py` with committed baseline).

Older history lives in git tags (`git tag -l` / `git log v2.0.0..v2.5.0 --oneline`).
