# Auto retry per session

## Status
Implemented for Claude, Codex, Devin, and Gemini.

## Problem
Agent CLIs can stop on transient failures or rate limits and require the user to return later. AMUX users running multiple agent sessions need to choose which sessions should auto-retry without enabling it globally for every pane.

## Request
Add a small per-session control for retry behavior. Claude uses an AMUX-managed tmux pane monitor, with `claude-auto-retry` retained only as an optional fallback. Codex, Devin, and Gemini use an AMUX-managed retry wrapper for restarted or resurrected sessions.

## Expected Behavior
- `R` toggles auto-retry for highlighted Claude, Codex, Devin, or Gemini sessions.
- The row shows `↻` for retry-capable sessions.
- Unsupported sessions show a clear supported-agent error.
- The flag is stored in AMUX session metadata.
- Saved Claude commands are rewritten to launch through `claude` when enabled.
- Saved Codex, Devin, and Gemini commands are wrapped in a retry loop when enabled and restored when disabled.
- When possible, AMUX starts its built-in monitor immediately for the selected running Claude pane.
- Disabling the flag stops a monitor process that AMUX started for that session.

## Notes
- The Claude monitor watches the pane for rate-limit text, waits for the reset window, verifies Claude is still foreground, and sends `continue`.
- If AMUX cannot find the Claude process, the flag is still saved and the session should be restarted/resumed to activate retry behavior.
