# Compact single-line session rows

## Status
Implemented.

## Problem
`session_row_height` in `renderer.py:172` always returns at least 2 (`1 + max(1, ...)`), so every session occupies a minimum of two terminal rows even when it has no tags, no note, and no git branch. With ten sessions the list consumes 20+ rows before any metadata is even shown. On a typical 24-row terminal with a header and action bar, this limits the visible session count to roughly eight.

## Request
Sessions with no secondary metadata (no tags, no note, no git branch, no flags) should render in a single row. Sessions that do have metadata keep the current two-row format.

## Acceptance criteria
- A session with no tags, no note, no git branch, and no favorite/sleeping/stale state renders in one row.
- A session gains a second row the moment any secondary metadata is present.
- Mouse hit zones and `session_index_at_row` / `session_row_is_action_line` correctly account for the variable height already in place.
- Optionally expose a global compact-mode setting in `.amux/config.json` that forces single-row display for all sessions regardless of metadata.

## Resolution
Plain sessions now render as a single row. Sessions with tags, notes, git metadata, favorite/sleeping state, or stale state render only the extra detail lines they need.
