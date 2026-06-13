# Info messages render in error color

## Status
Planned — not yet implemented.

## Problem
`draw_error` renders all bottom-bar messages in `COLOR_DANGER` (red) regardless
of severity. Messages like `"! Project filter on"` and `"! Renamed to foo"` are
informational but appear alarming. Red implies something went wrong.

## Request
Neutral color (dim white or primary) for info/success messages, red only for
actual errors. The `!` prefix on info messages should also be dropped — it is a
carry-over from error formatting and is misleading on success feedback.

## Acceptance criteria
- [ ] Info/success messages render in `COLOR_DIM` or `COLOR_PRIMARY`, not red
- [ ] Error messages from failed operations remain `COLOR_DANGER`
- [ ] The `!` prefix is removed from non-error messages in `draw_error` or its callers
- [ ] No change to display position, timeout, or severity tracking logic
