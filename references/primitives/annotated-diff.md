# Annotated diff — code review primitive

Load before implementing or changing the annotated-diff primitive. The compact picker and stub live in `SKILL.md` §Canonical primitives; the reference implementation is `examples/primitives/08-diff.html`.

- **Pick when:** reviewing code changes, security findings, or any line-anchored critique where adjacency to the source matters more than a side panel.
- **Required:** findings sit in the diff, anchored to the line they touch. Severity shows three ways (strip count at the top, left bar on the finding card, colored badge fill) so color is never the only signal. Use explicit `L<n> · new` / `L<n> · removed` line labels so reviewers know which side they are commenting on. Put `+`/`−` gutter chars in their own column as well as the row background tint. Syntax highlighting uses local CSS classes only (no Prism, no CDN, no runtime tokenizer). Each finding has a `copy as prompt` control that quotes the line context.
- **Interaction:** Show success only after the clipboard write resolves; select a fallback on failure. Click any line number to copy a `file:line` reference and flash the gutter. A finding's copy button round-trips as a pasteable instruction. A `show nits` toggle hides low-priority findings.
- **Avoid:** findings in a sidebar separated from the lines they discuss; color-only severity; runtime syntax highlighters or CDN dependencies.
