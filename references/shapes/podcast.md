# Podcast Shape Reference

Load before changing `bin/render-podcast`, the podcast examples, or hand-making a podcast artifact.

## Input

`episode.package.json` from podcastify:

- `episode.{title,short_title,podcast_title,episode_number,episode_url,description,published_at,duration_seconds,hosts,guests}`
- `bottom_line`, `built_for`, `takeaways[]`, `claims[]{topic,claim,evidence}`
- `terms[]{term,name,category,confidence,notes,url}`
- `chapters[]{anchor_id,timestamp,title,turn_index,turn_id}`
- `turns[]{speaker,text,id,timestamp,word_count}`
- `links[]` or `read_next[]` with `{url,label,note}`; `illo{src,caption,credit}` (inline JPEG/PNG/WebP data URI); `outputs.{summary_html,annotated_transcript_html}`

Unknown fields must never break rendering.

## Output

Always two sibling files: `podcast-at-a-glance.html` and `annotated-transcript.html`.

Run `uv run python bin/render-podcast episode.package.json -o draft/`. Identical reruns are harmless; `--replace` overwrites destination files (staged with rollback). To publish, run `--public -o shared/` in an empty directory (projects `contracts/podcast-public.json`), review both pages and JSON, inject cards, then run `node scripts/validate.mjs --published`.

Both files are standalone source documents:

- Link each other through folder tabs; carry `<link rel="icon" href="data:,">` and summary-card metadata (no `og:image`/`summary_large_image` without a real hosted sibling card).
- Embed the **same** package JSON (`episode_dir` cut to basename) or public projection in `<script type="application/json" id="episode-data">`, escaping `<`, `>` and `&`.

CSS: `examples/podcast.html` marks `scaffold:podcast-shared-css` (both pages) and `scaffold:podcast-briefing-css` (briefing only). Transcript CSS and page scripts live in the renderer; examples carry the scripts verbatim.

## Briefing layout

Fluid width (`--studio-max: clamp(1200px, 94vw, 2160px)`) with open-paper hairline sections (no repetitive outer box walls around every section). `<main id="main">` wraps the full-width masthead, full-width thesis/illo showcase, and the `.studio` grid (`min-width: 1181px`: main column + inspector rail separated by a vertical hairline; under `1181px` one column and `#inspector-toggle` hides). The inspector flows with the page — never trap it in a nested scrollbox.

Required, in order:

- Topbar: brand, folder tabs, hide-sidebar toggle, theme toggle.
- Masthead: kicker (`podcast · date · duration`), display serif `h1` (`data-long` > 64 chars), summary, host/guest pills.
- Showcase (`.showcase`, full width above `.studio`): warm-tinted thesis card (`bottom_line`, accent left bar, italic serif) beside framed hero illo from `821px` (`align-items: start`, `max-height: 400px` `object-fit: contain`); single column without an illo. Hero illo CSS ships only with an illo.
- Chapter map: inline SVG segments sized by turns (4% floor) in turn order with hover/focus readout + jump pills to `annotated-transcript.html#<anchor>`. Omitted if no mapped chapters.
- Takeaways (`.takeaway-tile`): 2 cols from `1024px`, 3 cols from `1720px`; number, bold lead-in sentence (`split_lead`), `+ pin`.
- Claims (`.claim-card`): 2 cols from `1024px`, 3 cols from `1720px`; topic chips when `>=2` topics, left-bordered Evidence callout, `+ pin`, copy-as-prompt.
- Follow-up composer (`#composer`): pinned tray (`<template>`), 4 presets, note, `Copy follow-up prompt` via `copyPrompt` (single-line `stateJSON`, error-only fallback, `localStorage` inside `try/catch`), floating jump pill when off screen.
- Inspector: `#term-search` (`/` focus, Escape clear), live-counted category chips, category SVG bar, grouped terms with `+ pin` (`data-cat` colors, including host/guest links & bios under People), read-next.

Rules: state lives in attributes (`aria-pressed`, `hidden`, `data-*`); zero dead CSS classes; pressed chips/pins keep `--paper` text on hover (WCAG AA).

## Transcript layout

- Chapter rail left, turns right at `min-width: 821px`; one column below.
- Tools top the reading column: search (`<mark>` in `.turn p`, hiding nothing), match count, prev/next, clear, and speaker chips when `>=2` speakers. Sticky only at `min-width: 821px` and `min-height: 641px`.
- Turns carry `id="turn-N"`, `data-speaker`, `data-ts`, and copy-quote-as-prompt; chapter anchors cannot collide with `turn-N` or tool ids. Consecutive same-speaker turns hide repeated labels unless filtered.
- Rail rows use flex (`time` `min-width: 4.2rem`, `.ch-title` `min-width: 0`).

## Topbar, theme, a11y & footer

- Folder tabs keep the same X position on both pages (`<nav>` + `<a>`, `aria-current="page"`, no `role="tablist"`/`role="tab"`/`aria-selected`, identical brand text, same toggle slot, no search/chips in topbar).
- Shared Auto → Light → Dark toggle (`scripts/shared/theme.js`, inline SVG icons, `localStorage` key `render-as-html.theme`, head anti-FOUC script, `:root[data-theme="dark"]` + `prefers-color-scheme` parity).
- Visible `:focus-visible`, print & reduced-motion rules, `<h1 class="sr-only">` in transcript `<main>`, inactive folder tabs use `--ink-soft`.
- Colophon footer sits outside `.studio` as a sibling.

## Avoid

One mega-scroll holding both views. Hero stat tiles counting words/turns. Nested scroll boxes anywhere (inspector or chapter rail — let the page scroll naturally). External fonts/scripts/images. Fabricated term URLs. Copy controls implying another canonical format.
