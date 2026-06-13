# Workmux-style session resurrect

## Problem
After tmux exits or panes are closed, AMUX has no way to reconstruct previously managed sessions.

## Request
Add a resurrect command/flow that can restore AMUX-managed tmux sessions from lightweight metadata.

## Workmux reference
Workmux includes a `resurrect` command to restore worktree windows after a crash.

Source: https://github.com/raine/workmux

## Acceptance criteria
- Persist enough metadata for AMUX-created sessions: name, agent id, project path, created/resumed source id, and command.
- Provide a non-invasive restore path that does not alter the current sidebar UI.
- Existing tmux sessions should not be duplicated.
- Restore failures should be shown as actionable errors.
