# Stale sessions not visually dimmed

## Status
Planned — not yet implemented.

## Problem
The `⊙` stale icon was added to `ICONS` but stale sessions render with the same
brightness as idle sessions. The icon alone is easy to miss. Stale sessions
represent work that has gone quiet and should recede visually — the same way
sleeping sessions dim — so active sessions stand out by contrast.

## Request
Render stale session rows in `COLOR_DIM`, matching the treatment already applied
to sleeping sessions. The `⊙` icon remains; the entire row text lightens.

## Acceptance criteria
- [ ] Session rows where `status == "stale"` render in `COLOR_DIM`
- [ ] The `⊙` icon is still visible within the dimmed row
- [ ] Non-stale sessions are unaffected
- [ ] Stale + sleeping sessions render consistently (both dimmed)
