# Gantt — parallel schedules

Use [the release schedule](../../examples/primitives/14-gantt.html) when the reader needs to see which tasks overlap, how long each runs and what blocks a deadline. A timeline works better for isolated events. Use a flow diagram for decisions and loops without a time scale.

## Draw the schedule

- Put every track on the same horizontal calendar. Name the interval and unit above the plot. In the example, a task from 8 to 9 June spans two whole days. Start the bar at the left edge of the first day and stop at the right edge of the last.
- Keep stable task IDs. Store the track, dates, status, owner, predecessor ID and any milestone separately. A diamond marks an event at the bar end. An arrow runs from a predecessor to its dependent task.
- Pair each fill with a status glyph and a word. The sample uses ✓ Done, ◉ Active and ⊘ Blocked. Keep blocked work visible even when it has no progress.
- Label the Today line. The sample freezes the snapshot at 13 June. For live data, calculate the date in the schedule’s time zone and hide the line outside the plotted interval.

## Check the interactions

Choose a track with the pressed-state buttons. Keep the calendar fixed, remove connectors to hidden rows and retain the predecessor name in the detail text. All tracks restores the schedule. Changing tracks clears the pin.

Click a row or use Enter or Space to pin dates, owner, dependencies and the milestone in the live readout. Repeat or press Escape to clear. Hiding Today should leave a pinned row intact.

At 375 px, scroll the chart inside its labelled region. Check that the page itself stays still horizontally and that the day labels, diamonds and arrowheads survive printing.
