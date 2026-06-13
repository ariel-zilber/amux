# Favorites and sleeping sessions

## Problem
Important sessions and low-priority sessions look the same. This makes noisy workdays harder to scan.

## Request
Add two lightweight states: favorite and sleeping.

## Acceptance criteria
- Favorite sessions sort above normal sessions.
- Sleeping sessions sort below normal sessions and render dimmed.
- Toggle these states with keyboard shortcuts.
- States are persisted in AMUX metadata.
- The main UI layout remains unchanged.
