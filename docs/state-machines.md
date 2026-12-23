# State-Machine Audit — `render-as-html`

- **Audited commit:** `0604d03` (`main` after the `v3.0.0` tag, 2026-12-19)
- **Remediation branch:** `feat/state-machine-audit` (issues `#27`–`#36`, all 10 confirmed root-cause groups fixed with regression tests and negative controls)
- **Scope:** Full codebase — CLI filesystem/staging/config lifecycles (M1–M3), headless Chrome CDP & validation/lint pipelines (M4–M5), and browser-side theme & interactive artifact lifecycles (M6–M7).
- **Evidence standard:** Every `CONFIRMED` finding was reproduced against a real CLI entry point, Node VM, or live Headless Chrome session (`file://` and loopback `http://`). `PLAUSIBLE` findings list the exact test that confirms or kills them. `UNREACHABLE` findings cite the proof that ruled them out.
- **Real-data inventory (2026-12-19):**
  - Repo checkout: `0` incomplete podcast pairs, `0` malformed `.og.png` cards, `0` abandoned `.render-`/`.podcast-` staging directories, `0` truncated builder outputs across 8 checked builder-shaped HTML files.
  - System temp directory (`$TMPDIR`): **`2` pre-existing leaked `phone-check-*` Chrome profile directories** (from `2026-12-19 09:24`, predating the audit — directly corroborating F4).

---

## Structured first renders and combined validation

- **M2**. The JSON builders read a regular file or stdin. They render in memory and install exclusively at a new basename. A failed one-command validation leaves the first render for repair.
- **M4–M5**. With `--inject-og`, preflight all original paths and baselines before launch. Snapshot inputs, generate static cards in the disposable browser and check complete 1200×630 PNGs. Lint the exact prospective HTML with its staged siblings before executing candidate scripts. Reuse the same session for each requested viewport with the usual storage reset, settle interval, timeouts and stop handling. Recheck input digests and file identity before installation. A failed check leaves HTML and cards untouched. Each install is atomic per file. An interrupted series of installs can leave a partial set. Rerun validation with injection before sharing.
- **M6–M7**. Use the shared theme and clipboard helpers. A dashboard filter leaves totals and the complete note and bookmark snapshot intact. Weight changes invalidate prior comparison prompts, including pending writes. Editorial feedback includes filtered claims. Regression coverage lives in `tests/test_fast_builders.py` and `tests/fast-builders-browser.js`.
- **M6–M7**. Network selection, calculator changes and review edits invalidate pending copies. Itinerary filters preserve decisions and exclude swaps from spend. Pair changes reset the wipe position and preserve notes and verdicts. Deck feedback uses deck and slide IDs. A failed storage read or write keeps edits in memory and warns the reviewer. Malformed records remain untouched. See `tests/test_shapes_batch_b.py` and `tests/shapes_batch_b_browser.py`.

## Optional public upload after validation

`scripts/publish-html-app.mjs` checks the original HTML and sibling PNG before any network access. Dry runs end here. A public run creates the page with a relative image link, uploads the referenced card, updates the page with absolute URLs, then verifies both resources. Only the two writes to the new site use its in-memory update key. No redirects or automatic retries. A failure after creation can leave a public page. The CLI reports the known site URL on stderr and exits unsuccessfully. See `tests/test_publish_html_app.py`.

## Prioritized Root-Cause Issue Groups (Confirmed Findings)

Grouped by root cause rather than symptom, sorted by impact (L1 privacy/data loss → L2 stuck/leaked work → L3 wrong user/operator state → L4 cosmetic/self-healing):

