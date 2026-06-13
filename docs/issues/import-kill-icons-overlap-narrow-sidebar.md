# Import and kill icons overlap on narrow sidebars

## Status
Fixed.

## Problem
`session_row_action_bounds` in `renderer.py:205` places the import icon at `width - 6` and the kill icon at `width - 3`. On a sidebar that is narrower than 7 columns (which can happen during pane resizing or on very small terminal splits), `import_start >= kill_start` and the import zone is set to `None` but the kill icon still renders, potentially at column 0. On slightly wider but still narrow sidebars (e.g. width 8–12), both icons render but overlap the session name.

## Expected Behavior
- When the sidebar is too narrow to show both icons without overlapping the session name, hide the import icon first.
- When even the kill icon would overlap the session name, hide it too.
- No icons should render at negative or zero column positions.

## Notes
- The condition `if import_start < kill_start else None` in `renderer.py:209` handles the zero-width case but not the overlap-with-name case.
- A safe threshold: suppress icons when `width < 10`.

## Resolution
Session row action bounds now require enough room for the visible session name before rendering action icons. The import icon hides before the kill icon on narrow sidebars.
