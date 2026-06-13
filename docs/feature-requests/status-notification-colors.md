# Distinct colors for status vs error notifications

## Status
Implemented.

## Problem
All messages shown at the bottom of the sidebar — including purely informational ones like "Project filter on", "Filter: agents Claude", and "Exported /path/to/file.md" — are rendered in `COLOR_DANGER` (red). Red implies an error state and is visually alarming for routine feedback.

## Request
Use a separate color for success/informational messages and keep red only for actual errors.

## Acceptance criteria
- Messages that confirm a successful action (filter toggled, note saved, export complete, cleanup finished) render in `COLOR_SUCCESS` (green) or `COLOR_PRIMARY` (purple).
- Error messages from failed tmux operations or validation continue to render in `COLOR_DANGER` (red).
- The `_set_error` helper is split into `_set_error` and `_set_info` (or a severity parameter is added) so callers can express intent.
- No change to the display position or timeout logic.

## Resolution
AMUX now tracks message severity and renders successful/status actions with the success color while keeping validation and tmux failures red.
