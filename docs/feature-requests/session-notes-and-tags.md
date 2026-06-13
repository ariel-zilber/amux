# Session notes and tags

## Problem
Tmux session names are short, so it is hard to remember why a session exists or what task it owns.

## Request
Allow each AMUX-managed session to have a short note and optional tags.

## Acceptance criteria
- Add/edit notes from the TUI without leaving tmux.
- Store notes in AMUX metadata, not in the tmux session name.
- Include notes and tags in search/filter results.
- Render notes only when there is room, preserving the compact sidebar.
- Notes survive tmux restart when resurrect metadata exists.