| Group | Issue | Status | Impact | Machines | Confirmed Findings | Root Cause, Fix & Verification |
|---|---|---|---|---|---|---|
| **G1 · Sensitivity Decoder Parity & Narrow Override** | `#27` | **Fixed** (`f3f866f`) | **L1** (Privacy gate) | M5b | F2, F3 | Full HTML5 named/numeric entity decoding in JS `publication.mjs` (matching Python `html.unescape`), anchored `.ts.net`/`.local`/`.internal` regex (`(?![\w-]|\.[a-z0-9])`), JS↔Python parity suite (`tests/test_sma_cdp.py`). |
| **G2 · Content-Bound Validation (`validate` TOCTOU)** | `#28` | **Fixed** (`040a01a`) | **L1** (Privacy gate) | M5a, M5c | F1 (+ P1) | `validate.mjs` SHA-256 hashes candidates before lint and verifies unchanged digest after `phone-check` (endpoint check; see M5a ABA note); `lint-artifact.mjs` reuses a single candidate read for `--against` (`tests/test_sma_cdp.py`). |
| **G3 · Podcast Pair Serialization, Rollback Ownership & Mode/Scope Isolation** | `#29` | **Fixed** (`6dfc14c`) | **L1** (Data loss / privacy) | M1 | D1-1, D1-2, D1-3, D1-7, D1-8 | Advisory directory lockfile (`.podcast.lock`) in `bin/render-podcast`, rollback ownership verification (skipping unowned create-race `EEXIST`), prior file mode preservation, `--public --replace` stages `.prior` backups in `out_dir.parent` (`0700`, outside `out_dir`), retained stage dir on incomplete rollback (`tests/test_render_podcast.py`). |
| **G4 · Atomic Output, Strict PNG Validation & Card-Source Binding** | `#30` | **Fixed** (`1ed9c4e`) | **L1 / L3** (Data integrity) | M2, M5b | D1-4, D1-6, D1-9, D1-10, F10 | Structural PNG chunk + IEEE CRC32 validation before replace in `local-files.mjs`, staged atomic outputs in `build-document.mjs` & `build-last30days.py`, source-stat re-verification and `og-card-source` HTML freshness stamp on captured local cards in `bin/og-card.mjs` (`tests/test_og_card.py`, `tests/test_sma_fs.py`). |
| **G5 · `config.mjs` Concurrency, Validate-Before-Save & Arg Hygiene** | `#31` | **Fixed** (`e3b2e29`) | **L1 / L3 / L4** (Lost update) | M3 | D1-5, D1-11, D1-12, D1-13 | Pure-Node atomic `config.json.lock` (`O_EXCL` + stale-PID recovery, unlinked on exit), pre-validation before mkdir/lock (zero disk writes on invalid input), `finally` `.tmp-<uuid>` cleanup, flag-like option value rejection, unified whitespace `output_dir` `source` predicate (`tests/test_config.py`). |
| **G6 · Runner Signal Handling & Batch Isolation** | `#32` | **Fixed** (`de2331a`) | **L2 / L3** (Leaked Chrome / order bugs) | M4a, M4b, M5a | F4, F5, F6, F7, F12, F13 | `SIGINT`/`SIGTERM` cleanup & process-group Chrome teardown (exit 130/143), per-case timeout naming hanging file (`PHONE_CHECK_CASE_TIMEOUT`), uniform 300 ms settle, `Network.clearBrowserCookies` between cases, print rows before screenshot install, pre-check injected modules (`tests/test_sma_cdp.py`). |
| **G7 · Pair Consistency, `--against ""` Guard & Fragment Parity** | `#33` | **Fixed** (`81e8574`) | **L3** (Wrong verdict) | M5b, M5c | F8, F9, F11 | Reject empty/flag-like `--against`, always verify podcast pair island equality when canonical siblings exist, shared `#top` fragment parity + specific `checkPodcast` failure messages, verify `og-card-source` freshness under `--published` (`tests/test_sma_cdp.py`). |
| **G8 · Unified Theme Parity & `file://` Iframe Bridge** | `#34` | **Fixed** (`c903f97`) | **L1 / L3** (Broken dark mode) | M6 | M6-1, M6-2, M6-3, M6-4, M6-5 | Aligned head/body `=== null` check & `l30-theme` `storage` listener in `shared/theme.js`, migrated `examples/editorial.html` onto `shared:theme`, bridged `primitives.html` ↔ `01..10.html` via `postMessage` (`tests/test_sma_browser.py`). |
| **G9 · `deck-review.html` Storage Concurrency, Corrupt-JSON Recovery & Atomic Unlock** | `#35` | **Fixed** (`bc8a446`) | **L1 / L3** (Data loss / dead end) | M7 | M7-1a, M7-1b, M7-1c, M7-1d | Validate slide IDs before global assignment, `unlocking` lock during PBKDF2, `dataset.slideId` lookup, cross-tab `storage` merge on save, explicit storage reset on `#clearall`, stray `\n` fixed (`tests/test_sma_browser.py`). |
| **G10 · Browser Copy-as-Prompt Hygiene & Interactive State Fixes** | `#36` | **Fixed** (`7f3d45d`) | **L3** (Stale export / UI locks) | M7 | M7-2a..c, M7-3a..c, M7-4a..b, M7-5a..b, M7-6a..b, M7-7a..b, M7-8a..c, M7-9a..b | Request-generation guards + `clearTimeout` + fallback invalidation across copy controllers, `podcast-transcript` `↑ prev` wrap fix + `#quote-out` relocation, `execution-log` ID-keyed expansion + clear/Escape, `last30days` `.q-out` print fix, dynamic `TOTAL` in `checklist`, unvote in `editorial`, reversible `runbook` + live stuck-panel refresh, `build-document` null-guard & `data-search-opened` (`tests/test_sma_browser.py`, mirrored into builders). |

