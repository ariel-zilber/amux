# Workmux-style session navigation

## Problem
AMUX supports Tab to move to the next session, but it does not support previous, first/last, or numeric jump navigation.

## Request
Add keyboard navigation commands inspired by Workmux while keeping the sidebar layout unchanged.

## Workmux reference
Workmux sidebar supports next, previous, direct indexed jump, and mouse click navigation.

Source: https://workmux.raine.dev/guide/sidebar/

## Acceptance criteria
- Keep Tab as next session.
- Add previous-session navigation.
- Add first/last navigation if keys do not conflict with current flows.
- Optionally support numeric jump keys for visible sessions.
- Mouse selection behavior must remain stable.
