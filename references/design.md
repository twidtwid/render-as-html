# Design System — Detailed Contract

Loaded on demand via preflight READ; the routing stub lives in `SKILL.md` §Design system.

### Layout principles

- **Fluid widescreen width:** multi-column studio, briefing and document layouts use `max-width: clamp(1200px, 94vw, 2160px)`, never a fixed `1240px`/`1320px`/`1360px` cap. Rails grow with `clamp()`. Prose keeps a `46rem` (~72ch) measure inside the reading column; tables, charts, card grids and instruments use the full column. Check at `1440px` and `2560px`. Use multi-column grids for parallel content, not sequential `h2` sections; vanilla-JS filter bars when filterable.
- **Mobile first (hard requirement).** Measure at true `375px` with `node scripts/phone-check.mjs <file> [--screenshot out.png]` before saving. Never trust `chrome --window-size=375,…` (Chrome clamps to ~500px and crops, hiding overflow). Test intermediate widths (~1100px, ~950px) where multi-zone layouts break. Under ~700px cards stack to one column, sticky nav collapses, touch targets ≥32px, zero body horizontal scroll (tables inside scroll containers OK), and font sizes drop 1–2px.
- **No nested scroll traps:** the page is the only vertical scroller. A side rail (contents, inspector, at-a-glance) never gets `max-height` or `overflow-y: auto`; it flows with the page and a hairline (`border-left`/`border-right: 1px solid var(--rule)`) separates it. Only a short contents list may be `position: sticky`, with no height or overflow, and it goes `static` at short heights. Write mobile-first: rails are plain in-flow blocks at base and get a grid column inside the wide `@media (min-width: …)` rule. The one bounded box allowed is a transient mobile dropdown (`.toc-pop`) while open.
  - **Short screens:** collapse or unstick full-width sticky bars (and export fallbacks) at short heights. At `594×368`, leave ≥50% viewport height free after scrolling, even with clipboard denied. Keep visible text inputs, selects, and textareas ≥16px on touch widths through `951px`. Verify with `node scripts/phone-check.mjs <file> --width 594 --height 368` and `make browser-tasks`.
  - **Footer:** place the page footer *outside* any grid containing a sticky rail (sibling after the grid, never `grid-column: 1/-1`), or the pinned rail paints over it at scroll-bottom.
- **Open paper, not box walls:** sections sit on the paper with a hairline rule above (`border-top: 1px solid var(--rule)`), no rounded outer card and no card inside a card. Frame only what earns it: a thesis pull-quote, single item or claim cards, hero art, an instrument, the follow-up composer.
- **Clean media:** a figure is never wider or taller than its art (no stretched hollow box); center a small drawing. No illo or riso credit stamp on the page. State each fact block once.
- **Print & accessibility:** provide `@media print` (light colors, hide interactive chrome, linearize sticky/scrollboxes, `break-inside: avoid`), visible `:focus-visible`, `@media (prefers-reduced-motion: reduce)`, skip-to-content link, and `aria-live="polite"` on live counts.

### Density & Typography

- **Reading register:** 17–18px serif, line-height 1.6, measure capped at `46rem` (~70ch), ~2.5rem section gap, real horizontal rules (not boxed borders). Mono small-caps OK for kickers (e.g. `SAN FRANCISCO · 14 MAY 2021`).
- **Instrument register:** 14–15px sans, line-height 1.5, table cells `8px 10px`, packed. Stat tiles only when the metric is the subject. Serif sparingly or omitted; never in dense tables.
- Headlines line-height 1.2 in both. Mono for metadata/numerics/code; `font-variant-numeric: tabular-nums` on all tables and numeric columns.

### Interactivity

- **Visible filter clear:** clicking toggles a filter; show a visible `× clear` control whenever active. Never rely on double-click, Escape, or click-outside to reset.
- **Real controls:** use `<input>`, `<select>`, `<button>` for actions. Never attach click gestures to static pills, badges, or stat tiles. If a pill needs editing, put a real checkbox or button next to it; the pill stays read-only.
- **Copy fallback:** `navigator.clipboard.writeText()` can fail locally or in restricted contexts. On failure, reveal a visible `<textarea>` with the exact text, focus it, and select it.
- **In-text `<mark>` search:** wrap actual occurrences with `<mark>` via DOM text nodes and scroll to the first match (never highlight whole blocks or regex-rewrite `innerHTML`). Cache original text (`data-original`) to restore cleanly.

### Prose-heavy tables on phones (opt-in `stack-sm`)

Keep scroll containers for numeric tables. For prose tables, add `stack-sm` to the wrapper so rows become labelled cards under `640px` (first cell = card title; others show `data-label` headers):

```css
@media (max-width: 640px) {
  .table-wrap.stack-sm { overflow: visible; border: none; }
  .stack-sm table, .stack-sm tbody, .stack-sm tr, .stack-sm td { display: block; width: 100%; }
  .stack-sm thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .stack-sm tr { border: 1px solid var(--rule); background: var(--paper-card); padding: 0.7rem 0.9rem; margin-bottom: 0.7rem; }
  .stack-sm tr:hover td { background: transparent; }
  .stack-sm td { border: none; padding: 0.3rem 0; text-align: left; white-space: normal; }
  .stack-sm td:not(:first-child)::before { content: attr(data-label); display: block; font: 700 10px var(--font-mono); letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
}
```

```js
document.querySelectorAll('.stack-sm table').forEach((table) => {
  const heads = [...table.querySelectorAll('thead th')].map((th) => th.textContent.trim());
  table.querySelectorAll('tbody tr').forEach((row) => {
    [...row.children].forEach((cell, i) => cell.setAttribute('data-label', heads[i] ?? ''));
  });
});
```

Verify visually with `node scripts/phone-check.mjs <file> --screenshot <png>`.
