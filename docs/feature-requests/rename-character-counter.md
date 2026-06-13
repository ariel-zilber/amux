# No character counter during session rename

## Status
Planned — not yet implemented.

## Problem
The rename input enforces a 20-character limit (`_NAME_MAX = 20`) but gives the
user no indication of how many characters remain. Users either hit the silent
wall and wonder why typing stopped, or they count manually.

## Request
Show a `14/20` counter at the right edge of the name input field while the user
is typing. Update it on every keystroke. The counter turns `COLOR_DANGER` when
the remaining count reaches 0.

## Acceptance criteria
- [ ] A `{current}/{max}` counter is visible at the right side of the name field during rename and new-session name entry
- [ ] Counter updates on every keystroke
- [ ] Counter renders in `COLOR_DANGER` when `current == max`
- [ ] Counter renders in `COLOR_DIM` otherwise
- [ ] No layout change when the field is not focused
