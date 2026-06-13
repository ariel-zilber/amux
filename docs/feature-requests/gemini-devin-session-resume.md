# Gemini and Devin session resume

## Problem
The "Load session" flow (`l`) only supports Claude and Codex. Selecting Gemini or Devin shows an error: "load is not supported yet". Users who run Gemini or Devin sessions cannot resume them from the sidebar.

## Request
Add resume (and optionally clone) support for Gemini CLI and Devin CLI sessions.

## Acceptance criteria
- Selecting Gemini or Devin in the Load Session agent picker lists resumable sessions from the appropriate history directory.
- Each record shows at minimum: session name, date, and a short description or first prompt.
- Resuming a record creates a new tmux session that runs the correct resume command for that agent.
- If a given agent does not expose a `--resume` flag, the flow shows a clear "not supported" message rather than a generic error.
- Existing Claude and Codex resume flows are unaffected.
