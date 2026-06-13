# Workmux-style configurable pane layouts

## Problem
AMUX creates one tmux session with one shell/agent pane. There is no way to start common companion panes such as dev server, tests, logs, or a second agent.

## Request
Add optional pane-layout configuration for newly created sessions while preserving the current new-session UI.

## Workmux reference
Workmux supports configured panes with command, focus, zoom, split direction, absolute size, and percentage size.

Source: https://github.com/raine/workmux

## Acceptance criteria
- Default behavior remains exactly one agent pane unless config exists.
- Config can define extra panes and commands per agent/session type.
- Layout failures should leave the main agent session usable.
- The new-session form does not grow new controls for this feature.
