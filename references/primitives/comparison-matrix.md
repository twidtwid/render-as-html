# Comparison matrix — items as columns

Load before implementing or changing the comparison-matrix primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/07-table-comparison.html`.

- **Pick when:** an "X vs Y vs Z" decision matrix with shared criteria where the reader tunes weights and sees who wins live; 2–5 items and 3–10 criteria.
- **Required:** items as columns (entities as rows would be a dashboard, not this shape; the axis flip is the point). The weight column sits on the far left with a full-height +/− stepper flanking the input (no native browser spinners). Normalize the aggregate row to 0–100 so total-weight changes do not mask relative position. Show explicit `↑ better` / `↓ better` directions per criterion. A per-row star plus ochre tint marks the row winner; the overall winner in the footer goes terracotta. Include round-trip `copy as prompt` with a visible textarea fallback.
- **Interaction:** Preserve focus during edits, share ranks for ties, and never declare a winner without positive weight or eligible items. Export the same result. Step or type any weight from 0–5; per-row and overall winners recompute on every change.
- **Avoid:** entities-as-rows layout; tiny native spinner buttons; weights without bounds; copy buttons that imply another canonical format (use `copy as recommendation` / `copy as prompt`, not `copy as markdown`).
