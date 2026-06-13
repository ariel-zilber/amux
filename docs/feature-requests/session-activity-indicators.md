# Session activity indicators

## Problem
The session list shows attached/current state, but it does not show which sessions recently produced output or are likely waiting for input.

## Request
Track lightweight activity signals per tmux pane and show them in the existing row/status model.

## Acceptance criteria
- Track last pane output time per session.
- Distinguish idle, recently active, and stale sessions.
- Keep the row compact; use icon/color changes rather than new panels.
- Avoid expensive polling on every render.
- Activity state should clear or update when switching sessions.
