# last30days shape

Load before building a `last30days` brief. Gold file: `examples/last30days.html`, built from `examples/last30days.spec.json`.

## When

A finished `/last30days` run: the engine's compact output plus the host's synthesis (stories, pulled quotes, Polymarket odds, footer). Not for other research; use `document` or `editorial` for those.

## How to build

For a first render, write a spec JSON from the finished run and choose a **new** output path. The builder refuses to overwrite existing files.

```bash
uv run --python 3.12 scripts/build-last30days.py <spec.json> ~/Reports/<YYYY-MM-DD>-<slug>.html
node scripts/lint-artifact.mjs ~/Reports/<file>.html
node scripts/phone-check.mjs ~/Reports/<file>.html --screenshot /tmp/<slug>-phone.png
```

**After delivery the HTML is the source of truth.** Update a candidate copy of that HTML with the same basename. Keep an unchanged prior copy, preserve story and watch IDs (including through moves), then lint with `--against prior/brief.html candidate/brief.html` and reopen before replacing. A new research run may seed a separate candidate, but reconcile hand edits and review notes before adopting it. The checked-in example is a reproducible fixture, not a user report.

To publish, inject the image into the reviewed HTML with `node bin/og-card.mjs <file> --inject` and run published lint and the sensitivity scan in SKILL.md. Do not rebuild from the spec to add metadata.

## Layout (mobile-first)

| Width | Layout |
|---|---|
| < 980px | One column. A sticky top bar holds the brand line, a **Contents** dropdown and the theme toggle. The at-a-glance card sits under the header. |
| 980–1279px | The left contents rail (sticky, scroll-spy) appears. The at-a-glance card stays inline. |
| ≥ 1280px | Three columns: contents rail · 46rem prose · sticky at-a-glance rail. |

The theme toggle cycles Auto → Light → Dark and is saved in `localStorage` (`l30-theme`). Auto follows `prefers-color-scheme`.

## Spec fields

| Field | Content |
|---|---|
| `topic`, `window{from,to}`, `badge` | The engine badge line, verbatim. |
| `title`, `dek`, `description`, `byline`, `generated`, `engine` | Header and meta. The title argues a position. Keep personal names out of public pages. |
| `tldr[]` | 3–5 sentences, the short version. |
| `sources[]` | `{id, items, engagement, unit}` from the engine footer. ids: reddit, x, youtube, tiktok, instagram, hackernews, bluesky, threads, polymarket, podcasts, github, web. Drives the bar chart and the glance card. |
| `total_items`, `freshness`, `top_voices[]`, `glance_odds[]` | At-a-glance card. `freshness` is the engine's thin-evidence warning, if any. |
| `stories[]` | `{id, headline, sources[], html, quotes[], odds[], scorecard[]}`. Use unique, stable, whitespace-free IDs distinct from fixed page controls and the `fb-` prefix. Both `html` and `now_html` support only text, `<p>` and `<a href>` without other attributes. All citations require absolute HTTP(S) URLs. `sources` drives the source filter. |
| `quotes[]` | `{platform, author, url, meta, text, translated?}`. The six best pulled quotes in the whole brief, at most. |
| `odds[]` | `{value, label, detail, url}`. Percentages only, never dollar volume. |
| `scorecard[]` | `{k, pitch, now|now_html, status: gap|open|ok}`. Only for a company/product with a fetched pitch. |
| `patterns[]` | `{text, cite, url}`. The KEY PATTERNS list. |
| `where_headline`, `where_text` | The chart section; the headline argues. |
| `evidence[]` | `{platform, date, voice, url, text, engagement|null}`. Every cited item. |
| `watch[]`, `watch_title` | Optional. What would change the story; batch copy-as-prompt. |
| `followups[]` | The invitation's 2–3 questions; each copies a prompt. |
| `engine_footer` | The engine's fenced footer text, verbatim, minus any local saved-file path. |
| `og_image` | Publish only. |

## Rules carried from /last30days

No em or en dashes in prose you write. No raw score tuples. Cite inline. The engine footer goes in the page footer. Platform glyph and name always appear together, so color is never the only signal.
