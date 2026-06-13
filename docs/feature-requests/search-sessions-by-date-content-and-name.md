# Search Sessions By Date, Content, And Name

## Status
Implemented.

## Request
The load-session search bar should allow filtering by date. It should also use fuzzy search logic over session content, session name, title, id, and update date.

## Expected Behavior
Users should be able to search old sessions by name, description, saved conversation content, date text, or explicit date filters such as `date:2026-06-12`, `after:2026-06-01`, and `before:2026-06-30`.

## Resolution
The Claude load picker now indexes saved session names, titles, descriptions, ids, update dates, and extracted message content. The search panel follows the `claude-history` list-mode pattern: typing filters immediately, results show a preview line, `Esc` clears a non-empty search before backing out, `Ctrl-R` resumes, and `Ctrl-F` clones. The search bar supports RapidFuzz-backed fuzzy token matching plus date filters with `date:`, `on:`, `after:`, `from:`, `since:`, `before:`, `to:`, and `until:`.
