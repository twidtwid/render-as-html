# last30days shape

Use a finished `/last30days` run plus the host’s synthesis. The engine’s `--emit=html` produces a plain brief. For interactive output, follow `examples/last30days.spec.json` and `examples/last30days.html`. Use `document` or `editorial` for other research.

## How to build

Start optional hero art alongside `/last30days`. Read the saved raw Markdown once research finishes. Terminal progress can omit evidence. Synthesize the JSON spec, including the finished `heroImage` if used. Choose a new output filename.

Build, validate and stage the social card together. This command stays local.

```bash
node scripts/build-artifact.mjs --shape last30days --validate --inject-og --published spec.json brief.html
```

Inspect `brief.html` and `brief.og.png`. For an explicitly public link, run `node scripts/publish-html-app.mjs brief.html`. It uploads both, sets absolute social URLs and checks the hosted page and image. Anyone can read or index the result.

For HTML alone, use `python3 scripts/build-last30days.py - draft.html < spec.json`. Both builders accept `-` for stdin and refuse to overwrite. Prompts use the final basename.

**After delivery edit the HTML.** Keep a prior copy. Preserve story and watch IDs through moves. Reconcile new research with hand edits and notes. Run `node scripts/validate.mjs --against prior/brief.html --inject-og --published candidate/brief.html` and reopen before replacing.

## Layout

One scroller, hairline dividers, `clamp(1200px, 94vw, 2160px)` width, 46rem prose and full-width tables. The top bar cycles Auto, Light and Dark.

- ≤640px shows six evidence rows in sort order. **Show all** and **Show fewer** switch views. Text and source filters search all rows. Clearing both restores the prior view. Print includes all rows.
- Below 980px use **Contents**. Wider screens have a left rail.
- ≥1280px moves the inline summary to the right rail. **Hide sidebar** frees that column. **Show sidebar** restores it. Browser storage saves `render-as-html.last30days.railRight` when available.
- ≥1800px places quotes and odds beside prose.

## Spec fields

| Field | Content |
|---|---|
| `topic`, `window{from,to}`, `badge` | The engine badge line, verbatim. |
| `title`, `dek`, `description`, `byline`, `generated`, `engine` | Header and meta. The title argues a position. Keep personal names out of public pages. |
| `heroImage` or `hero_image` | Optional `data:image/png;base64,…` or `data:image/jpeg;base64,…` above the headline. Canonical base64 only. No URLs, paths, SVG or truncated files. |
| `heroAlt`, `heroCaption` | Optional plain text. Leave alt empty for decorative art. |
| `register` | Optional audience badge: `default`, `exec`, `dev`, `creator` or `eli5`, as passed to the engine's `--register`. Omit it for no badge. |
| `tldr[]` | 3–5 sentences, the short version. |
| `sources[]` | `{id, items, engagement, unit}` from the engine footer. Drives the bar chart and the glance card. Source ids are listed below. |
| `total_items`, `freshness`, `top_voices[]`, `glance_odds[]` | At-a-glance card. `freshness` is the engine's thin-evidence warning, if any. |
| `stories[]` | `{id, headline, sources[], uncertainty?, html, quotes[], odds[], scorecard[]}`. `uncertainty` is the engine's tag, `single-source` or `thin-evidence` (one or a list); it adds a labelled badge under the headline. Use unique, stable, whitespace-free IDs distinct from fixed page controls (including `comparison`, `hiring-signals`, `patent-signals`) and the `fb-` prefix. Both `html` and `now_html` support only text, `<p>` and `<a href>` without other attributes. All citations require absolute HTTP(S) URLs. `sources` drives the source filter. |
| `quotes[]` | `{platform, author, url, meta, text, translated?}`. The six best pulled quotes in the whole brief, at most. |
| `odds[]` | `{value, label, detail, url}`. Percentages only, never dollar volume. |
| `scorecard[]` | `{k, pitch, now|now_html, status: gap|open|ok}`. Only for a company/product with a fetched pitch. |
| `comparison` | Optional head-to-head table for a COMPARISON run: `{title?, entities[], rows[]{dimension, cells[]}, note?}`. One plain-text cell per entity, 5 to 15 words. |
| `hiring_signals`, `patent_signals` | Optional: `{title?, digest?, signals[]{title, html}}`. Only when the report has a "Jobs Page Secret Signals" or "Patent Secret Signals" section. `digest` is the engine's `Board:` or `Filings:` line. `html` follows the story markup rule. An empty `signals` list renders nothing. |
| `patterns[]` | `{text, cite, url}`. The KEY PATTERNS list. |
| `where_headline`, `where_text` | The chart section; the headline argues. |
| `evidence[]` | `{platform, date, voice, url, text, engagement|null}`. Every cited item. |
| `watch[]`, `watch_title` | Optional. What would change the story; batch copy-as-prompt. |
| `followups[]` | The invitation's 2–3 questions; each copies a prompt. |
| `engine_footer` | The engine's fenced footer text, verbatim, minus any local saved-file path. |
| `og_image` | Publish only. |

## Source ids

Every v5.0.1 source has a label and a glyph: reddit, x, youtube, podcasts, tiktok, instagram, hackernews, bluesky, threads, truthsocial, polymarket, grounding (shown as Web), github, linkedin, pinterest, digg, arxiv, techmeme, news_rss, perplexity, trustpilot, amazon, meta_ads, jobs, corpus (Your files), devto, v2ex, juejin, xiaohongshu, dripstack, telegram, stocktwits.

The engine's search aliases resolve to those ids: hn, dev.to, bsky, truth, web, xhs, meta, meta-ads, podcast, xquik. Specs that use `web` still build. An unknown id shows its own name and a neutral dot.

## Rules carried from /last30days

No em or en dashes in prose you write. No raw score tuples. Cite inline. The engine footer goes in the page footer. Platform glyph and name always appear together, so color is never the only signal.
