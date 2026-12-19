# Donut — categorical status mix

Load before implementing or changing the donut primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/01-donut.html`.

- **Pick when:** 2–5 mutually exclusive categories where the proportion is more useful at a glance than the absolute counts.
- **Required:** the subject count sits in the center (never a category count or an artifact count). The ring track uses `--rule-soft` so partial fills do not read as missing data. Put the legend on a CSS subgrid so counts and percents align in columns across rows.
- **Interaction:** Expose the active filter with `aria-pressed` and reset it on clear. Click a legend row to isolate that segment and dim the others. A visible `× clear` appears while a filter is active.
- **Avoid:** 6+ slivers (use a stacked bar instead); a donut alone as a hero (pair it with the data beneath).
