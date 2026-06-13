# Replace ASCII import icon with a Unicode glyph

## Status
Implemented.

## Problem
`ICONS["import"]` in `config.py:25` is set to the plain ASCII character `"I"`. Every other icon in the set uses a Unicode glyph: `●`, `○`, `×`, `✦`, `⎔`, `⬢`, `◈`, `✧`, `◌`, `·`. The ASCII `I` looks out of place, is hard to distinguish from the session name at narrow widths, and does not communicate "import" or "convert" visually.

## Request
Replace `"I"` with a Unicode glyph that better represents the import/convert action.

## Acceptance criteria
- `ICONS["import"]` uses a single-width Unicode character (important: multi-width glyphs break column math).
- Candidate glyphs: `↺` (cycle), `⇄` (exchange), `⤵` (import-down), `⟳` (refresh-loop). Final choice confirmed against common terminal fonts.
- The import hit zone bounds in `session_row_action_bounds` (`renderer.py:205`) account for the new glyph width (still 1 column assumed).
- Renderer tests that assert on the import icon character are updated.

## Resolution
The row action now uses `⇄` to represent switching/converting agent history instead of the ASCII `I`.
