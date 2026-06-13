# Session list cursor navigation

## Status
Implemented.

## Problem
The only way to act on a non-current session is to switch to it first or use the mouse row-action icons. There is no keyboard cursor that moves independently of the active tmux session.

## Request
Add a navigable cursor to the session list so the user can highlight any row and run actions on it without switching to it first.

## Acceptance criteria
- Up/Down arrow keys move a visual highlight cursor through the session list.
- Enter on a highlighted row switches to that session.
- `r` (rename), `d` (kill), `i` (import), `e` (note), `t` (tags) operate on the cursor row, falling back to the current session when no cursor is active.
- The cursor resets to the current session row on each auto-refresh.
- Number keys 1–9 still jump directly to the nth session by position.

## Resolution
Up/Down now move an independent highlighted row. Enter switches to it, and row actions such as rename, kill, import, note, tags, favorite, sleeping, export, and open-path operate on the highlighted session when one is selected.
