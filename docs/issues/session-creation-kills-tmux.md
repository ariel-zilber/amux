# Session Creation Kills Tmux

## Status
Fixed.

## Problem
When creating a new session from the amux sidebar, tmux gets killed or exits unexpectedly.

## Expected Behavior
Creating a session should start the selected agent or shell in a new tmux session, then switch to it without terminating tmux.

## Notes
- Reproduce through the sidebar new-session flow.
- Check `scripts/tui/tmux_client.py` session creation and command failure handling.
- Check whether the spawned command exits immediately and causes tmux to close the new session.

## Resolution
Session creation now starts a tmux shell session first and sends the agent command into that pane. If the agent command exits or fails, the tmux session remains open and the TUI surfaces the tmux error instead of silently continuing.
