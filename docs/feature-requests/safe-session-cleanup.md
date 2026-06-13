# Safe session cleanup

## Problem
Old, dead, or duplicate sessions accumulate and make the sidebar harder to use.

## Request
Add a safe cleanup flow for AMUX-managed sessions.

## Acceptance criteria
- Detect sessions with exited agent processes, no recent pane activity, or duplicate names.
- Preview cleanup candidates before killing anything.
- Never kill the current session.
- Require confirmation for each destructive batch.
- Support dry-run output from a CLI command.
