# Editorial Shape Reference

Load before authoring or changing an `editorial` artifact or `examples/editorial.html`. `SKILL.md` §Page shapes covers selection; this file holds the load-bearing scroll, search, and evidence invariants.

- **Register:** Reading (serif display + body, cream paper, terracotta accent; see `references/design.md`).
- **Layout:** fluid studio `max-width: clamp(1200px, 94vw, 2160px)`, narrow–wide–narrow so prose dominates:
  - Left rail `clamp(18rem, 17vw, 24rem)`: kicker, title hero, an open about block (hairlines, no tinted box), section list.
  - Center: prose capped at `46rem` (~72ch), centered in its column.
  - Right inspector, same width: entities grouped by category with canonical links, plus "read next" links.
  - **Rails flow with the page:** no rail has `max-height` or `overflow-y`; a hairline separates each from the prose. Only the short section list is sticky, and it is static at short heights.
  - Collapse: inspector drops below center under ~`1180px`; single column under ~`820px`. Follow the no-scroll-trap, open-paper and footer-outside-grid rules in `references/design.md`.
- **First viewport:** kicker, title, italic thesis/bottom-line, and start of body. No stat tiles.
- **Required primitives:**
  - Left-aligned italic serif thesis pull-quote (never centered, no left-handle bar).
  - Single-column stacked numbered takeaways with mono numerals (never a tile grid).
  - Claim/section cards: arguing headline + 1–3 sentence mechanism body + small `Evidence:` line.
  - **Hyperlinked `Evidence:` sources:** every source token in `Evidence:` and every inline entity mention with a primary source must be an `<a href>` taken verbatim from structured upstream data (never synthesized or left as bare text like "per Bloomberg"). If no URL exists, render plain text and state why ("primary source not in feed"). Pre-save self-check: every Evidence `href` is a substring of the source data you were given, and every claim has ≥1 evidence link.
  - **Right-rail entity inspector:** grouped by category (people, companies, orgs, concepts), each row carrying a colored dot, name (canonical link + `↗` if external), and one-line note. It scrolls with the page.
  - **Hide-sidebar toggle (reading-focus mode):** button in a dedicated `<header class="topbar">` above the page wrapper (right-aligned via flex, separate from `#search-bar`), with `.il-hide` ("hide sidebar") and `.il-show` ("show sidebar") spans and updated `aria-pressed`. Adds `body.inspector-hidden` so the 3-column grid reflows to 2 columns while prose keeps `46rem`. Place `body.inspector-hidden .rail-right { display: none }` *outside* wide media queries so it works at narrow viewports too. Session-only (never persist to `localStorage`).
  - "Read next" source link list, plus always-visible per-section copy-as-prompt targeting the delivered `.html` basename (never `opacity: 0` hover-only).
- **HTML-native ≥3:** in-text `<mark>` search with prev/next stepping; entity cross-highlight; per-section copy-as-prompt; hide-sidebar focus mode; scroll-spy/mobile contents.
- **Search navigation:** any search showing a match count must provide `↑`/`↓` buttons (`#search-prev`/`#search-next`), `"N of M"` counter, distinct `mark.current` highlight (`--accent` fill), `Enter` (next) / `Shift+Enter` (prev), and auto-disable at 0–1 matches.
- **Claim feedback state:** give every `.claim-card` a permanent unique `data-claim-id` independent of title or order; export all IDs, stances, and verbatim notes (including unvoted notes and explicit clears) as single-line delimited JSON.
- **Narrative-data sections use cards, not wide tables:** for 3–8 multi-field prose items, render stacked cards (mono header + prose body + outcome), never a wide table that clips or forces horizontal scroll inside the `46rem` column (save dense ops tables for uncapped instrument shapes).
- **Cross-link scroll direction:**
  - *Prose → entity card:* highlight both; do not move the page.
  - *Entity card → prose:* scroll the **document** to the first `<mark>` with `block: 'center'`; no-op if already in view.
- **Links:** external links use `target="_blank" rel="noopener noreferrer"`; internal anchors stay same-window.
- **Figures:** open figure with hairlines above and below; the drawing is centered and never stretched; no credit stamp.
- **Avoid:** nested scroll boxes in any rail, fixed-pixel studio caps, tinted boxes inside rails, artifact-counting stat tiles, left-handle accent bars, category-label titles, identical-tile grids, prose wider than ~72ch, dashboard tile grids, and unlinked `Evidence:` citations when URLs exist in source data.
