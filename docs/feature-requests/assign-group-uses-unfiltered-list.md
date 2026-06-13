# G key assigns group from unfiltered session list

## Status
Planned — not yet implemented.

## Problem
The `G` key (assign session to group) picks the target session from
`self.sessions` — the full unfiltered list — instead of
`self._display_sessions()`. When agent filters or tag filters are active, the
group picker shows sessions that are not currently visible in the sidebar. A
user can accidentally assign a hidden session to a group, which is confusing
because the change has no visible effect until the filter is cleared.

## Request
Use `self._display_sessions()` as the source list for the group picker, matching
the behavior of every other cursor-based action.

## Acceptance criteria
- [ ] `G` operates on `self._display_sessions()` not `self.sessions`
- [ ] With no filters active, behavior is identical to today
- [ ] With filters active, only currently visible sessions appear in the group picker
