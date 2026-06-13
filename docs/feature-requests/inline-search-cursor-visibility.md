# Text cursor not shown during inline search

## Status
Planned — not yet implemented.

## Problem
When inline search is activated (`/`), `curs_set(1)` is never called. The
blinking text cursor remains hidden even though the search field is accepting
keyboard input. The user has no visual anchor showing where the cursor is within
the query string — especially noticeable when the query is long enough to scroll
or when using left/right arrows to edit mid-string.

## Request
Call `curs_set(1)` when search activates and `curs_set(0)` when it deactivates,
and position the cursor at the correct column within the search field each draw.

## Acceptance criteria
- [ ] A blinking text cursor appears in the search field immediately on `/`
- [ ] The cursor tracks the insertion point when using left/right arrow keys
- [ ] `curs_set(0)` is called when search exits (Esc or Enter)
- [ ] The cursor does not appear outside the search field row
