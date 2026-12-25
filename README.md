# render-as-html

> An agent skill and design system for HTML files that are the artifact itself. Filters, sortable tables, SVG charts, drag-and-drop boards, copy-as-prompt buttons. You edit the page in the browser, paste an instruction back, and your coding agent updates the file.
>
> Inspired by [@trq212's "Unreasonable Effectiveness of HTML"](https://x.com/trq212/status/2052809885763747935).

**Version 3.2.0** · live design system at **https://twidtwid.github.io/render-as-html/** · canonical primitives at [`examples/primitives.html`](https://twidtwid.github.io/render-as-html/examples/primitives.html).

[What changed in 3.2.0](CHANGELOG.md) · 16 page shapes and 15 chart and table primitives.

## Install

Works with any `SKILL.md`-compatible coding agent (Claude Code, Codex, Cursor, OpenCode, Antigravity, etc.).

The JavaScript tools require Node.js 22 or newer. The Python builders use `uv` in the commands below. Browser checks require Chrome or Chromium.

**Universal (`~/.agents/skills`)**

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/twidtwid/render-as-html ~/.agents/skills/render-as-html
```

**Claude Code**

```bash
git clone https://github.com/twidtwid/render-as-html ~/.claude/skills/render-as-html
```

**Codex**

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
git clone https://github.com/twidtwid/render-as-html "${CODEX_HOME:-$HOME/.codex}/skills/render-as-html"
```

Restart the agent. Then say `make an HTML artifact for this`, `turn this into an interactive HTML file`, `update this HTML artifact`, or `/render-as-html`.

By default, output lands at `~/Reports/<YYYY-MM-DD>-<slug>.html` and opens in your browser. That file is the artifact: edit it directly, or feed it back to the model with a follow-up.

The commands above track `main`. Update with `git -C <install-path> pull`. To pin this release instead, replace `git clone` with `git clone --branch v3.2.0` when installing.

### Skill and plugin cache hygiene

A cached plugin can shadow an updated checkout in `$HOME/.claude/skills` or `$HOME/.agents/skills`. Check the loaded `SKILL.md` path in your harness. Compare its version and `pwd -P` with the checkout you updated. Use the harness plugin manager to update or uninstall the stale copy. If removing a cache manually, check for local edits and move aside only the duplicate version. Restart the session and verify the loaded path again.

## For agents & LLMs

Machine-readable entry points are hosted alongside the design system and kept in sync by `make sync`:

- **[`llms.txt`](https://twidtwid.github.io/render-as-html/llms.txt)** — curated [llmstxt.org](https://llmstxt.org/) Markdown index (~3k tokens) mapping all 16 shapes, 15 primitives, contracts, and references.
- **[`llms-full.txt`](https://twidtwid.github.io/render-as-html/llms-full.txt)** — single-fetch concatenated Markdown bundle (`SKILL.md`, `DESIGN.md`, `AGENTS.md`, and all `references/*.md`) for one-shot context loading.
- **[`SKILL.md`](SKILL.md)** — primary runtime skill contract for Claude Code, Codex, Cursor, OpenCode, and Antigravity.
- **[`AGENTS.md`](AGENTS.md)** — concise operational guide for coding agents modifying this repository (single sources of truth, verification commands, invariants).
- **JSON registries & CLI router** — [`contracts/shapes.json`](contracts/shapes.json), [`contracts/primitives.json`](contracts/primitives.json), and `node scripts/route.mjs '{"task":"compare options"}'`.
- **HTML discovery tags** — `index.html` declares `<link rel="alternate" type="text/markdown" href="llms.txt">`, `<link rel="alternate" type="text/markdown" href="SKILL.md">`, and `<link rel="describedby" href="llms.txt">`.

## Why this exists

This repo builds on [@trq212's HTML-artifact philosophy](https://x.com/trq212/status/2052809885763747935). The claim I'm borrowing: HTML can be the file you keep, rather than an export, preview, or PDF-like rendering of another canonical document. The browser artifact becomes the working surface and the source of truth.

Thariq's key move is that HTML lets the artifact control layout, styling, state, interaction, and round-trip edits directly. The browser handles the parts it does better: live filters, sortable headers, SVG charts, cross-highlighting, drag-and-drop, sliders, checkboxes, copy-as-prompt buttons. You mutate state in the browser, copy a precise instruction, paste it into the model, update the `.html` file, and keep going.

My contribution is the design system and page-shape contracts around that idea: a local, inspectable, editable HTML file that still works the second time you open it.

## Scope

`render-as-html` is a design system and skill for writing and updating standalone HTML artifacts. No bundled script fetches URLs, parses arbitrary exports, or crawls repos; when the user supplies a URL, the agent fetches the full source as `SKILL.md` describes. Deterministic builders handle podcast packages, completed research, sectioned prose, dashboards, articles and weighted comparisons. For other work the agent authors or edits HTML directly.

## Structured first renders

The dispatcher supports 15 shapes. Use Node 22 or later and install `python3` for `last30days`. Run from this directory with a new HTML filename. The parent directory must exist.

```sh
node scripts/build-artifact.mjs --shape dashboard --published tests/fixtures/dashboard.json report.html
node scripts/build-artifact.mjs --shape comparison - rooms.html < tests/fixtures/comparison.json
node scripts/build-artifact.mjs --shape last30days --validate --inject-og - brief.html < examples/last30days.spec.json
```

The dispatcher reads one JSON object from a file or stdin (`-`). It uses the same templates as the direct scripts below. Each accepts `spec.json new.html`. Use plain text and a calendar date like `2026-06-12`. Keep permanent IDs unique. Use letters, digits, underscores and hyphens. Use lowercase slugs starting with a letter for document sections.

| Entry point and example | Input and behavior |
|---|---|
| [`scripts/build-dashboard.mjs`](tests/fixtures/dashboard.json) | Supply `title`, `date`, `columns` and `rows`. Add `subtitle`, `description`, `footerNote`, `kpis` with label, value and optional detail, and `categories` as strings or ID/label pairs. Each column has a key and label. Set `sortable:false`, `isMono:true`, `align:"right"` or `align:"center"` as needed. With `isLink:true`, a URL value displays its hostname. A text value links to the row’s `url`. Each row has an ID, column values and optional category, starred flag and note. Filters preserve totals and hidden notes. |
| [`scripts/build-editorial.mjs`](tests/fixtures/editorial.json) | Supply `title`, `dek`, `date`, `thesis`, a list of text `takeaways` and `sections`. Each section takes an ID, title, claim and either `body` or `paragraphs`. Include evidence text and arrays of entity and source IDs. Define `entities` with ID, name, category, note and optional URL. Define `sources` with ID, label and URL. The inspector highlights names. Filters intersect and the feedback prompt includes all claims. |
| [`scripts/build-comparison.mjs`](tests/fixtures/comparison.json) | Supply `title`, `subtitle`, `date`, `verdict` and at least two `options` as names or ID/label pairs. Each criterion in `criteria` has an ID, label, optional unit, direction (`higher` or `lower`) and weight (0–5 in half steps). Key `scores` by criterion ID, then option ID, or supply numeric rows in option order. Each row scales from worst to best, with equal values scoring halfway. Zero weights exclude a row. Ties share rank. |
| [`scripts/build-document.mjs`](tests/fixtures/document.json) | Supply `title`, `description`, `date` and `sections` with ID, title, a text array of paragraphs and optional evidence. |
| [`scripts/build-timeline.mjs`](tests/fixtures/timeline.json) | Group dated `events` by `eras`. Each era has a title. Each event has a title, date and optional body, tags and URL (`url`). Jump by era or filter by tag. |
| [`scripts/build-runbook.mjs`](tests/fixtures/runbook.json) | Give ordered `steps` a title and optional body, `command` or `commands` array, warning and rollback instructions. Commands copy as text. |
| [`scripts/build-triage-board.mjs`](tests/fixtures/triage-board.json) | Give 3–5 `columns` and `cards` unique IDs and titles. Set each card’s `column` to a column ID. Optional fields include body, note and nonnegative cost (default 1). Set `budget` to a column ID and positive limit as in the fixture. |
| [`scripts/build-developer.mjs`](tests/fixtures/developer.json) | Give `files` a path and `lines` with number, code and type (`ctx`, `add` or `del`). Attach a `finding` with title, body and severity (`critical`, `warning` or `nit`) to at least one line. |
| [`scripts/build-execution-log.mjs`](tests/fixtures/execution-log.json) | Supply `phases` with title and status (`done`, `pending`, `running`, `warn` or `error`). Each event in `events` needs time, message and level (`info`, `warn`, `error` or `ok`). |
| [`scripts/build-network-map.mjs`](tests/fixtures/network-map.json) | Supply at most 30 `nodes` (`id`, `label`, optional `group`, `detail` and `url`) and 30 `edges` (`from`, `to`, optional `label`). Filter by group or search, select nodes to highlight connections, and press `Escape` to clear. |
| [`scripts/build-calculator.mjs`](tests/fixtures/calculator.json) | Supply `inputs` (`id`, `label`, `min`, `max`, `step`, `value`), `breakdown` rows (`id`, `label`, nonnegative `weight`, `factors` array of input IDs; use `[]` for fixed fees), and optional `presets` (`label`, `values` map). Defaults to `USD`. |
| [`scripts/build-itinerary.mjs`](tests/fixtures/itinerary.json) | Supply `days` (`id`, `title`, optional `date`, `items`). Each stop has `id`, `time`, `title`, nonnegative `cost`, `status` (`booked`, `tentative` or `backup`), and optional `detail`, `url`, `note` and `transit` (`mode`, `duration`, `detail`). Swaps leave the budget until replaced; defaults to `USD`. |
| [`scripts/build-deck-review.mjs`](tests/fixtures/deck-review.json) | Supply a unique `deckId` and `slides` (`id`, `title`, optional `lines`) with either `headline` + `body` (optional `kicker`) or inline raster `image` + `alt`. Verdicts and notes persist in local browser storage; the file is unencrypted. |
| [`scripts/build-visual-compare.mjs`](tests/fixtures/visual-compare.json) | Supply `pairs` (`id`, `title`, `before`, `after`, optional `note`), where each side has an inline JPEG/PNG data URI `image` and `alt`. Drag or slide the wipe divider, inspect in the 2× lightbox, and filter by verdict. |
| [`scripts/build-last30days.py`](examples/last30days.spec.json) | Use the [finished research schema](references/shapes/last30days.md). Optional `heroImage` (or `--hero`) accepts an inline base64 or local PNG, JPEG, WebP, or GIF with optional `heroAlt` and `heroCaption`. On phones, filtering searches all evidence. On desktop, hide the right sidebar to widen the brief. |

Timeline, runbook, triage-board, developer and execution-log require `title` and `date`; add `subtitle`, `context`, `author`, `source` and `sourceUrl` for provenance. Network-map, calculator, itinerary, deck-review and visual-compare also require `title` and `date` (with optional `subtitle` or `description`). Slide and visual-compare pair images require inline base64 JPEG or PNG data URIs. Edits stay in this tab (except deck-review browser storage); copy the prompt before closing.

For a ranked dashboard, add `barChart` with a title, optional subtitle and items. Give each item a matching row ID, label, nonnegative numeric value and optional displayValue and category. For multiple measures add `metrics`, an array of keys, labels and optional suffixes. The chart reads each numeric key from the item or the matched row. Switching measures recomputes ranks and scale across the full dataset.

All 15 JSON dispatcher shapes — including `document`, `comparison`, `editorial`, and `last30days` — accept `--hero <file>` (with optional `--hero-alt` and `--hero-caption`) or `heroImage` in JSON. Supply a complete, valid inline base64 JPEG, PNG, WebP, or GIF data URI or a local raster file path (relative to the input JSON file, or the current working directory for `--hero` and stdin). Prepare art in parallel with the spec. Use `--no-illo` to suppress the reminder for an immediate draft. The builder never contacts an image service.

Use `--validate` for static and three-size browser checks. Add `--inject-og` for the 1200×630 sibling card and metadata. The dispatcher’s `--published` implies both and adds publication checks. It prints elapsed milliseconds and paths. The build and validation commands never upload files. Keep the validated HTML and PNG together. If validation fails, the first-render HTML remains available for correction. Edit it and run `node scripts/validate.mjs --inject-og --published report.html` again.

For `/last30days`, start optional hero art alongside research. Use the saved raw Markdown to prepare the [brief spec](references/shapes/last30days.md). Terminal progress may omit sources. Build and check both files in one pass.

```sh
node scripts/build-artifact.mjs --shape last30days --validate --inject-og --published spec.json brief.html
```

Inspect `brief.html` and `brief.og.png` before [sharing](#sharing-the-output).

## Architecture

Input → shape routing in `SKILL.md` → one of four routes (custom HTML, podcast builder, research builder, or structured JSON builder) → a self-contained HTML file that round-trips back through copy-as-prompt:

```mermaid
flowchart LR
    IN["Input<br/>brief · file · URL · episode.json"] --> SK["SKILL.md<br/>pick shape + primitives"]
    SK -->|"load on demand"| REF["references/<br/>shape + primitive contracts"]
    SK --> R{"render path"}
    R -->|"custom HTML or updates"| AG["agent writes HTML"]
    R -->|"podcast package"| CLI["bin/render-podcast"]
    R -->|"research spec"| BRIEF["build-artifact.mjs --shape last30days"]
    R -->|"structured JSON"| DOC["scripts/build-artifact.mjs"]
    DOC --> OUT
    BRIEF --> OUT
    AG --> OUT["self-contained .html<br/>~/Reports/"]
    CLI --> OUT
    OUT -->|"copy-as-prompt round-trip"| SK
```

Contracts load **on demand** from `references/`. The delivered HTML remains the source of truth, including when a builder created the initial file.

## What's in here

- `SKILL.md` — read this first. Page shapes, design system, canonical primitives, copy-as-prompt, and the "flatten it to static text: what disappears?" bar. Each shape and primitive has a picker entry in the generated tables; the full contract loads on demand from `references/`.
- `AGENTS.md` — concise contributor guide for coding agents working inside this repository.
- `llms.txt` & `llms-full.txt` — auto-generated (`make sync`) LLM index and single-fetch Markdown documentation bundle served at the GitHub Pages root.
- `DESIGN.md` — the canonical design tokens in the [design.md](https://github.com/google-labs-code/design.md) format. The single source of truth for the palette/type that `SKILL.md` and `index.html` derive from. Internal build input, not a user-tunable knob.
- `index.html` — the design system as a single file (the live link above).
- `examples/` — the gallery (`index.html`) plus nineteen self-contained artifacts: one per page shape (with `podcast-transcript.html` as the podcast sibling view), the `checklist` sub-pattern, and the canonical-primitives reference. Browse the [example gallery](https://twidtwid.github.io/render-as-html/examples/).
- `contracts/` — the shape and primitive registry (`shapes.json`, `primitives.json`), `podcast-public.json`, and `public-sensitivity.json`; `scripts/sync-generated.mjs` writes the generated picker, gallery and inventory blocks from them.
- `references/` — on-demand contracts for shape references, primitives, the detailed design rules, and the two editing recipes (`alternatives.html`, `config.html`).
- `bin/render-podcast` — Python CLI that consumes podcastify's `episode.package.json` and writes a `podcast-at-a-glance.html` + `annotated-transcript.html` pair matching the canonical examples. Usage: `uv run python bin/render-podcast <package.json> [-o OUT_DIR]`. Changed destinations are protected unless `--replace` is explicit. For sharing, generate `--public -o shared/` and [review the pair](references/shapes/podcast.md).
- `scripts/build-document.mjs` creates a new prose document with section filtering, evidence disclosures, linked contents and per-section prompts. Try `node scripts/build-document.mjs tests/fixtures/document.json pilot.html`. [Spec example](tests/fixtures/document.json). Text fields are literal; use a custom document for markup, charts or linked sources.
- `scripts/build-last30days.py` builds a [research brief](references/shapes/last30days.md) at a new path. Usage: `uv run python scripts/build-last30days.py spec.json brief.html`.
- `bin/og-card.mjs` — renders an editorial 1200×630 social-card PNG from an artifact's title, description, shape register, design tokens, and real content signals (embedded artwork/`illo`, podcast takeaways, `last30days` source bars, KPIs, or section outlines) via headless Chrome (`--theme light|dark`), and with `--inject` writes `og:image`/`twitter:image` into `<head>` (`node bin/og-card.mjs <artifact.html> --inject`). For combined validation use `scripts/validate.mjs --inject-og` instead.
- `scripts/config.mjs` — manages user preferences outside the repo (`~/.config/render-as-html/config.json`) for publish destination (`local`, `tailscale-internal`, `tailscale-funnel`, `ht-ml.app`, `fly-sprite`, `cloudflare-pages`, `github-pages`) and default `illo` hero illustrations (`enabled: true`, `character: cadence`, overridable via `RENDER_AS_HTML_ILLO=0` and `RENDER_AS_HTML_ILLO_CHARACTER=<name>`).
- `tests/` — pytest suite (`uv run --isolated --with pytest==9.2.0 python -m pytest tests/ -q`, plus `make test-phone` for browser checks) and the fixture both canonical podcast examples render from.
- `scripts/perf_harness.py` — optimization harness for skill-token load, renderer speed, shape and primitive coverage, and HTML source-document invariants (`uv run python scripts/perf_harness.py --check`).
- `scripts/lint-artifact.mjs` — runs the mechanical contract checks against any artifact path (`node scripts/lint-artifact.mjs <file.html>`). `--against prior.html` checks an update, `--longform` enforces the 30 KB floor, and `--published` checks a public copy, its cards, and high-confidence sensitivity rules (`--allow-sensitive <kind>` overrides one category when intentional).
- `scripts/check-tokens.mjs` — hard-fails when the palette in `SKILL.md` drifts from `DESIGN.md`, and warns about canonical values missing from `index.html` (`node scripts/check-tokens.mjs`).
- `scripts/review-contracts.mjs` — accessibility and markup contract lint over the repo's example HTML.
- `scripts/validate.mjs` — runs the static linter, then Chrome checks at 375px for trusted candidates; see [Validate a candidate](#validate-a-candidate).
- `scripts/browser-tasks.mjs` — interactive browser suite over the trusted examples (`make browser-tasks`, with `--generated --round-trip` for the generated fixtures and round-trip module).
- `LICENSE` — MIT.

## Page shapes

Pick the shape by the reader's task and source evidence. [The picker](SKILL.md#page-shapes-pick-before-designing) mirrors the registry. For structured inputs, `node scripts/route.mjs '{"task":"compare options"}'` resolves a task, optional package schema, finished research flag (`researchComplete`) or explicit `override`; unresolved requests return `ask`. See [two tested editing recipes](references/edit-recipes.md).

Sixteen shapes, each with a contract covering layout, required primitives, density and what to avoid:

| Shape | For | Distinct because |
|---|---|---|
| `dashboard` | Network scans, ops data, device explorers | Multi-column, filter bar, dense tables, charts |
| `document` | Plans, specs, briefings, essays | Single column, sticky TOC, per-section copy |
| `timeline` | Diaries, logs, retros, project histories | Vertical spine + date markers + event cards |
| `runbook` | DR, deploy guides, machine rebuilds | Sticky progress bar, per-step checkboxes, code-block copy buttons |
| `comparison` | "X vs Y vs Z" decision matrices | Items as **columns**, criteria as **rows**, weight sliders |
| <code>network&#8209;map</code> | People graphs, brain backlinks, dependencies | Big SVG canvas, click-to-focus, edge highlights |
| <code>triage&#8209;board</code> | GTD reorg, inbox triage | Drag cards between Now/Next/Later/Cut columns |
| `developer` | PR writeups, code review | Annotated diffs, severity findings, file nav |
| `editorial` | Deep essays, research synthesis, analytical memos | Sustained argument front-to-back, italic thesis, entity inspector rail |
| <code>execution&#8209;log</code> | Builds, CI runs, repo sweeps, agent workflows | Phase strip + progress + timestamped event stream with filters |
| <code>deck&#8209;review</code> | Slide deck review and approval workflows | Status memo + slide preview + per-slide notes + send-back export |
| `last30days` | A completed research run and synthesis | Stories, quotes, source filters, odds, sortable evidence and a watch list |
| `podcast` | Podcast episodes from the podcastextract pipeline | Briefing + transcript pair, episode hero + thesis + takeaways + claims + term inspector, hide-sidebar focus mode |
| `calculator` | Budgets, pricing models, capacity sizing, cost estimators | Scenario presets, synced sliders and numeric inputs, live KPI rollups, dynamic waterfall SVG |
| `itinerary` | Trips, multi-day plans, conference schedules | Day tabs, booking status badges, transit cues, live budget rollup, Keep/Swap/Cut controls, prep checklist |
| <code>visual&#8209;compare</code> | Design critiques, mockups, illustration rolls, before/after options | Interactive wipe slider, side-by-side cards, keyboard lightbox zoom, Favorite/Keep/Reject votes |

## Canonical primitives

The page shapes are built out of fifteen reusable chart and table primitives. They share one palette, one type system, and one set of interaction rules, so a dashboard and a developer artifact feel like the same system.

| Primitive | Pick when |
|---|---|
| `donut` | 2–5 mutually exclusive categories where the proportion matters at a glance |
| `bar` | ≤12 items where order matters and one magnitude per item is the signal |
| `sparkline` | 2–4 hero metrics where the current value and recent trend are the one-glance read |
| `stacked-bar` | Categories sum to a meaningful whole each period; 7–30 periods |
| `topology` | Connections are the point and there are ≤30 nodes |
| `dense-ops-table` | A flat list of records keyed by an identifier, with ≥6 rows and filter/sort as the central interaction |
| `comparison-matrix` | An X vs Y vs Z decision matrix with shared criteria and live weight tuning |
| `annotated-diff` | Code changes or line-anchored critique where the diff and its comments sit together |
| `log-stream` | A tail of timestamped events with a categorical level, read newest first |
| `scatter` | Two well-spread dimensions across ≥10 points where the relationship is the signal |
| <code>line&#8209;chart</code> | 2–5 continuous series across an ordered time axis where trends, slopes, and threshold crossings are the signal |
| `waterfall` | A starting total moving through signed additions and reductions to a net total |
| `heatmap` | A 2D row-by-column matrix where intensity patterns and threshold hotspots are the signal |
| `gantt` | Parallel tracks with start/end windows, milestones, dependencies, and a schedule cutoff |
| <code>flow&#8209;diagram</code> | A directed lifecycle, pipeline, or state machine where ordered transitions, guards, and failure branches are the signal |

Each one has a live reference with code at [`examples/primitives.html`](https://twidtwid.github.io/render-as-html/examples/primitives.html). Its full contract (when to pick, required pieces, interactions, what to avoid) lives in `references/primitives/<id>.md`; `SKILL.md` carries the generated picker. The referenced [design system page](https://twidtwid.github.io/render-as-html/#charts) shows the live primitives.

Five rules cut across all of them: one palette, subgrid for cross-row column alignment, every filter has a visible clear, color is never the only signal, and counts reflect the underlying data rather than the filtered view.

## Validate a candidate

Run `node scripts/validate.mjs candidate/review.html` on **trusted local HTML only**. This runs static checks before executing scripts in Chrome with file access enabled. It checks 375px layout, control sizes, uncaught errors and unhandled rejections during startup. Test the actual reader task separately. For static checks only use `scripts/lint-artifact.mjs`.

- Updates: add `--against prior/review.html` with a separate, immutable prior. Keep the intended basename. Use `--allow-dropped-id ID` only for intentional removals. The validator leaves the prior untouched. Only `--inject-og` updates the candidate.
- Long sources: add `--longform` for the 30 KB floor.
- Publishing: use `--inject-og --published` to stage and check the card and HTML in one Chrome session. This defaults to 1440×900, 375×812 and 594×368. Use `--sizes` to override the list. Use `--published` alone to check an existing card. Pass either generated podcast page to validate both, with matching prior filenames for updates. This checks card metadata, local image signatures, high-confidence sensitivity rules (`contracts/public-sensitivity.json` — local paths, private/tailnet networks, URL credentials, common secret formats as hard fails; non-example emails/phone numbers as warnings; repeat `--allow-sensitive <kind>` when intentional), the public field list, matching embedded data and sibling links. It is a heuristic guard for trusted local HTML — it does not fetch URLs, decode images or replace editorial review of confidential prose. Review both pages and verify hosted assets separately.

## Optimization guard

Run `node scripts/benchmark-builders.mjs 3` for three alternating trials. Supply a second argument with an older checkout to benchmark its original commands. The benchmark times fresh Node processes and browser teardown, compares injected HTML byte-for-byte and reports samples and medians in milliseconds. The end-to-end sample starts with a ready JSON fixture and ends with locally validated HTML and PNG.

Check installation drift without writing: run `node scripts/check-versions.mjs` here, then compare `rg '^version:' SKILL.md ~/.codex/skills/render-as-html/SKILL.md ~/.claude/skills/render-as-html/SKILL.md` for existing copies. In each skill directory check `pwd -P`, `git rev-parse --show-toplevel HEAD`, and `git status --short -- .`. After a release verify the intended target and revision, start a fresh agent session and inspect a newly generated comparison with zero weights. Do not overwrite a dirty or ambiguous install.

Edit the picker and example metadata in `contracts/{shapes,primitives}.json` and reusable JavaScript in `scripts/shared/`. Run `make sync` and commit the generated sections with their sources. Only marked sections are rewritten; the HTML stays directly editable and needs no runtime imports. `make generated` checks drift without writing.

For opt-in model timing and results, see [controlled trials](plans/README.md#controlled-trials). Those calls consume model usage and never run in CI.

Run `make check` before changing the skill contract, examples, primitives, or `bin/render-podcast`. It checks generated sections for drift, runs the pytest suite and the perf harness, checks tokens, versions and contracts, and lints the example artifacts. CI runs the same command on every push to `main` and every PR, plus a separate browser job that runs the phone-check tests and `make browser-tasks BROWSER_TASK_FLAGS="--generated --round-trip"`. The harness times the podcast renderer on the small fixture, a scaled fixture, and a complex synthetic Lenny's Podcast fixture based on public episode metadata from ["How to build a company that withstands any era"](https://www.lennysnewsletter.com/p/how-to-build-a-company-that-withstands). It also audits shape/primitive registration and the "HTML is the source document" contract.

Compare `uv run python scripts/perf_harness.py --route document` with `--route document --fast` for approximate authoring context. `--fast` skips reading full examples for supported structured first renders. These estimates exclude the user’s source material and do not measure elapsed model time.

## The bar

Ask what would disappear if this were flattened into a static text document. If only the SVG diagram disappears, it's styled prose, not a real HTML artifact. Try again. Aim for at least three HTML-native features: a live filter, click-to-cross-highlight, inline charts, toggles, copy-as-prompt, drag-and-drop. Pick the three the task needs.

## Sharing the output

The skill emits a vanilla `.html` file. Serve it locally, over Tailscale Serve / Funnel, on GitHub Pages or S3, with `uv run python -m http.server`, or however else you host static files. By default, generated artifacts should be self-contained and make no external network requests.

Treat generated HTML as sensitive. It can embed private report text, file paths, internal hostnames, local IPs, account names, or other details that got pulled in while building the artifact. `SKILL.md` covers the publish-only scan and validation steps for pages you choose to share.

### Publish one page on ht-ml.app

**Anyone can read or index the page and image.** Review both before uploading. Use a simple filename like `brief.html` with `brief.og.png` beside it.

```sh
node scripts/publish-html-app.mjs brief.html
```

Add `--dry-run` to check locally without network access. The publisher repeats the sensitivity scan without overrides, uploads both files and sets absolute social URLs in the hosted copy. It verifies the live HTML metadata and PNG bytes before printing both links. Local files stay unchanged.

Each run creates a new site. The update key stays in memory for this run only. If a later step fails, the page may already be public. Use a multi-file host for podcast pairs.

## Credits

- Editorial mascot illustrations & character system: [illo](https://github.com/tmchow/illo-skill) ([illo-skill.com](https://illo-skill.com)) by Trevin Chow
- HTML-artifact framing and copy-as-prompt pattern: [@trq212](https://x.com/trq212), ["The Unreasonable Effectiveness of HTML"](https://x.com/trq212/status/2052809885763747935)
- Content-matched-shapes idea: [clockless-org/html-anything](https://github.com/clockless-org/html-anything)

## License

MIT
