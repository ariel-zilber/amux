# Session duration display

## Problem
The sidebar shows whether a session is active, idle, or stale, but not how long it has been running. It is difficult to tell whether a session started minutes or days ago without reading the session name or switching to it.

## Request
Show a compact uptime or "started X ago" label on each session row.

## Acceptance criteria
- Each session row displays a human-readable duration since the session was created (e.g. `2h`, `3d`, `just now`).
- The duration updates automatically on each refresh cycle.
- The label is shown in the dimmed secondary metadata line alongside git branch, note, and tags, so the primary row (name + badge) is unaffected.
- No extra tmux calls are required: the session creation time is available from existing tmux format strings or AMUX metadata.
