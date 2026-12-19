# State-Machine Audit — `render-as-html`

- **Audited commit:** `0604d03` (`main`, `v3.0.0`, 2026-12-19)
- **Scope:** Full codebase — CLI filesystem/staging/config lifecycles (M1–M3), headless Chrome CDP & validation/lint pipelines (M4–M5), and browser-side theme & interactive artifact lifecycles (M6–M7).
- **Evidence standard:** Every `CONFIRMED` finding was reproduced against a real CLI entry point, Node VM, or live Headless Chrome session (`file://` and loopback `http://`). `PLAUSIBLE` findings list the exact test that confirms or kills them. `UNREACHABLE` findings cite the proof that ruled them out.
- **Real-data inventory (2026-12-19):**
  - Repo checkout: `0` incomplete podcast pairs, `0` malformed `.og.png` cards, `0` abandoned `.render-`/`.podcast-` staging directories, `0` truncated builder outputs across 8 checked builder-shaped HTML files.
  - System temp directory (`$TMPDIR`): **`2` pre-existing leaked `phone-check-*` Chrome profile directories** (from `2026-12-19 09:24`, predating the audit — directly corroborating F4).

---

## Prioritized Root-Cause Issue Groups (Confirmed Findings)

Grouped by root cause rather than symptom, sorted by impact (L1 privacy/data loss → L2 stuck/leaked work → L3 wrong user/operator state → L4 cosmetic/self-healing):

