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

CSS: `examples/podcast.html` marks `scaffold:podcast-shared-css` (both pages) and `scaffold:podcast-briefing-css` (briefing only). Transcript CSS and page scripts live in the renderer; never repeat a shared rule there.

## Briefing layout

Three zones at `min-width: 1181px`: left rail (hero, host and guest cards), center (thesis, takeaways, claims), right inspector (terms, then read-next). Under `1181px` the inspector drops below the center and its toggle hides. Under `821px`, one column.

Required: topbar (brand, folder tabs, hide-sidebar toggle, theme toggle); hero (kicker, serif `h1`, one-sentence summary, meta row); host and guest cards when data exists; thesis pull-quote from `bottom_line` (italic serif, left-aligned, no accent bar); numbered takeaways in one column, no tile grid; claim cards (topic, claim, Evidence line, copy-as-prompt); terms grouped People / Organizations / Concepts / Tools / Books and articles; read-next list.

Compact: card gap near `0.6rem`, padding near `0.9rem 1.05rem 1rem`, no tall gap between thesis and takeaways.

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

- The inspector is sticky only on the wide layout, as a bounded scrollbox: `max-height: calc(100dvh - <topbar>)`, `overflow-y: auto`, `overscroll-behavior: contain`. The left rail does the same from the two-column breakpoint.
- The colophon footer follows the main grid as a sibling. Never put it in the grid with `grid-column: 1 / -1`; sticky rails can paint over it.

## Avoid

One mega-scroll holding both views. Hero stat tiles counting words, turns or production artifacts. External fonts, scripts or images. Fabricated term URLs (no `url` means plain text). Copy or export controls that imply another canonical format.
