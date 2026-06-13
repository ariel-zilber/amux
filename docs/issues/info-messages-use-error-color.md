# Informational messages use error (red) color

## Status
Fixed.

## Problem
Routine status messages such as "Project filter on", "Project filter off", "Filter: agents Claude", "Restored 3 sessions", and "Exported /path/to/file.md" are displayed using `COLOR_DANGER` (red). Red conventionally signals a problem, so these messages read as unexpected failures rather than confirmations.

## Expected Behavior
Successful actions and informational state changes should render in a neutral or positive color (green or purple). Only genuine errors — failed tmux commands, validation failures, unsupported operations — should appear in red.

## Notes
- The relevant call site is `draw_error` in `renderer.py:214` and all `_set_error(msg)` calls in `app.py` that are not actual errors.
- A minimal fix is to add `_set_info(msg)` alongside `_set_error(msg)` and pass a color parameter to `draw_error`.
- Alternatively, rename `draw_error` to `draw_status` and add a `color` parameter.

## Resolution
AMUX now has separate error and info message severity. Routine status messages use the success color, while actual errors remain red.
