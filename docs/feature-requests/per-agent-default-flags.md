# Per-agent default flags

## Problem
Each agentic CLI has useful flags, but AMUX currently starts most agents with hard-coded minimal commands.

## Request
Allow per-agent default flags and launch templates.

## Acceptance criteria
- Support defaults for Claude, Codex, Gemini, Devin, and OpenCode.
- Preserve the current behavior when no defaults are configured.
- Session names should still be passed only where the target CLI supports it.
- Validate configured commands before launching a session.
- Redact secret-looking values in diagnostics.
