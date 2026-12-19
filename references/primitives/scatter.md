# Scatter — two-dimension trade-off

Load before implementing or changing the scatter primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/10-scatter.html`.

- **Pick when:** two genuinely independent dimensions, both well spread, across ≥10 points, where the *relationship* (correlation, trade-off, outliers, quadrants) is the signal rather than a ranking. Classic cases: cost vs. quality, latency vs. throughput, risk vs. reward.
- **Do not pick when:** points cluster tightly on one or both axes, or there are ≤8 points. Labels collide into an unreadable pile and the chart overstates the spread. That was the 2026-05-25 omega-3 failure: 8 supplements clustered at EPA 1860–2580 mg and $0.50–$3, with five labels stacked on top of each other. **Rank them with `bar` instead.** A scatter is honest only when the cloud fills the plane.
- **Required:**
  - Label both axes with units and direction-of-good (e.g. `cheaper ← x → pricier`, `worse ↓ y ↑ better`). Use a log scale when one dimension spans more than 2 orders of magnitude, and mark it `(log)` on the axis title.
  - **Median crosshair guides** split the cloud into four quadrants with the median values labeled; that is what turns a dot soup into "cheap and good lives top-left".
  - Carry marker identity by **shape and color**, never color alone (circle, square, triangle, diamond per group), so the plot survives colorblind viewing and greyscale screenshots.
  - Provide hover and focus detail: a point reveals its name and both coordinates. A `<title>` child on each marker gives the same text to assistive tech and native tooltips. Points are keyboard-focusable with `tabindex="0"`.
- **Interaction:** Tap or press Enter to pin the readout; repeat or press Escape to clear. Toggle always-on labels (on for ≤15 points, off when dense so hover carries identity) and toggle the median guides. Hovering or focusing a point pins its readout. Optional: a brush or lasso filters a region when the point count is high.
- **Avoid:** scatter for ranking (that is `bar`); always-on labels on a dense cloud (they collide; switch to hover-only); a third dimension smuggled in as bubble area unless it is needed and legended; an unscaled axis that crushes a long-tailed dimension into the corner (use log).

**Self-check before drawing:** plot the points mentally. If any two labels would overlap with always-on labels, either the data is too clustered for scatter (use `bar`) or labels must be hover-only. If the cloud hugs one axis, the second dimension is not earning its place; rank instead.
