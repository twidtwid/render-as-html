# Log stream — chronological event table

Load before implementing or changing the log-stream primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/09-logs.html`.

- **Pick when:** the data is a tail of timestamped events with a categorical level, newest-first reading is the default, and payloads have structure worth expanding.
- **Required:** three live-state cues (pulsing dot, LIVE/PAUSED label, button mode-flip) so state reads without sound and survives a screenshot. New rows flash ochre and fade over about 1.2 s for peripheral-glance detection. FATAL fills its pill background; other levels are outline-only so visual weight matches operational weight. Counts cover the full event set, never the filtered view. Expanded payloads use the same syntax-token palette as the diff primitive (keys terracotta, strings ochre, numbers note-blue).
- **Interaction:** Keep expanded IDs through filters and appends, and display payloads as text. Use multi-select level chips, search across messages, and click any row to expand its payload. A `⏸ pause tail` control freezes scroll and tail state so investigation does not lose the reader's place.
- **Avoid:** live-only state cues (they must read when muted or in a screenshot); identical pill styling for FATAL and ERROR; expanding a row that destroys scroll position.
