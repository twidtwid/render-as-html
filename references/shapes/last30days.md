# last30days shape

Load before building a `last30days` brief. Gold file: `examples/last30days.html`, built from `examples/last30days.spec.json`.

## When

A finished `/last30days` run: the engine's compact output plus the host's synthesis (stories, pulled quotes, Polymarket odds, footer). Use `document` or `editorial` for other research.

This is not `last30days --emit=html`. That engine flag writes a plain shareable brief straight from a run: badge, metadata, the synthesis verbatim, engine footer. `scripts/build-last30days.py` makes the designed, interactive artifact from a spec you write. Use the flag for a quick share and this builder for a page someone will read closely and edit.

## How to build

For a first render, write a spec JSON from the finished run and choose a **new** output path; the builder never overwrites a file.

```bash
uv run --python 3.12 scripts/build-last30days.py <spec.json> ~/Reports/<YYYY-MM-DD>-<slug>.html
node scripts/lint-artifact.mjs ~/Reports/<file>.html
node scripts/phone-check.mjs ~/Reports/<file>.html --screenshot /tmp/<slug>-phone.png
```

**After delivery the HTML is the source of truth.** Update a candidate copy of that HTML with the same basename. Keep an unchanged prior copy, preserve story and watch IDs (including through moves), then lint with `--against prior/brief.html candidate/brief.html` and reopen before replacing. A new research run may seed a separate candidate; reconcile hand edits and review notes before adopting it. The checked-in example is a reproducible fixture, not a user report.

To publish, inject the image into the reviewed HTML with `node bin/og-card.mjs <file> --inject` and run published lint and the sensitivity scan in SKILL.md. Do not rebuild from the spec to add metadata.

## Layout

| Width | Layout |
|---|---|
| < 980px | One column. A sticky top bar holds the brand line, **Contents** dropdown and theme toggle. At-a-glance sits under it. |
| 980–1279px | Left contents rail appears. |
| ≥ 1280px | Contents rail · main · at-a-glance rail behind a hairline. |
| ≥ 1800px | Quotes and odds sit beside story prose. |

One scroller: no rail has `max-height` or `overflow-y`. Width: `clamp(1200px, 94vw, 2160px)`; prose at `--measure: 46rem`, tables full width. Hairlines divide stories; only quotes, odds and claim cards are framed.

The shared theme toggle (`scripts/shared/theme.js`) cycles Auto → Light → Dark and saves `render-as-html.theme`. An old `l30-theme` choice is read once, then removed.

## Spec fields

| Field | Content |
|---|---|
| `topic`, `window{from,to}`, `badge` | The engine badge line, verbatim. |
| `title`, `dek`, `description`, `byline`, `generated`, `engine` | Header and meta. The title argues a position. Keep personal names out of public pages. |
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