| Group | Impact | Machines | Confirmed Findings | Root Cause & Planned Fix |
|---|---|---|---|---|
| **G1 · Sensitivity Decoder Parity & Narrow Override** | **L1** (Privacy gate) | M5b | F2, F3 | JS `publication.mjs:22-45` decodes only 11 named entities vs Python `html.unescape` (`Authorization:&nbsp;Bearer&nbsp;<tok>` passes `--published` exit 0); `--allow-sensitive` disables an entire kind and `\b[a-z0-9-]+\.(?:ts\.net\|local\|internal)\b` false-positives `www.local.gov.uk`. **Fix:** decode full HTML5 entity set in JS (removing wrong `tilde`/`dash`/`hyphen`), anchor hostname suffix (`(?![.\w-])`), add JS↔Python parity test table. |
| **G2 · Content-Bound Validation (`validate` TOCTOU)** | **L1** (Privacy gate) | M5a, M5c | F1 (+ P1) | `validate.mjs:81-86` runs `lint-artifact.mjs` and `phone-check.mjs` as separate processes reading paths independently; swapping a file after lint summary exits 0 with a Bearer token on disk (3/3 runs). **Fix:** hash candidates in `validate.mjs` before lint, verify unchanged SHA-256 after `phone-check` (and pass one read into `--against` in `lint-artifact.mjs`). |
| **G3 · Podcast Pair Serialization, Rollback Ownership & Mode/Scope Isolation** | **L1** (Data loss / privacy) | M1 | D1-1, D1-2, D1-3, D1-7, D1-8 | `bin/render-podcast:1018-1064` swaps briefing then transcript with no directory lock or generation ownership; competing publish `C` can be rolled back to `A/C` or `missing/C`; double failure during restore + recovery link loses hand edits when `TemporaryDirectory` cleans up; replacement widens `0600` to `0644` and can leave private `.prior` backups inside a public tree. **Fix:** advisory lockfile per output dir, preserve prior file mode, keep private backups outside publishable trees, verify ownership before rollback, retain stage dir if rollback is incomplete. |
| **G4 · Atomic Output, Strict PNG Validation & Card-Source Binding** | **L1 / L3** (Data integrity) | M2, M5b | D1-4, D1-6, D1-9, D1-10, F10 | `local-files.mjs:64-67` checks only the 8-byte PNG signature (an 8-byte capture replaces a good PNG, then fails `checkImage`); `build-document.mjs` / `build-last30days.py` write directly to final names (partial output on `RLIMIT_FSIZE`/disk full); `og-card.mjs` has a stat→rename gap and leaves stale cards undetected by `--published`. **Fix:** validate structural PNG (`checkImage`) before replacing, stage builder outputs before atomic commit, verify source identity on `--inject` no-op, and stamp a source hash (`og-card-source`) checked by `--published`. |
| **G5 · `config.mjs` Concurrency, Validate-Before-Save & Arg Hygiene** | **L1 / L3 / L4** (Lost update) | M3 | D1-5, D1-11, D1-12, D1-13 | `scripts/config.mjs:137-143,323-367` does full-object read-modify-write without locking (concurrent `set` loses independent field), saves to disk before resolving/validating (exit 2 after mutating disk), consumes `--next-flag` as a value (`--output-dir --theme`), reports whitespace `output_dir` as `source: config`, and leaks `.tmp-*` on rename error. **Fix:** validate proposed config before save, clean temp in `finally`, reject flag-like option values unless explicit, unify `source` predicate, and lock/atomic-patch on write. |
| **G6 · Runner Signal Handling & Batch Isolation** | **L2 / L3** (Leaked Chrome / order bugs) | M4a, M4b, M5a | F4, F5, F6, F7, F12, F13 | Zero `SIGINT`/`SIGTERM` handlers in `validate.mjs`, `phone-check.mjs`, `browser-tasks.mjs` (cancel leaks Chrome for 8.5+ min and temp profiles — 2 real leaked dirs found); single 60 s batch timer discards completed rows without naming hanging file; 300 ms settle runs only when `cases === 1`; cookies leak across batch cases; screenshot install failure drops 60 measured rows; module parse error in `browser-tasks` hangs 180 s. **Fix:** add `SIGINT`/`SIGTERM` cleanup + signal forwarding in `validate`, per-case timer + consistent settle + cookie clear (`Network.clearBrowserCookies`), report rows before screenshot install, pre-check injected modules. |
| **G7 · Pair Consistency, `--against ""` Guard & Fragment Parity** | **L3** (Wrong verdict) | M5b, M5c | F8, F9, F11 | `lint-artifact --against ""` silently disables baseline checks (exit 0); mixed podcast pairs pass `validate` because island equality only runs under `--published`; `checkPodcast` rejects `#top` (accepted by `checkMarkup`) with one opaque message covering 10 causes. **Fix:** reject empty/flag-like `--against`, check pair island equality whenever both canonical siblings exist, share fragment resolver and emit specific `checkPodcast` failure messages. |
| **G8 · Unified Theme Parity & `file://` Iframe Bridge** | **L1 / L3** (Broken dark mode) | M6 | M6-1, M6-2, M6-3, M6-4, M6-5 | `examples/primitives.html:544-565` catches `frame.contentDocument === null` silently under `file://` opaque origin leaving all 10 iframes stuck light; `shared/theme.js` head (`\|\|`) vs body (`=== null`) diverges on `KEY === ""` (FOUC) and ignores `l30-theme` `storage` events; `examples/editorial.html` still runs a bespoke 2-way toggle. **Fix:** align head/body null check + `OLD` storage listener, migrate `editorial.html` onto `shared:theme`, bridge `primitives.html` iframes via `postMessage` + `data-theme` (works under `file://`). |
| **G9 · `deck-review.html` Storage Concurrency, Corrupt-JSON Recovery & Atomic Unlock** | **L1 / L3** (Data loss / dead end) | M7 | M7-1a, M7-1b, M7-1c, M7-1d | `examples/deck-review.html` overwrites full `notes` JSON with no `storage` listener (Tab B erases Tab A), sets `DATA`/`slides` before rejecting duplicate IDs, traps corrupt JSON in permanent `writable = false` even on `clearall`, and allows concurrent auto-unlock + manual click during PBKDF2. **Fix:** validate payload before global assignment, add `unlocking` lock + `dataset.slideId` lookup, merge notes on `storage` + save, allow explicit storage reset on `clearall`. |
| **G10 · Browser Copy-as-Prompt Hygiene & Interactive State Fixes** | **L3** (Stale export / UI locks) | M7 | M7-2a..c, M7-3a..c, M7-4a..b, M7-5a..b, M7-6a..b, M7-7a..b, M7-8a..c, M7-9a..b | Double-click permanently locks button to `'copied!'` (`triage-board.html`) or `'see below ↓'` (`last30days.html`); visible fallback textareas go stale after edits/reset (`triage-board`, `runbook`, `checklist`, `last30days`); late `writeClipboard` overwrites validation error (`references/config.html`); `podcast-transcript.html` `↑ prev` wraps `-2 % N` skipping last match; `execution-log.html` wipes expanded rows on filter; `last30days.html` inline `display:none` breaks `@media print`; `build-document.mjs` null-derefs missing TOC target & collapses user `<details>`. **Fix:** request-generation counter + `clearTimeout` + fallback invalidation across copy controllers, fix `podcast-transcript` prev wrap, key `execution-log` expansion by event ID, use `.hidden` class in `last30days`, dynamic `TOTAL` in `checklist`, unvote in `editorial`, null-guard in `build-document`. |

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

