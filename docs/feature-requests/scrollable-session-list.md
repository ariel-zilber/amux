# Scrollable session list

## Status
Implemented.

## Problem
When there are more sessions than fit in the sidebar, the list is silently truncated. Sessions below the visible area are inaccessible without switching to them from outside the TUI.

## Request
Add scroll support and a visible overflow indicator to the main session list.

## Acceptance criteria
- Pressing Up/Down arrows scrolls the session list when a virtual cursor is at the top or bottom.
- Mouse wheel, PageUp/PageDown, Home, and End work for long session lists.
- A scroll position indicator (e.g. `▲`/`▼` glyph or `3/12` counter) appears near the bottom when the list overflows.
- The currently active session is always scrolled into view on refresh.
- Behavior is unchanged when all sessions fit on screen.
- Works correctly with variable-height session rows (rows with tags take more lines).

## Resolution
The main session list now maintains a scroll offset, keeps the highlighted session visible, and shows a compact `first-last/total` overflow indicator when the list is clipped. It supports Up/Down, PageUp/PageDown, Home/End, and mouse wheel scrolling. The command palette also accepts mouse wheel paging.
