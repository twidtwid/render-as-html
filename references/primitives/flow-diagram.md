# Flow diagram — decisions and recovery

Use [the publication flow](../../examples/primitives/15-flow-diagram.html) to answer “What can happen next, and under what condition?” Use a Gantt chart when elapsed time matters or a topology view when relationships have no direction.

## Map the transitions

- Give each state a stable ID, a short name and one rule a reader can check. Keep transitions as separate source, destination and label triples.
- Draw the successful path first. Place rollback and failure branches in their own lane. Use a pill for the start, a rounded box for work, a diamond for a guard, a heavy border for a terminal state and a dashed octagon for a hazard. Keep the type in text.
- End each arrow at the destination border. Label decisions on both exits and use verbs on action edges. A stopped release can still have an outgoing recovery action.
- Provide a narrow layout with the same IDs and transition direction. In the sample, the forward path runs down the left and recovery runs up the right.

## Check the interactions

Click a node or press Enter or Space to emphasize every incoming and outgoing transition. Keep the guard or invariant and both neighbor lists in a polite live region. Repeat or press Escape to clear.

Turn off **Show failure paths** while Blocked is selected. The branch, its arrows, its keyboard stops and the stale selection must all disappear. Select Valid? and restore the branch. The readout should now include both exits. Verify arrowheads and shape distinctions in light mode, dark mode and print.
