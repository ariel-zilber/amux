# Header shows no context when project filter is active

## Status
Planned — not yet implemented.

## Problem
The header always reads `AMUX SESSIONS` (or `AMUX ⚡` in privileged mode).
When the project filter is toggled on with `f`, the only indication is a
transient bottom-bar message that disappears after two seconds. There is no
persistent signal that the list is scoped to the current project — a user
returning to the sidebar after a context switch has no way to tell whether they
are seeing all sessions or a filtered subset.

## Request
When the project filter is active, replace the header title with
`AMUX · {project_name}` where `project_name` is the basename of the current
project path. This is a passive, always-visible indicator that costs no extra
screen rows.

Rules:
- Project name is truncated with `…` if the header width is too narrow
- In privileged mode with project filter active: `AMUX ⚡ · {project_name}`
- When filter is off, header returns to `AMUX SESSIONS` / `AMUX ⚡` as normal

## Acceptance criteria
- [ ] Header shows `AMUX · {basename}` when project filter is on
- [ ] Header returns to `AMUX SESSIONS` when project filter is off
- [ ] Long project names are truncated gracefully — header never overflows its row
- [ ] Privileged mode badge composes correctly with the project name suffix
- [ ] `draw_header()` accepts a `project_name: str | None` parameter
