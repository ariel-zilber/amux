# Action bar row is hardcoded to row 2

## Status
Open.

## Problem
The mouse handler in `app.py:896` checks `if my == 2` to detect clicks on the action bar. Row 2 is hardcoded and matches only the current fixed layout: row 0 is the header, row 1 is blank, row 2 is the action bar, row 3 is the divider, and row 4+ is the session list. If the header or spacing ever changes, this check silently breaks mouse routing for FILTER and QUIT without any error.

## Expected Behavior
The action bar row should be derived from a shared constant (e.g. `ACTION_BAR_ROW = 2`) defined in `renderer.py` alongside `SESSION_LIST_START_ROW = 4`, so that a single change keeps the layout and mouse routing consistent.

## Notes
- `SESSION_LIST_START_ROW = 4` already exists in `renderer.py:21`.
- Adding `ACTION_BAR_ROW = 2` and importing it in `app.py` is a small refactor that prevents future drift.
