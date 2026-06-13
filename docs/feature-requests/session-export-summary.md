# Session export summary

## Problem
After work is done, it is hard to hand off what happened in a session or create a concise summary for a PR.

## Request
Add a session summary/export action.

## Acceptance criteria
- Export selected session metadata, name, agent id, timestamps, and optional notes.
- Include a concise summary source when available from the agent session history.
- Save output as Markdown under a predictable local path.
- Support copying or opening the summary from the TUI later.
- Do not include secrets or raw full transcripts by default.
