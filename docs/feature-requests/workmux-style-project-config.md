# Workmux-style project configuration

## Problem
AMUX behavior is currently hard-coded in Python and shell scripts. Users cannot set project defaults for agent, sidebar width, pane layout, hooks, or session naming.

## Request
Add a small project configuration file while keeping the current TUI as the primary interface.

## Workmux reference
Workmux uses global and project configuration, with project settings overriding global defaults.

Source: https://github.com/raine/workmux

## Acceptance criteria
- Support a project-level config file such as `.amux.yaml`.
- Optionally support a global config under the user config directory.
- Project config can set defaults, but every existing UI flow works without config.
- Config loading errors should be shown in the sidebar instead of crashing startup.
