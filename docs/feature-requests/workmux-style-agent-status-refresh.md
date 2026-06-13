# Workmux-style agent status refresh

## Problem
AMUX currently infers agent type from tmux windows and process args, but it does not track richer agent state such as working, waiting, done, interrupted, elapsed time, or task description.

## Request
Add a lightweight status model that can refresh agent state without changing the current sidebar UI shape.

## Workmux reference
Workmux tracks agent status icons, elapsed time, task description, and interrupted agents, then exposes that in its sidebar.

Source: https://github.com/raine/workmux and https://workmux.raine.dev/guide/sidebar/

## Acceptance criteria
- Existing sidebar layout remains compact.
- Each session can expose status metadata internally: `working`, `waiting`, `done`, `interrupted`, or `unknown`.
- Current status pill and session rows can optionally use the richer state without adding a new screen.
- Status refresh should not require expensive `ps` scanning on every render.
