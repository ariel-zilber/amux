# Keyboard help overlay

## Status
Implemented.

## Problem
There is no in-app reference for keyboard shortcuts. New users and occasional users must remember shortcuts or open source code to look them up. The command palette (`p`) partially helps but requires knowing it exists.

## Request
Add a `?` key that opens a compact shortcut reference overlay.

## Acceptance criteria
- Pressing `?` opens a full-screen or overlay panel listing all keyboard shortcuts and their descriptions, grouped by category (navigation, session actions, filters, etc.).
- The overlay is read-only: any key closes it and returns to the main sidebar.
- Content is derived from `_command_actions()` so it stays in sync with the actual command list automatically.
- Works at any sidebar width; wraps or scrolls if needed on narrow terminals.

## Resolution
Pressing `?` opens a compact read-only keyboard help panel derived from `_command_actions()`. The command palette also exposes the same help action.
