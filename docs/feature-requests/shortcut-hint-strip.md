# Shortcut hint strip below the action bar

## Problem
The action bar shows the current session type, FILTER, and QUIT, but gives no visual reminder of available keyboard shortcuts. New users and occasional users must discover shortcuts through trial and error or opening the command palette. There is no "muscle memory anchor" visible in the sidebar at all times.

## Request
Add a single dim hint line between the action bar and the divider showing the most-used shortcut keys.

## Acceptance criteria
- A dim, non-interactive hint row appears between the action bar (row 2) and the session list divider (row 3), e.g.:  
  `n new  l load  p palette  q quit`
- The hint adapts to sidebar width: shorter hint text on narrower sidebars, hiding individual items rather than wrapping.
- The hint can be disabled via a setting in `.amux/config.json` for users who prefer the extra row.
- Adding this row shifts `SESSION_LIST_START_ROW` and the `ACTION_BAR_ROW` constant by one; all downstream layout constants and mouse hit zones update accordingly.
