# Mouse Selection Does Not Work

## Status
Fixed.

## Problem
Selecting items in the sidebar with the mouse does not work reliably.

## Expected Behavior
Clicking a session row should switch to that session, and clicking sidebar controls should trigger the matching action.

## Notes
- Reproduce by clicking session rows and action bar controls in the sidebar.
- Check tmux mouse mode, curses mouse event handling, and click coordinate boundaries.
- Current mouse handling only accepts `BUTTON1_PRESSED`, so other terminals/event modes may be ignored.

## Resolution
Mouse routing now accepts primary press, release, and clicked events with a short debounce, and the action bar hit boxes are explicit so row selection and controls are not mixed together.
