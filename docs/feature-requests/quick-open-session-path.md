# Quick open session path

## Problem
When a session is tied to a project path, opening that path in an editor or shell takes extra manual steps.

## Request
Add quick actions for opening the selected session's path.

## Acceptance criteria
- Support copying the path, opening a shell in the path, and opening an editor command if configured.
- Preserve current tmux focus unless the user chooses to switch.
- Work for AMUX-created sessions and best-effort for existing tmux sessions.
- Provide clear errors when a path no longer exists.
- Do not hard-code a specific editor.
