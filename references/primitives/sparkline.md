# Sparkline — stat-tile cluster

Load before implementing or changing the sparkline primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/03-sparkline.html`.

- **Pick when:** 2–4 hero metrics where each metric is the subject (not an artifact count) and the current value plus recent-trend shape is the one-glance read.
- **Required:** one accent color for the spark line across all tiles. The delta carries direction-of-good (ok / accent / muted). The latest-point dot is hollow (paper fill, accent stroke) so it reads as a marker rather than a glitch. A faint area fill (`opacity ~0.08`) is optional weight, not a true area chart.
- **Interaction:** Tap or use the focused slider (arrows, Home, End) for exact readings. Hovering the spark drops a vertical guide and a value/time tooltip at the nearest data point.
- **Avoid:** 4+ tiles (that crosses into dashboard territory); stat tiles that count the artifact itself; axis tick marks per data point (the tooltip carries precision).
