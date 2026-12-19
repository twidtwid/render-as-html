# AGENTS.md — Contributor Guide for Coding Agents

Operational rules for agents editing the `render-as-html` repository. If you are **using** this repo as a skill to generate an HTML artifact, read [SKILL.md](SKILL.md) instead.

## Single Sources of Truth (Do Not Hand-Edit Generated Blocks)

- **`contracts/shapes.json` & `contracts/primitives.json`** drive the shape/primitive registries.
- **`scripts/shared/*.js`** (`clipboard.js`, `state.js`, `search.js`, `escape-rx.js`, `theme.js`) drives shared browser helpers inlined at build time.
- **`DESIGN.md`** holds the canonical palette tokens (`scripts/check-tokens.mjs` enforces parity with `SKILL.md`).
- **`SKILL.md` frontmatter `version:`** is the canonical version (`scripts/check-versions.mjs` enforces parity across 10 files).
- **Never hand-edit** `<!-- generated:... -->`, `/* shared:... */`, `llms.txt`, or `llms-full.txt`. Edit the source contract/doc and run `make sync`.

## Repository Map

| Path | Role |
|---|---|
| `SKILL.md` | Always-loaded skill prompt (keep lean; checked against token ceiling in `scripts/perf_harness.py`) |
| `contracts/` | `shapes.json`, `primitives.json`, `public-sensitivity.json`, `podcast-public.json` |
| `examples/` | Gold page shapes (`examples/<id>.html`), gallery (`examples/index.html`), and canonical primitives (`examples/primitives/NN-*.html`) |
| `references/` | On-demand contracts for thick shapes (`references/shapes/`), all primitives (`references/primitives/`), design rules, and edit recipes |
| `scripts/` | Build/sync (`sync-generated.mjs`), routing (`route.mjs`), builders (`build-document.mjs`, `build-last30days.py`), config (`config.mjs`), lint/validation (`lint-artifact.mjs`, `validate.mjs`, `phone-check.mjs`, `browser-tasks.mjs`, `answer-tasks.mjs`) |
| `bin/` | `render-podcast` (Python CLI) and `og-card.mjs` (editorial 1200×630 PNG card renderer + `<head>` injector) |
| `docs/state-machines.md` | Canonical map of the 7 implicit state machines (M1–M7), invariants, and regression tests |
| `llms.txt` / `llms-full.txt` | Generated LLM documentation index and single-fetch spec bundle for GitHub Pages (`make sync`) |

## Required Verification Before Committing

Run from the repository root (requires Node ≥ 22, `uv`, and Chrome/Chromium for browser suites):

```sh
make sync                                                      # regenerate synced blocks, llms.txt, llms-full.txt
make check                                                     # drift check, pytest, perf_harness, tokens, versions, contracts, lint
make phone                                                     # 375x812 mobile layout & JS error checks across examples
make browser-tasks BROWSER_TASK_FLAGS="--generated --round-trip"  # full 17-viewport interactive suite
```

Focused pytest runs use `uv run --isolated --with pytest==9.2.0 python -m pytest tests/<file>.py -q`.

## Hard Invariants & Easy Pitfalls

1. **Zero external network requests:** Every HTML file in `index.html` and `examples/` must be 100% self-contained (inline CSS, JS, and SVG; blank `<link rel="icon" href="data:,">`).
2. **Public repo privacy:** Never commit absolute home-directory paths, private/tailnet hostnames, or literal provider secret formats in code, fixtures, or tests. Construct credential-shaped test strings at runtime (`contracts/public-sensitivity.json`).
3. **Builder byte parity:** `tests/test_render_podcast.py` and `tests/test_last30days.py` assert that `bin/render-podcast` and `scripts/build-last30days.py` reproduce `examples/podcast*.html` and `examples/last30days.html`. Mirror any template fix into the builder.
4. **1:1 browser task coverage:** Adding or removing a shape/primitive in `contracts/*.json` requires a matching entry in `scripts/answer-tasks.mjs`, a gallery slot (`examples/primitives.html` for primitives; `examples/network-map.html` edges/`POS` for shapes), and updated count assertions in `tests/test_linters.py` / `tests/test_perf_harness.py`.
5. **Primitive `file://` dark-mode bridge:** Every file in `examples/primitives/*.html` must carry `:root:not([data-theme="light"])`, `:root[data-theme="dark"]`, and the `render-as-html:theme` `postMessage` listener checked by `tests/test_sma_browser.py`.
6. **WCAG AA & copy-as-prompt:** Never use `--accent-2` (ochre) as text on `--paper` (use it as a background fill with `--ink` text). Copy-as-prompt handlers must use single-line `stateJSON()`, monotonic request guards, and invalidate visible fallback textareas on any state/input change.
7. **State-machine changes:** If you add or change a lifecycle transition, lockfile, or recovery path, update `docs/state-machines.md` in the same PR.
