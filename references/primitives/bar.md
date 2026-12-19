# Bar — ranked top-N

Load before implementing or changing the bar primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/02-bar.html`.

- **Pick when:** ≤12 items where order matters and a single magnitude per item is the signal.
- **Required:** the name sits in its own subgrid column to the left of the bar (never on the bar with a text-shadow); ochre marks the current leader and terracotta marks the rest. Bar, name, value and Δ align across rows on the subgrid; a secondary dimension (Δ, age, score) gets its own right-edge column.
- **Interaction:** Keep the maximum magnitude emphasized across sort orders and show the unit. Sort by value, name or the secondary dimension without changing the scale.
- **Avoid:** text-shadow or outline glow on labels (illegible); per-bar rainbow coloring; bars without a max-width cap.
