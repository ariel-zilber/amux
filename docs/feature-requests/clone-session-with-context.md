# Clone Session With Context

## Status
Implemented.

## Request
Clone an existing session with all of its context into a new session.

## Expected Behavior
From the load-session picker, a user should be able to select an old Claude session, clone its saved context under a new name, and open that clone as a new tmux session.

## Resolution
The Claude load picker supports `C` on a selected saved session. amux prompts for a clone name, writes a new Claude JSONL history file with a new session id, preserves the copied context, records the clone name, and opens the cloned context with `claude --resume <new-session-id>`.