---

## Rejected Non-Machines (One-Line Reasons)

1. `scripts/lib/publication.mjs:74-95` (`scanSensitive`) — pure string scanner with no persisted verdict.
2. `bin/render-podcast:89-136` (`public_package`) — pure in-memory projection (persisted scope marker belongs to M1/M5b).
3. `bin/og-card.mjs:426-598` (`buildCardHtml`) — pure HTML string builder from one snapshot.
4. `scripts/config.mjs:26-75` (`DESTINATIONS`) — static catalog constant.
5. `scripts/validate.mjs:88-106` (illo reminder) — one-shot read-only notice with no acknowledgement state.
6. `scripts/phone-check.mjs:32-54` (`findChrome`) & `:57-99` (`instrument`/`measure`) — pure lookup/measurement helpers.
7. `scripts/browser-tasks.mjs:468-472` (`--serve`) — long-lived static dev server with no transitions.
8. `scripts/shared/search.js` — stateless keyboard shortcut delegator emitting native `input` events.
9. `examples/editorial.html:45-46,667-686` (`body.flattened`) — orphaned dead CSS with no HTML/JS controller.
10. `examples/primitives/01..10.html` — static single-primitive demos (victims of M6-4, not independent machines).
11. Native `<details>` disclosure accordions & `.mobile-toc` — browser-managed disclosure without duplicated JS state.

---

## Machine Maps

### M1 · Podcast Pair Publication & Atomic Replace (`bin/render-podcast`, `scripts/lib/publication.mjs`)

```mermaid
stateDiagram-v2
    [*] --> Baseline
    Baseline --> Staged : write_pair
    Staged --> Partial : link/replace briefing
    Partial --> Complete : link/replace transcript
    Partial --> Baseline : rollback on exception
    Partial --> Recovery : crash or rollback failure
    Recovery --> Complete : reviewed --replace
```

- **State locations:** destination pair (`podcast-at-a-glance.html`, `annotated-transcript.html`), persistent advisory lockfile (`out_dir/.podcast.lock`, mode `0600`), hidden `.podcast-*` stage dir (`bin/render-podcast:1037-1115`, placed in `out_dir.parent` for `--public --replace`), optional hard-linked `.prior` backups, `#episode-data` (`data-scope="public-v1"` at `:1172`).
- **Key states:** `Empty`, `Single`, `Complete`, `Mixed` (briefing/transcript revision mismatch), `Unsafe/Edited` (symlink or unapproved diff), `Recovery` (abandoned stage or external `.prior`).
- **Invariants:**
  - Enforced: `--public` requires separate output dir & projection before staging; exclusive create never overwrites; cross-process advisory directory lockfile (`.podcast.lock`), rollback ownership check (including clean skip on create-race `EEXIST`), prior preservation & retained stage dir on double failure, permission preservation, and `--public --replace` staging of `.prior` backups in `out_dir.parent` (`0700`, outside `out_dir`) (`#29`, `6dfc14c`).
  - **Remaining limitations:** two-file `os.replace` swaps cannot be made kernel-atomic across `SIGKILL` or `SIGTERM` between the two renames (`D1-7`; `checkPair`/`checkPodcast` detects any resulting mixed pair on subsequent lint/validate, `#33`). For `--public --replace`, avoid nesting `out_dir` inside a broader served/deployed parent root if `out_dir.parent` is itself published. Exclusive creation uses `os.link`, so filesystems without hard links fail closed.
- **Readers:** `bin/render-podcast:1033-1037` (byte equality), `scripts/validate.mjs:47-54` (sibling expansion), `scripts/lib/publication.mjs:127-169` (`checkPodcast`, `--published` only), `bin/og-card.mjs:165-174`.

