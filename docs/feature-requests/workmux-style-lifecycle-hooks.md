# Workmux-style lifecycle hooks

## Problem
AMUX does not have lifecycle hooks for session creation, resume, clone, or cleanup. Users must manually run setup commands after creating a session.

## Request
Add optional lifecycle hooks that run at safe session events without changing the TUI.

## Workmux reference
Workmux has lifecycle hooks such as `post_create`, `pre_merge`, and `pre_remove`, with environment variables describing the active worktree.

Source: https://github.com/raine/workmux

## Acceptance criteria
- Support at least `post_create`, `post_resume`, and `pre_kill`.
- Hooks run from the project pane path.
- Hooks receive environment variables such as session name, agent id, project path, and tmux session id.
- Hook failure is visible as an AMUX error and should not kill tmux.
