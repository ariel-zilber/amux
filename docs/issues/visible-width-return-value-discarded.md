# _visible_width return value discarded in finally blocks

## Status
Open.

## Problem
In `app.py`, both `_load_session_flow` (line 227) and `_command_palette_flow` (line 823) call `self._visible_width(stdscr, width)` inside `finally` blocks, assigning the result to `width`. However, `width` is a local variable in each method, so the assignment has no effect on the caller's layout. The intent appears to be refreshing `curses.COLS` after the pane is restored, but the result is discarded.

## Expected Behavior
Either:
- The `finally` block calls `curses.update_lines_cols()` directly (which is the actual side effect being relied on), or
- The return value is used to trigger a redraw with the correct width.

## Notes
- `_visible_width` calls `curses.update_lines_cols()` as a side effect on line 104 of `app.py`. The return value is then unused in the `finally` blocks at lines 227 and 823.
- The safe fix is to replace `width = self._visible_width(stdscr, width)` with just `self._visible_width(stdscr, width)` to make the intent explicit, or restructure so the updated width is actually used.
