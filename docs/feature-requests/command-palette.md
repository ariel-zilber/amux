# Command palette

## Problem
Daily actions are spread across single-key shortcuts and nested flows. As AMUX grows, remembering every key becomes harder.

## Request
Add a fuzzy command palette for common actions without changing the main sidebar layout.

## Acceptance criteria
- Open with a single key such as `p`.
- Fuzzy-search actions like new session, load session, rename, kill, clone, switch, cleanup, and diagnostics.
- Show each action's shortcut when one exists.
- Running a command should reuse the existing flows and validation logic.
- Palette should be keyboard-first and work in narrow sidebars.