---

### M2 · Local Output, Screenshot Staging & OG-Card Injection (`scripts/lib/local-files.mjs`, `bin/og-card.mjs`, `scripts/build-document.mjs`, `scripts/build-last30days.py`)

```mermaid
stateDiagram-v2
    [*] --> Snapshot
    Snapshot --> Capture : Chrome screenshot
    Capture --> Candidate : PNG signature check
    Candidate --> PNG : installScreenshot
    PNG --> Metadata : --inject head rewrite
    Snapshot --> Metadata : --no-screenshot
    PNG --> Partial : HTML install fails
    Snapshot --> DirectCreate : build-document / build-last30days
    DirectCreate --> Partial : write failure
```

- **State locations:** `outputStat` snapshot (`dev`/`ino`/`ctimeMs`, `local-files.mjs:28-35`), `.render-*` staging dir (`local-files.mjs:43-60`), `og-card-*` temp dir (`bin/og-card.mjs:1022`), `<stem>.og.png`, `<head>` `og:image`/`twitter:image`/`twitter:card`/`og-card-source`.
- **Invariants:**
  - Enforced: `O_NOFOLLOW` regular-file read (`local-files.mjs`), single-link `nlink === 1` preflight, `--inject` idempotency, structural PNG chunk + IEEE CRC32 validation (`completePng`, `local-files.mjs:64-97`) before replace, staged atomic writes for `build-document.mjs` & `build-last30days.py`, source identity verification on `--inject`, and `og-card-source` HTML freshness stamp written only when a local card image is captured (`#30`, `1ed9c4e`; `#33`, `81e8574`).
  - **Remaining limitations:** `installScreenshot` runs before HTML metadata injection, so an HTML write failure after PNG install leaves a newer `.og.png` paired with older HTML tags/stamp; `og-card-source` is an HTML-side freshness stamp (checked when present; does not hash PNG pixels); `SIGKILL` during `install()` (`P4`) or `SIGTERM` during external Chrome capture (`P5`) can leave a `.render-*` / `og-card-*` temp dir; exclusive creation uses `fs.linkSync`/`os.link` and fails closed on filesystems without hard links.

---

### M3 · User Preferences Config (`scripts/config.mjs`, `scripts/validate.mjs`)

```mermaid
stateDiagram-v2
    [*] --> Absent
    Absent --> Defaults : show
    Absent --> Loaded : init / set
    Present --> Loaded
    Loaded --> Proposed : parse args
    Proposed --> Temp : write .tmp
    Temp --> Present : renameSync
    Present --> Effective : resolveConfig (file + env)
    Present --> Error : invalid field or env
    Temp --> Residue : rename failure
```

- **State locations:** `$RENDER_AS_HTML_CONFIG` or `${XDG_CONFIG_HOME:-~/.config}/render-as-html/config.json`, transient lockfile `config.json.lock` (pure-Node `O_EXCL` with stale-PID recovery, unlinked on release), sibling `.tmp-<uuid>` (`scripts/config.mjs:143`), env vars (`RENDER_AS_HTML_DESTINATION`, `RENDER_AS_HTML_ILLO`, `RENDER_AS_HTML_ILLO_CHARACTER`).
- **Invariants:**
  - Enforced: JSON object check, destination/theme/character/visibility validators, `requires_public_scan === (visibility === 'public')`, pre-validation before mkdir/lock (zero disk writes on invalid input), pure-Node locked read-modify-write across concurrent `set`/`init` (no external `uv`/Python requirement), `finally` temp & lock cleanup, flag-like option value rejection, and unified whitespace `output_dir` `source` predicate (`#31`, `e3b2e29`).

---

### M4a & M4b · Headless Chrome CDP (`scripts/phone-check.mjs`) & Browser Task Runner (`scripts/browser-tasks.mjs`)

```mermaid
stateDiagram-v2
    [*] --> PREFLIGHT
    PREFLIGHT --> SERVING : pages snapshotted
    SERVING --> ATTACHED : spawn Chrome + CDP attach
    ATTACHED --> READY : Page.navigate + loadEventFired
    READY --> CASE : Runtime.evaluate(inFrame)
    CASE --> CASE : next file x viewport
    CASE --> INSTALLED : installScreenshot
    INSTALLED --> REPORTED : exit 0 or 1
    CASE --> ERR2 : per-case timeout (20s) / startup 60s / throw / Chrome exit
    CASE --> KILLED : SIGTERM/SIGINT (cleanup Chrome group + profile, exit 130/143)
```

