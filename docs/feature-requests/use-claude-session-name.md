# Use Agent Session Name

## Status
Fixed.

## Request
When opening an agent session, the amux session name should match the agent session name that gets opened.

## Expected Behavior
When an agent CLI supports explicit session naming, amux should pass the tmux session name into that CLI without breaking normal startup or resume flows.

## Notes
- Check the Claude creation path in `scripts/tui/tmux_client.py`.
- Decide whether the name should be supplied before launch, detected after Claude starts, or synced from Claude metadata if available.

## Resolution
Agent CLIs are launched with the tmux session name only when the installed CLI supports it. Claude receives `-n <tmux-session-name>`. OpenCode keeps the existing positional-name convention. Codex, Devin, and Gemini do not receive `-n` because their installed CLIs do not support it and passing that flag breaks normal startup/resume behavior.
