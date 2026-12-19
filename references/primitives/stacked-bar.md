# Stacked bar — composition over time

Load before implementing or changing the stacked-bar primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/04-stacked-bar.html`.

- **Pick when:** categories sum to a meaningful whole each period (success/fail buckets, traffic mix, deal stages) with 7–30 periods on the x-axis.
- **Required:** the y-axis recomputes when categories toggle off; the stack runs bottom-up in severity-ascending order; each column tooltip shows that day's breakdown and total. The chip legend doubles as the filter (clicking removes that category from the stack).
- **Interaction:** Update the visible total alongside the axis and label calendar days in a consistent time zone. Hover any column for the full breakdown tooltip; click chips to remove or add categories.
- **Avoid:** categories that do not sum cleanly (use grouped bars); a fixed y-axis when categories can toggle off.
