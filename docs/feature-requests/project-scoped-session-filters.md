# Project-scoped session filters

## Problem
The sidebar can become noisy when many tmux sessions exist across unrelated projects.

## Request
Add quick filters for current project, all projects, agent type, and active/idle state.

## Acceptance criteria
- Default view stays compatible with current behavior.
- Provide a quick keyboard toggle for current-project-only view.
- Filters should affect navigation, search, and mouse selection consistently.
- Show a compact indicator when a filter is active.
- Never hide the current session without a visible warning.
