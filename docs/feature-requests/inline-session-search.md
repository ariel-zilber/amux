# Inline session search in the main list

## Status
Implemented.

## Problem
Finding a specific session in a long list requires scanning visually or remembering its position number. The agent filter and project filter narrow the list by type, but not by name or content.

## Request
Add a `/` key that opens an inline search bar directly in the session list without leaving the sidebar.

## Acceptance criteria
- Pressing `/` opens a search bar at the bottom of the sidebar.
- Typing filters the session list in real time using fuzzy matching on session name, agent type, tags, git branch, and note.
- Up/Down and Enter work as in the main list: navigate and switch.
- Escape clears the search and restores the full list.
- The search bar is visually distinct from the error notification area.
- The filter is not persisted; it clears on next refresh or when Escape is pressed.

## Resolution
Pressing `/` opens a transient inline search bar. Typing filters visible sessions by name, agent type, tags, git branch, project path, and note with lightweight fuzzy matching. Up/Down moves through matches, Enter switches to the highlighted match, and Esc clears the search.