- **State locations:** `pages` Map (`phone-check.mjs:369`), CDP `id`/`sessionId`/`queued` (`:214`), temp profile `phone-check-*` / `browser-tasks-*`, Chrome child process (own process group), loopback HTTP server, 60 s startup + per-case (`PHONE_CHECK_CASE_TIMEOUT`, default 20 s) / 180 s timers.
- **Invariants:**
  - Enforced: `O_NOFOLLOW` snapshot, UUID route prefix + `Host` check, unique profile & port 0, `browser-tasks` `Origin` + `cases === files × sizes` double check, `SIGINT`/`SIGTERM` process-group Chrome teardown & profile cleanup, per-case timeout naming hanging file, uniform 300 ms settle, cookie clear between batch cases, print rows before screenshot install, and injected module pre-check (`#32`, `de2331a`).
  - **Remaining leads:** `P2` (pagehide blame cursor), `P3` (>8 MiB report body).
- **Ruled out (`UNREACHABLE`):** stale `about:blank` `loadEventFired` (U1), 64-event queue drop (U2), 60 s timeout on healthy batches (U3: ~35 ms/case), concurrent profile/port collisions (U4).

---

### M5a / M5b / M5c · Validation Pipeline, Publication State & `--against` Baseline (`scripts/validate.mjs`, `scripts/lint-artifact.mjs`, `scripts/lib/publication.mjs`)

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CARDED : og-card --inject
    CARDED --> CARD_STALE : HTML edited (detected via og-card-source when stamped)
    CARDED --> PUBLIC_VALID : lint --published
    PRIVATE_PAIR --> PUBLIC_PAIR : render-podcast --public
    PUBLIC_PAIR --> MIXED_PAIR : partial swap or 1-side edit
```

- **Invariants:**
  - Enforced: lint runs before phone-check; podcast sibling auto-expansion; physical-file identity check on `--against`; SHA-256 content binding across lint and phone-check (`#28`, `040a01a`); JS↔Python HTML5 entity decoding parity & anchored `.local`/`.ts.net`/`.internal` regex (`#27`, `f3f866f`); rejecting empty/flag-like `--against`, always-on podcast pair island equality, `og-card-source` freshness check, and `#top` fragment parity + specific `checkPodcast` error messages (`#33`, `81e8574`).
  - **Remaining notes:** `validate.mjs` SHA-256 content binding checks endpoints (before lint and after phone-check) on candidates, so a deliberate ABA change-and-revert between children or a concurrent mutation of `--against` priors is outside its guarantee; `--allow-sensitive <kind>` remains kind-wide by CLI design (false positives like `www.local.gov.uk` no longer require it).

---

### M6 · Unified 3-Way Theme State Machine (`scripts/shared/theme.js`, `examples/primitives.html`, 30 HTML files)

- **State locations:** `localStorage['render-as-html.theme']` (`KEY`), legacy `localStorage['l30-theme']` (`OLD`), `<html data-theme>` & `<html data-theme-mode>`, `matchMedia('(prefers-color-scheme: dark)')`, `primitives.html` child `<iframe>`s.
- **Inventory (30 HTML files):** 10 files + 3 builders use `shared:theme` (`examples/editorial.html` migrated in `#34`); 20 files follow OS `prefers-color-scheme` only.
- **Confirmed bugs (all Fixed in `#34`, `c903f97`):** `M6-1` head (`||`) vs body (`=== null`) FOUC on `KEY === ""` + `OLD === "dark"`; `M6-2` `storage` listener ignoring `l30-theme`; `M6-3` `editorial.html` bespoke toggle; `M6-4` `primitives.html` `syncFrames()` silent catch under `file://` opaque origin (fixed with `postMessage` bridge across `primitives.html` and `01..10.html`).

---

### M7 · Client-Side Interactive Artifact Lifecycles (`examples/*.html`, `references/config.html`, `scripts/build-document.mjs`) — All Confirmed Findings Fixed (`#35` `bc8a446`, `#36` `7f3d45d`)

