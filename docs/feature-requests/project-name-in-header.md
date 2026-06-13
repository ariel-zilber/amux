# Show current project name in the header

## Status
Shipped on 2026-06-13.

The header now receives the current project path from the render loop, shows only the basename, preserves the original `AMUX SESSIONS` fallback, and truncates overlong titles with an ellipsis.

## Problem
The header always reads `AMUX SESSIONS` regardless of which project the sidebar is attached to. When working across multiple projects in different tmux windows, it is easy to lose track of which project's sidebar is currently showing.

## Request
Display the current project's directory name alongside the `AMUX` title in the header bar.

## Acceptance criteria
- When a project path is detected (via `_project_pane_path()`), the header shows e.g. `AMUX · my-project` or `AMUX  [my-project]`.
- Only the final path component (basename) is shown, not the full path.
- When no project path is detected, the header falls back to the current `AMUX SESSIONS` text unchanged.
- The project name is truncated with `…` if the header would exceed the sidebar width.
- The project name updates on each refresh cycle so it reflects a path change if the user navigates to a different directory.
