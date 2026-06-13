# Distinct visual indicator for stale sessions

## Status
Implemented.

## Problem
Sessions with no tmux window activity for more than 15 minutes are classified as `activity_state = "stale"` in `tmux_client.py:257`, but the only visual difference from an idle session is the word "stale" appended to the dimmed secondary metadata line. The status dot color and session name color are identical to an idle session.

## Request
Give stale sessions a distinct visual treatment so users can identify abandoned sessions without reading the metadata line.

## Acceptance criteria
- The status dot for stale sessions renders in `COLOR_DANGER` or a dedicated amber/yellow color rather than `COLOR_DIM`.
- Alternatively (or additionally), the `○` idle dot is replaced with a distinct icon such as `◌` or `⊘` for stale sessions.
- The session name and badge remain unaffected; only the dot changes.
- The stale threshold (currently 900 seconds) is not changed by this feature; it is surfaced from `_session_activity_context` in `tmux_client.py:241`.
- Sessions that are marked sleeping are not also shown as stale even if their activity timestamp qualifies.

## Resolution
Stale rows now use a distinct status glyph and warning color unless the session is marked sleeping.
