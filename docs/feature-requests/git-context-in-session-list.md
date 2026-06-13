# Git context in session list

## Problem
The sidebar does not show which sessions have uncommitted changes, active branches, or pending work.

## Request
Show compact git context for sessions whose pane path is inside a git repository.

## Acceptance criteria
- Show branch name and dirty/clean status when available.
- Avoid blocking the UI on slow git commands.
- Cache git status and refresh in the background or at a safe interval.
- Keep the current row design compact.
- Git failures should degrade silently or show a short diagnostic, not crash the sidebar.
