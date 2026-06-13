# Agent Indicator Should Not Toggle

## Status
Fixed.

## Problem
There is a toggle next to the `NEW` action that changes the selected agent. That control should not be used for toggling.

## Expected Behavior
The UI element next to `NEW` should only show the currently selected agent. Agent selection should happen in the new-session flow, not from the action bar indicator.

## Notes
- Check the action bar behavior in `scripts/tui/app.py`.
- The mouse and keyboard routing currently cycle the selected agent outside the creation form.

## Resolution
The action bar pill is now display-only and reports the current session type, such as Claude, Devin, Codex, Gemini, OpenCode, or none. Agent selection only happens inside the new-session form.
