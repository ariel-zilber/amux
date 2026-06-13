# Sleeping sessions should dim the entire row

## Status
Implemented.

## Problem
When a session is marked sleeping, the only visual change is that the session name loses its bold attribute (`name_attr = curses.A_NORMAL` in `renderer.py:276`) and the secondary metadata line shows the word "sleep". The foreground color of the name and the dot icon remain unchanged. In practice, sleeping sessions look almost identical to active ones at a glance.

## Request
Apply `COLOR_DIM` to the entire row (name, icon, and metadata) for sleeping sessions, making them clearly visually quieter than normal sessions.

## Acceptance criteria
- Sleeping session rows render name and dot in `COLOR_DIM`, not the default foreground color.
- The AI badge pill retains its agent color (so session type is still identifiable) but renders without bold.
- The current-session row highlight (`COLOR_HL`) is not applied to sleeping sessions even if they happen to be the current session.
- Non-sleeping sessions are unaffected.

## Resolution
Sleeping rows now use dim styling for the status dot, session name, and metadata while keeping the agent badge identifiable. Sleeping rows do not receive the current-row highlight.