- **State locations:** destination pair (`podcast-at-a-glance.html`, `annotated-transcript.html`), hidden `.podcast-*` stage dir (`bin/render-podcast:1018-1064`), optional hard-linked `.prior` backups, `#episode-data` (`data-scope="public-v1"` at `:1124`).
- **Key states:** `Empty`, `Single`, `Complete`, `Mixed` (briefing/transcript revision mismatch), `Unsafe/Edited` (symlink or unapproved diff), `Recovery` (abandoned stage or external `.prior`).
- **Invariants:**
  - Enforced: `--public` requires separate output dir & projection before staging (`bin/render-podcast:1098-1126`); exclusive create never overwrites (`:1043-1045`).
  - **Unenforced:** cross-process serialization, rollback ownership check (G3 / D1-1), prior preservation on double restore failure (D1-2), permission preservation & private-backup isolation (D1-3), crash atomicity (D1-7), stranded hard-link recovery (D1-8).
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

- **State locations:** `outputStat` snapshot (`dev`/`ino`/`ctimeMs`, `local-files.mjs:28-35`), `.render-*` staging dir (`:38-60`), `og-card-*` temp dir (`bin/og-card.mjs:1021`), `<stem>.og.png`, `<head>` `og:image`/`twitter:image`/`twitter:card`.
- **Invariants:**
  - Enforced: `O_NOFOLLOW` regular-file read (`local-files.mjs:15-26`), single-link `nlink === 1` preflight (`:28-34`), `--inject` idempotency.
  - **Unenforced:** stat→rename concurrency window (D1-4), structural PNG validation before replace (D1-6: 8-byte signature replaces good PNG), atomic staged writes for `build-document.mjs` & `build-last30days.py` (D1-9), source-revision binding on `--inject` no-op & card freshness (D1-10, F10).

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

- **State locations:** `$RENDER_AS_HTML_CONFIG` or `${XDG_CONFIG_HOME:-~/.config}/render-as-html/config.json`, sibling `.tmp-<pid>-<ts>`, env vars (`RENDER_AS_HTML_DESTINATION`, `RENDER_AS_HTML_ILLO`, `RENDER_AS_HTML_ILLO_CHARACTER`).
- **Invariants:**
  - Enforced: JSON object check, destination/theme/character/visibility validators (`config.mjs:71-115`), `requires_public_scan === (visibility === 'public')`.
  - **Unenforced:** lock/merge across concurrent `set`/`init` (D1-5), validate-before-save (D1-11: `init` returns exit 2 *after* mutating disk), reject flag-like values + accurate `source` on whitespace `output_dir` (D1-12), `finally` temp cleanup (D1-13).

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
    CASE --> ERR2 : timeout 60s / throw / Chrome exit
    CASE --> KILLED : SIGTERM/SIGINT (no cleanup)
