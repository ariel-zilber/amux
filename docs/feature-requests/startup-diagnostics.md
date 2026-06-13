# Startup diagnostics

## Problem
When AMUX fails at startup, the user sees a broken or empty sidebar but not the exact missing dependency or tmux state problem.

## Request
Add a diagnostics check that validates tmux, Python, agent CLIs, permissions, sidebar pane state, and required directories.

## Acceptance criteria
- Add a `bin/amux doctor` or equivalent diagnostic command.
- Surface actionable messages for missing `tmux`, `claude`, `codex`, `gemini`, `devin`, or `opencode`.
- Detect common tmux hook/sidebar issues and suggest the command to repair them.
- Never mutate user state unless explicitly asked.
- Include the current tmux socket and current project path in the report.
