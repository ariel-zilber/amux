# Session count in header

## Problem
There is no at-a-glance count of how many sessions are open (or currently filtered). When filters are active, it is unclear how many sessions are shown vs total.

## Request
Show a session count in the header bar.

## Acceptance criteria
- The header displays the number of currently visible sessions, e.g. `AMUX  8 sessions`.
- When a project filter or agent filter is active, the count reflects the filtered set, e.g. `AMUX  3/8 sessions`.
- The header remains readable at narrow widths; the count is omitted rather than wrapping if space is insufficient.
- No other changes to the header layout.
