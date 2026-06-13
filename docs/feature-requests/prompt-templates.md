# Prompt templates

## Problem
Many new sessions start with repeated instructions such as bug-fix, review, test-writing, or refactor prompts.

## Request
Add reusable prompt templates that can be injected into newly started agent sessions.

## Acceptance criteria
- Templates can be project-local and global.
- New-session flow can choose a template without adding clutter to the default path.
- Templates support placeholders for session name, project path, branch, and agent id.
- If template injection fails, the tmux session remains usable.
- Templates should work across all supported agent CLIs where prompt injection is available.