The last30days evidence table remembers its expanded state while filters or a wide viewport expose all matches. Clearing the final filter or crossing back to 640 px restores that state in current sort order. The desktop sidebar preference persists separately from theme and leaves the mobile summary intact. See `tests/last30days_browser.py`.

Generated interactive reports use `bindPrompt`. A jump, filter, checkbox change, move, note edit, undo or reset invalidates the pending clipboard request and clears stale fallback text. The board stores one undo snapshot per move, note editing session or reset. Filtering changes visibility only. See `tests/test_shapes_batch_a.py`.


- **`examples/deck-review.html` (WebCrypto lock/unlock + notes):** `M7-1a` mutates `DATA`/`slides` before duplicate-ID check; `M7-1b` cross-tab lost update (full-snapshot save, no `storage` listener); `M7-1c` corrupt JSON locks `writable = false` forever even on `#clearall` (+ stray `\n` in `#previous`); `M7-1d` auto-unlock leaves `#unlock` enabled during 200k-iter PBKDF2 & `#note` indexes `slides[view - 1]` instead of `dataset.slideId`.
- **`examples/triage-board.html`:** `M7-2a` double-click locks export button permanently to `'copied!'`; `M7-2b` `resetBoard()` leaves `#prompt-out` visible & stale; `M7-2c` undo toast auto-hides trapping `undoStack`.
- **`examples/runbook.html`:** `M7-3a` checking steps while `#stuck-panel` is open leaves `#stuck-textarea` stale; `M7-3b` `activateRedesign()` is irreversible; `M7-3c` `checked = {}` ignores bfcache-restored checkboxes + overlapping copy timers.
- **`examples/podcast-transcript.html` & `examples/podcast.html`:** `M7-4a` speaker filter leaves `at = -1`, clicking `↑ prev` computes `(-2 + N) % N` → jumps to `4 of 5` skipping match 5; `M7-4b` `#quote-out` teleports inside `.turn` (hidden on filter switch) + concurrent click race.
- **`examples/checklist.html`:** `M7-5a` edits leave visible `#prompt-fallback` stale; `M7-5b` hardcoded `TOTAL = 12`.
- **`examples/editorial.html`:** `M7-6a` entity toggle clears `currentSearch`, making restore branch dead + unused `searchTargets`; `M7-6b` claim radios cannot unvote back to `stance: ''` + shared singleton fallback race.
- **`examples/execution-log.html`:** `M7-7a` `renderRows()` wipes DOM-only expanded rows keyed by filtered index `ix`; `M7-7b` `#copy` and `renderRows()` collide on `#statusline`, no clear/Escape reset.
- **`examples/last30days.html`:** `M7-8a` `#watch-out` stays stale on edit and never hides on later clipboard success; `M7-8b` `.story .copy-btn` locks permanently to `'see below ↓'` on error; `M7-8c` inline `style.display = 'none'` beats `@media print`.
- **`references/config.html`, `examples/document.html`, `scripts/build-document.mjs`:** `M7-9a` late `writeClipboard()` promise overwrites validation error (`'Friday digest requires email.'` → `'Copied'`); `M7-9b` clearing search collapses user-opened `<details>` + scrollspy unchecked `getElementById(id)` null deref.

---

## `PLAUSIBLE` Leads (Not Promoted to Confirmed)

| ID | Machine | Lead | Confirming / Killing Test |
|---|---|---|---|
| P1 | M5c | **Resolved in `#28`** — `lint-artifact.mjs` now caches the single candidate read in a `WeakMap` and reuses it for `--against` (`test_sma_cdp.py`) | Confirmed fixed via FIFO single-read test |
| P2 | M4b | `browser-tasks` advances `file` cursor at `:56` before old page unloads | Fixture throwing in `pagehide`; verify which file is blamed in report |
| P3 | M4b | Result body >8 MiB calls `req.destroy()` without response → 180 s timeout | Post 9 MiB JSON report from fixture suite |
| P4 | M2 | `SIGKILL` during `install()` leaves `.render-XXXX` beside output | Kill between `writeFileSync` and `renameSync` |
| P5 | M2 | `SIGTERM` during `og-card` `execFileSync` leaves `og-card-XXXX` temp dir | Send `SIGTERM` during slow capture stub; inspect `$TMPDIR` |
| M7-1e | M7 | External/DevTools mutation of `notes` while on export slide desyncs `#export` | Mutate `notes` in console on slide `N+1` without navigating |
