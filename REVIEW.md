# Review Guide

Review every change for **correctness, regressions, security/privacy, and behavior tests**. Ignore formatting, naming, and style nits.

- **Correctness:** trace changed behavior end to end; flag logic errors, broken invariants, and unhandled failure paths.
- **Regressions:** check existing callers, state and data compatibility, migrations, and affected edge cases.
- **Security/privacy:** look for secret exposure, unsafe input handling, auth or data-access gaps, and unintended retention or disclosure.
- **Behavior tests:** require tests that exercise real boundaries and user-visible behavior; reject tests that only assert implementation details.
- **Fix loop:** allow at most 2 review-fix iterations; if findings remain, report them clearly and leave the change unmerged.
- **Output:** report findings by severity with file/line evidence, expected behavior, and a reproducing test or test gap.
- **Scope:** stay within the change and its affected surfaces; report unrelated follow-ups separately.
