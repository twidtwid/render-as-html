# Waterfall — cumulative bridge

Load before implementing or changing the waterfall primitive. The reference implementation is `examples/primitives/12-waterfall.html`.

- **Pick when:** a start value becomes an end value through 3–8 named, signed steps, and the reader must see *which steps moved it*. Classic cases: a month-over-month spend bridge, a latency budget by stage, a revenue or headcount walk.
- **Do not pick when:** the steps do not sum to the total (the bridge would lie), there are more than about 8 steps (group the small ones into "other"), every step has the same sign (use `stacked-bar` or `bar`), or the order is arbitrary and only size matters (`bar`).
- **Required:**
  - Totals stand on the baseline. Each step floats from the running total before it to the one after it. A dashed connector carries the running total to the next bar.
  - Show direction three ways: a **sign glyph** in the value label (`+12.4`, `−8.6`, `= 90.6`), a **fill style** (solid increase, hatched decrease, neutral total) and color. A legend names all three.
  - Print the value on every bar. State the unit and the net change in the header.
  - The script computes running totals from the steps. Check that start plus steps equals the stated end.
- **Interaction:** Two `aria-pressed` buttons switch between the bridge and a Before → After delta view, where every change starts at a zero baseline so sizes compare directly. Each bar is a button: click, Enter or Space pins its readout (`aria-live="polite"`) with the change and the running total before and after. Repeat or press Escape to clear.
- **Avoid:** a y-axis that does not start at zero in the bridge view; red and green as the only sign cue; connectors drawn as solid lines that read as bars; reordering steps by size when they happened in sequence.

**Self-check before drawing:** add the steps by hand. If the sum is not the end total, fix the data before the chart. If one step is under about 2% of the total, it will render as a sliver: merge it or label it outside the bar.
