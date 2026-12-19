# Line chart — series over time

Load before implementing or changing the line-chart primitive. The reference implementation is `examples/primitives/11-line-chart.html`.

- **Pick when:** 2–5 series share one unit and one ordered axis (time, version, load step) across ≥8 points, and the *shape* is the signal: trend, gap between series, or the point where a line crosses a limit. Classic cases: p50/p95/p99 latency, cost per day by tier, error rate before and after a release.
- **Do not pick when:** there are ≤6 points (use `bar`), the series have different units (two charts, never two y-axes), parts sum to a whole (`stacked-bar`), or one number with a trend is the subject (`sparkline`). More than 5 lines is a tangle: split or filter first.
- **Required:**
  - Label both axes with units, draw horizontal gridlines, and start a magnitude axis at zero. State direction-of-good in the header.
  - Carry series identity by **stroke style and marker shape** as well as color (solid + circle, dashed + square, dotted + triangle). The legend shows the same stroke and marker.
  - Draw a threshold as its own dashed-dotted line with a text label (`SLA p99 600 ms`), never as a fourth series color.
  - One readout (`aria-live="polite"`) reports every visible series at the selected x, plus the distance from the threshold.
- **Interaction:** Series chips are buttons with `aria-pressed`; a hidden series leaves the chart and the readout. The chart is one focus stop: ArrowLeft/ArrowRight move the crosshair, Home/End jump to the ends, Escape clears. Pointer hover or drag moves the same crosshair. Keep `touch-action: pan-y` so the page still scrolls.
- **Avoid:** smoothing that invents values between points; a truncated y-axis that turns noise into a cliff; a tooltip that follows the pointer and covers the line; per-point tab stops (14 points × 3 series is 42 stops).

**Self-check before drawing:** if two lines cross more than a few times or sit within a few pixels for most of the range, the chart will not separate them. Plot the difference, or use small multiples.
