# Dense ops table

Load before implementing or changing the dense-ops-table primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/06-table-ops.html`.

- **Pick when:** a flat list of records keyed by an identifier, with ≥6 rows, where filtering and sorting are the central interaction. This is the instrument-register workhorse.
- **Required:** a mono first column for the identifier, sans labels in the middle, and right-aligned mono numerics with `tabular-nums`. Status pills carry an outline, a colored dot and text so color is never the sole signal. The footer reports the true row count, not the filtered count.
- **Interaction:** Use native sort buttons. Compute the median on visible observations, average the middle pair, and distinguish no observations from zero. Clicking a column header cycles the sort ascending, descending, then off (always escapable). A pill filter in the toolbar inverts (ink fill, paper text) when active. Search across identifier and label fields.
- **Avoid:** color-only status; footers that misreport dataset size when filtered; sorts with no neutral state.
