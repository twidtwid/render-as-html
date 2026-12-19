# Heatmap — row by column density

Load before implementing or changing the heatmap primitive. The reference implementation is `examples/primitives/13-heatmap.html`.

- **Pick when:** one measure is defined for every pair of two categorical or binned dimensions (≥4 rows × ≥4 columns), and the *pattern across the grid* is the signal: a hot row, a hot column, a cluster. Classic cases: error rate by service and time window, test coverage by module and suite, activity by weekday and hour.
- **Do not pick when:** the grid is sparse or small (use `dense-ops-table`), one dimension is continuous time for a few series (`line-chart`), or exact ranking matters more than pattern (`bar`). Past about 12 columns the numbers no longer fit a phone: bin the columns.
- **Required:**
  - Build it as a real `<table>` with `scope` on row and column headers, so it reads in order without CSS.
  - Print the **number in every cell**. The tint is a second cue, never the only one.
  - Use one ordered ramp of at most 5 steps, light to dark, from one hue mixed with the surface. Switch the text color on the darkest step to keep AA contrast. A legend gives the range of each step.
  - Add row and column summaries (mean or total) as a last column and a footer row, set apart by a rule.
  - Mark cells at or above the threshold with a non-color cue: heavy border and bold number.
- **Interaction:** Two `aria-pressed` buttons switch between All and Above threshold; the second dims other cells but keeps their numbers. Each cell is a `<button>`: click, Enter or Space selects it and the readout (`aria-live="polite"`) gives row, column, value, threshold state and both summaries. Repeat or press Escape to clear.
- **Avoid:** a rainbow or red-green ramp; a diverging ramp for one-sided data; color with no numbers; a wide grid that scrolls sideways on a phone; filtering that removes cells and changes the summaries.

**Self-check before drawing:** read the grid in greyscale. If the hot cells are not obvious from the numbers and borders alone, the ramp is carrying too much.
