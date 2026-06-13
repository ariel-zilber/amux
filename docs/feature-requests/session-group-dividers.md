# Session group dividers for favorites, normal, and sleeping

## Problem
Sessions are sorted into three implicit groups — favorites (pinned above), normal, and sleeping (pushed below) — but there is no visual separator between them. When the list contains sessions from multiple groups the boundary is invisible: a sleeping session immediately follows a normal one with no indication.

## Request
Insert a thin labeled divider row between each group when more than one group is present.

## Acceptance criteria
- A dim separator line with a short label (e.g. `─── favorites ───`, `─── sleeping ───`) appears between groups.
- Dividers only appear when there is at least one session on each side of the boundary; no trailing divider at the end of the list.
- Divider rows are not clickable and do not count as session rows for mouse routing or number-key navigation.
- `session_row_height`, `session_index_at_row`, and `session_row_is_action_line` are updated to skip divider rows correctly.
- The divider renders within the available sidebar width and truncates gracefully on narrow terminals.
