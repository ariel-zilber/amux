# Cursor highlight indistinguishable from active session highlight

## Status
Planned — not yet implemented.

## Problem
Both the cursor row (the session selected for keyboard actions) and the active
session row (the one currently attached in tmux) use `COLOR_HL` — white text on
dark grey background. When the cursor sits on the active session, there is no
visual difference between "this is where I am in tmux" and "this is where my
keyboard actions will land." Moving the cursor off the active session and back
requires squinting to see which highlight changed.

## Request
Give the cursor and the active session distinct visual treatments. The active
session should remain `COLOR_HL`. The cursor should use a secondary style —
bold text with no background color change, or a left gutter marker character —
so both states can be active simultaneously on different rows without confusion.

## Acceptance criteria
- [ ] The active (attached) session row is visually distinct from all non-active rows
- [ ] The cursor row is visually distinct from all non-cursor rows
- [ ] When the cursor is on the active session, both indicators are visible simultaneously
- [ ] The change does not require additional screen columns