```

- **State locations:** `pages` Map (`phone-check.mjs:300-314`), CDP `id`/`sessionId`/`queued` (`:166-167`), temp profile `phone-check-*` / `browser-tasks-*`, Chrome child process, loopback HTTP server, 60 s / 180 s timers.
- **Invariants:**
  - Enforced: `O_NOFOLLOW` snapshot, UUID route prefix + `Host` check, unique profile & port 0, `browser-tasks` `Origin` + `cases === files × sizes` double check.
  - **Unenforced:** `SIGINT`/`SIGTERM` cleanup (F4 — Chrome orphaned 8.5+ min in `browser-tasks`; 2 real leaked `phone-check-*` profiles found on host), per-case timeout naming hanging file (F5), single-vs-batch 300 ms settle parity (F6), cookie reset between batch cases (F7), reporting rows before screenshot install (F12), module-load failure reporting in `browser-tasks` (F13).
- **Ruled out (`UNREACHABLE`):** stale `about:blank` `loadEventFired` (U1), 64-event queue drop (U2), 60 s timeout on healthy batches (U3: ~35 ms/case), concurrent profile/port collisions (U4).

---

### M5a / M5b / M5c · Validation Pipeline, Publication State & `--against` Baseline (`scripts/validate.mjs`, `scripts/lint-artifact.mjs`, `scripts/lib/publication.mjs`)

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CARDED : og-card --inject
    CARDED --> CARD_STALE : HTML edited (undetected)
    CARDED --> PUBLIC_VALID : lint --published
    PRIVATE_PAIR --> PUBLIC_PAIR : render-podcast --public
    PUBLIC_PAIR --> MIXED_PAIR : partial swap or 1-side edit
```

- **Invariants:**
  - Enforced: lint runs before phone-check (`validate.mjs:81-86`); podcast sibling auto-expansion (`:50-54`); physical-file identity check on `--against` (`lint-artifact.mjs:447-449`).
  - **Unenforced:** byte identity between lint and phone-check (F1), JS↔Python HTML entity decoding parity (F2), scoped sensitivity override & anchored `.local` regex (F3), rejecting `--against ""` (F8), island equality on non-`--published` pairs (F9), card freshness hash (F10), `#top` fragment parity + specific error causes in `checkPodcast` (F11).

---

### M6 · Unified 3-Way Theme State Machine (`scripts/shared/theme.js`, `examples/primitives.html`, 30 HTML files)

- **State locations:** `localStorage['render-as-html.theme']` (`KEY`), legacy `localStorage['l30-theme']` (`OLD`), `<html data-theme>` & `<html data-theme-mode>`, `matchMedia('(prefers-color-scheme: dark)')`, `primitives.html` child `<iframe>`s.
- **Inventory (30 HTML files):** 9 files + 3 builders use `shared:theme`; 1 (`examples/editorial.html`) uses a bespoke 2-way session-only toggle; 20 files follow OS `prefers-color-scheme` only.
- **Confirmed bugs:** `M6-1` head (`||`) vs body (`=== null`) FOUC on `KEY === ""` + `OLD === "dark"`; `M6-2` `storage` listener ignores `l30-theme`; `M6-3` `editorial.html` ignores shared storage; `M6-4` `primitives.html` `syncFrames()` fails silently under `file://` opaque origin leaving all 10 iframes in OS theme; `M6-5` incomplete surface adoption.

---

### M7 · Client-Side Interactive Artifact Lifecycles (`examples/*.html`, `references/config.html`, `scripts/build-document.mjs`)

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
| P1 | M5c | `lint-artifact.mjs` reads candidate at `:84` and re-reads at `:441` for `--against` | Mutate candidate between the two `readFileSync` calls; check if dropped IDs pass |
| P2 | M4b | `browser-tasks` advances `file` cursor at `:56` before old page unloads | Fixture throwing in `pagehide`; verify which file is blamed in report |
| P3 | M4b | Result body >8 MiB calls `req.destroy()` without response → 180 s timeout | Post 9 MiB JSON report from fixture suite |
| P4 | M2 | `SIGKILL` during `install()` leaves `.render-XXXX` beside output | Kill between `writeFileSync` and `renameSync` |
| P5 | M2 | `SIGTERM` during `og-card` `execFileSync` leaves `og-card-XXXX` temp dir | Send `SIGTERM` during slow capture stub; inspect `$TMPDIR` |
| M7-1e | M7 | External/DevTools mutation of `notes` while on export slide desyncs `#export` | Mutate `notes` in console on slide `N+1` without navigating |
