# Podcast Shape Reference

Load before changing `bin/render-podcast` or the podcast examples, or hand-making a podcast artifact.

## Input

`episode.package.json` from the podcastify/podcast-transformer pipeline:

- `episode.{title,short_title,podcast_title,episode_number,episode_url,description,published_at,duration_seconds,hosts,guests}`
- `bottom_line`, `built_for`, `takeaways[]`, `claims[]{topic,claim,evidence}`
- `terms[]{term,name,category,confidence,notes,url}`
- `chapters[]{anchor_id,timestamp,title,turn_index,turn_id}`
- `turns[]{speaker,text,id,timestamp,word_count}`
- `links[]` or `read_next[]` with `{url,label,note}`; `outputs.{summary_html,annotated_transcript_html}`

Unknown fields must never break rendering.

## Output

Always two sibling files: `podcast-at-a-glance.html` and `annotated-transcript.html`.

Run `uv run python bin/render-podcast episode.package.json -o draft/`. Identical reruns are harmless. After handoff, edit the HTML. To regenerate, use a fresh directory and compare; `--replace` discards destination edits (staged with rollback, not crash-atomic).

Keep the package and local pages private. To publish, use `--public -o shared/` in a separate, empty directory. It projects known display fields (`contracts/podcast-public.json`, shared with lint) into the page and its embedded source. It cannot redact personal data inside approved prose, and the scope marker is not proof of review. Review both pages and the JSON, reconcile local edits, inject both cards, then run `node scripts/validate.mjs --published` on each.

Both files are standalone source documents:

- They link each other through the folder tabs.
- They include `<link rel="icon" href="data:,">` and the global summary-card metadata.
- No `og:image`, `twitter:image` or `summary_large_image` without a real hosted sibling thumbnail.
- They embed the **same** package JSON (`episode_dir` cut to its basename), or the same public projection, as `<script type="application/json" id="episode-data">`, escaping `<`, `>` and `&` so `</script>` cannot end the island.

CSS: `examples/podcast.html` marks `scaffold:podcast-shared-css` (both pages) and `scaffold:podcast-briefing-css` (briefing only). Transcript CSS and page scripts live in the renderer; never repeat a shared rule there. The examples carry the renderer's scripts verbatim.

## Briefing layout

A full-width masthead, then two zones at `min-width: 1181px`: main column and a sticky inspector rail (`--rail-w: 21rem`). Under `1181px` the inspector drops below the main column and its toggle hides. `<main id="main">` wraps the masthead and the grid.

Required, in order:

- Topbar: brand, folder tabs, hide-sidebar toggle, theme toggle.
- Masthead: kicker (podcast title · date · duration), display serif `h1` (`data-long` over 64 characters), summary, one pill per host and guest.
- Thesis card from `bottom_line`: warm tint, accent left border, italic serif. With `illo{src,caption,credit}` (inline JPEG, PNG or WebP data URI) the framed hero illo sits beside it from `821px`; without one, a single column.
- Chapter map: inline SVG, one linked segment per mapped chapter, as wide as its share of turns (4% floor), in turn order. Hover or focus fills the readout (title, timestamp, turn count). Pills repeat the links. No chapters, no card.
- Takeaways (`.takeaway-tile`): number, first sentence bold when a second follows (`split_lead`), `+ pin`.
- Claims (`.claim-card`): topic chips when there are two or more topics, claim, left-bordered Evidence callout, `+ pin`, copy-as-prompt.
- Follow-up composer (`#composer`, last in the main column): tray of pinned items with remove buttons, four presets, note, "Copy follow-up prompt". A floating pill jumps to it while something is pinned and it is off screen.
- Inspector: `#term-search` (`/` focuses, Escape clears), category chips with live counts (only groups that have terms), category bar, terms grouped People / Organizations / Concepts / Tools / Books and articles with `+ pin`, host and guest bios, read-next.

Rules:

- State lives in attributes (`aria-pressed`, `hidden`, `data-*`), not classes. Colors by category come from `data-cat`.
- Every class the example styles must appear in fixture output; JS-built markup comes from a `<template>`.
- A pressed chip or pin keeps `--paper` text on hover. Accent text on an `--ink` ground fails AA.
- The composer prompt goes through `copyPrompt` (one line of `stateJSON`); the fallback field shows only on a clipboard error. Pins, preset and note persist in `localStorage` inside `try/catch`.
- Hero illo CSS ships only with an illo.

## Transcript layout

- Chapter rail left, turns right at `min-width: 821px`. Below that, one column with the rail capped to an internal scroll area.
- Tools top the reading column: search, match count, previous/next, visible clear, and speaker chips when there are two or more speakers. Sticky only at `min-width: 821px` and `min-height: 641px`.
- Search covers turn text only: `<mark>` inside `.turn p`, hiding nothing. A speaker chip hides the other speakers' turns.
- Each turn has `id="turn-N"`, `data-speaker`, `data-ts` and a copy-quote-as-prompt button. Chapter anchors cannot be `turn-N` or a tool id.
- Consecutive turns by one speaker hide the repeated label, unless a speaker filter is on.
- Rail rows use flex so wrapped titles stay clear of the timestamp: row `display: flex; align-items: flex-start`; `<time>` `flex: 0 0 auto; min-width: 4.2rem`; title `<span class="ch-title">` `flex: 1 1 auto; min-width: 0`.

## Topbar parity

Folder tabs keep the same X position on both pages.

- Brand text is identical. No "Transcript" or other view suffix.
- Same toggle slot: it hides the chapter rail (transcript) or the term inspector (briefing).
- Search and speaker chips never go in the topbar.
- Tabs are page links: `<nav>` + `<a>`, `aria-current="page"` on the active one. No `role="tablist"`, `role="tab"` or `aria-selected`.

## Theme and a11y

- Shared toggle, Auto → Light → Dark (`scripts/shared/theme.js`). Auto follows the system and is the default; it replaced the light-default `body.dark` rule (owner decision D1).
- Dark tokens sit on `:root[data-theme="dark"]`, plus a `prefers-color-scheme` copy for script-off loads. The renderer asserts the exact dark block; change both together.
- A `<head>` script sets `data-theme` before first paint. The choice is saved in `localStorage` key `render-as-html.theme`, inside `try/catch` (`file://`, sandboxes).
- Icons are inline SVG (Unicode sun and moon break on iOS Safari).
- Tabs, buttons, fields and links need visible `:focus-visible`. Keep the print and reduced-motion rules.
- The transcript has `<h1 class="sr-only">` inside `<main>`.
- Inactive folder-tab text uses `--ink-soft`, not `--muted`, for contrast.

## Scroll and footer

- The inspector is sticky only on the wide layout, as a bounded scrollbox: `max-height: calc(100dvh - <topbar>)`, `overflow-y: auto`, `overscroll-behavior: contain`.
- The colophon footer follows the main grid as a sibling. Never put it in the grid with `grid-column: 1 / -1`; sticky rails can paint over it.

## Avoid

One mega-scroll holding both views. Hero stat tiles counting words, turns or production artifacts. External fonts, scripts or images. Fabricated term URLs (no `url` means plain text). Copy or export controls that imply another canonical format.
