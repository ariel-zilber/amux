# Named Session Groups

## Status
Planned — not yet implemented.

## Overview

Replace the flat session list with a grouped list where sessions are organised
into named, collapsible, reorderable sections. Groups are user-defined and
persist across restarts. They let you express your own mental model of the work
directly in the sidebar — priority, domain, lifecycle stage — without forcing
any particular taxonomy.

---

## Problem

With more than 6–8 sessions the flat list becomes a wall of names. You scan
every row to find what you want. Nothing in the list conveys priority, phase, or
relationship. Sessions that are parked or experimental compete visually with the
one session you actually care about right now.

---

## Goals

- Let the sidebar reflect how you think about your work, not just what tmux knows
- Make it trivial to focus on one cluster of sessions and visually suppress others
- Add zero overhead when you only have a few sessions
- Compose cleanly with existing features: search, filter, cursor, scroll, actions

---

## Data Model

### Storage

Two locations, separated by scope:

| File | Purpose |
|---|---|
| `~/.config/amux/groups.json` | Global defaults — groups template for new projects |
| `<project-root>/.amux/groups.json` | Per-project groups and session assignments |

Project file takes precedence. If the project file is missing, defaults from the
global file are copied in on first session creation.

### Schema

```json
{
  "version": 1,
  "groups": [
    {
      "id":        "focus",
      "name":      "FOCUS",
      "collapsed": false,
      "color":     1,
      "max":       2
    },
    {
      "id":        "in-progress",
      "name":      "IN PROGRESS",
      "collapsed": false,
      "color":     2,
      "max":       null
    },
    {
      "id":        "parked",
      "name":      "PARKED",
      "collapsed": true,
      "color":     4,
      "max":       null
    },
    {
      "id":        "experiments",
      "name":      "EXPERIMENTS",
      "collapsed": false,
      "color":     6,
      "max":       null
    }
  ],
  "order": ["focus", "in-progress", "parked", "experiments"],
  "assignments": {
    "auth-refactor":  "focus",
    "feat-payment":   "in-progress",
    "test-gen":       "in-progress",
    "spike-graphql":  "parked"
  },
  "session_order": {
    "in-progress": ["feat-payment", "test-gen"]
  }
}
```

#### Field notes

- `id` — stable internal key. Never changes even if `name` is renamed.
  `assignments` values reference `id`, not `name`.
- `collapsed` — persisted per group. Survives restart.
- `color` — integer matching an existing `COLOR_*` constant from `config.py`.
  `null` falls back to `COLOR_DIM`.
- `max` — soft cap. When a group exceeds `max`, amux shows a warning glyph on
  the header but does not block the assignment. `null` = unlimited.
- `order` — defines the top-to-bottom sequence of groups in the sidebar.
- `assignments` — maps session name → group id. Sessions not present here
  are UNGROUPED.
- `session_order` — optional per-group manual ordering. Sessions listed here
  appear in that order; unlisted sessions follow in last-active order.

### Default groups (global template)

```json
{
  "groups": [
    { "id": "focus",       "name": "FOCUS",       "collapsed": false, "color": 1, "max": 2  },
    { "id": "in-progress", "name": "IN PROGRESS",  "collapsed": false, "color": 2, "max": null },
    { "id": "parked",      "name": "PARKED",       "collapsed": true,  "color": 4, "max": null },
    { "id": "experiments", "name": "EXPERIMENTS",  "collapsed": false, "color": 6, "max": null }
  ],
  "order": ["focus", "in-progress", "parked", "experiments"],
  "assignments": {},
  "session_order": {}
}
```

---

## Visual Design

### Group header row

```
── FOCUS ──────────────────── 1 ▾
```

- `──` fill characters extend to `width - len(name) - len(count) - 4`
- Count shows total sessions in group (not just visible)
- `▾` = expanded, `▸` = collapsed
- Header row uses the group's assigned color pair, dimmed (not bold)
- Headers are exactly 1 row tall — no exceptions

When group has a `max` and is over it:
```
── FOCUS ──────────────── 3/2 ▾ !
```
The `!` appears in `COLOR_DANGER` as a soft warning.

### Full sidebar — all states shown

```
amux                        claude
──────────────────────────────────
↕ ✦ claude     ⇄ ×
──────────────────────────────────
── FOCUS ──────────────── 1 ▾ ───
▶ ● ✦ auth-refactor          ⇄ ×
── IN PROGRESS ──────────── 2 ▾ ─
  ○ ✦ feat-payment            ⇄ ×
  ○ ⎔ test-gen                ⇄ ×
── PARKED ──────────────── 3 ▸ ──   ← collapsed, sessions hidden
── EXPERIMENTS ─────────── 0 ▾ ──   ← empty, still shown
── UNGROUPED ──────────────────────
  ○ ✦ misc-work               ⇄ ×
  assign? [G]                         ← nudge after 24h
──────────────────────────────────
  3-9/14    filter: claude
```

### Collapsed group

```
── PARKED ──────────────── 3 ▸ ──
```
Sessions under it are hidden. Header remains. Count still shows.

### Search active — `/auth`

Groups auto-collapse when they have zero matches. Count becomes `matching/total`.

```
── FOCUS ────────────── 1/1 ▾ ───
▶ ● ✦ auth-refactor          ⇄ ×
── IN PROGRESS ─────────── 0/2 ──   ← auto-collapsed
── PARKED ──────────────── 0/3 ──   ← auto-collapsed
── EXPERIMENTS ─────────── 0/0 ──
```

### Group picker (assign session)

Appears at the bottom of the sidebar, replacing the error bar:

```
  move "feat-payment" to:
  ● FOCUS        (1/2)
  ▶ IN PROGRESS  (2)      ← current group highlighted
    PARKED       (3)
    EXPERIMENTS  (0)
  ──────────────
  + new group             ← last option always
```

Arrow keys navigate. Enter assigns. Esc cancels. Any letter jumps to a group
whose name starts with that letter.

### Group management menu (Ctrl+G)

Appears as an overlay panel, not inline:

```
  ┌─ IN PROGRESS ───────────────┐
  │  R  rename                  │
  │  ↑  move group up           │
  │  ↓  move group down         │
  │  Space  collapse / expand   │
  │  N  new session here        │
  │  Z  sleep all               │
  │  W  wake all                │
  │  K  kill all  (2 sessions)  │
  │  X  delete group            │
  │  Esc  cancel                │
  └─────────────────────────────┘
```

Kill all and delete group both require a secondary confirmation prompt.

### Rename group (inline)

```
── ▌IN PROGRESS▌ ──────── 2 ▾ ──
```
The group name becomes an editable field in-place. Backspace/type to edit.
Enter confirms. Esc cancels. Name length capped at 20 characters.

---

## Keyboard Reference

| Key | Context | Action |
|---|---|---|
| `G` | on a session | Open group picker — assign session to group |
| `Space` | anywhere | Collapse / expand the group the cursor session belongs to |
| `Ctrl+G` | anywhere | Open group management menu for current group |
| `Alt+↑` | on a session | Move session up within its group (manual order) |
| `Alt+↓` | on a session | Move session down within its group |
| `N` | anywhere | New session — auto-assigned to cursor's current group |
| `G` | on UNGROUPED header | Batch assign all ungrouped sessions at once |

All existing keys (arrows, Enter, `r`, `d`, `i`, `q`, `/`, Tab, etc.) are unchanged.
Groups are transparent to navigation — arrow keys skip headers entirely.

---

## Navigation Model

### Cursor behaviour

`cursor_index` continues to index only sessions in the flat display list.
Group headers occupy rows in the rendered output but are invisible to the
cursor. Navigation never lands on a header.

Pressing `↑` from the first session in a group jumps directly to the last
session of the preceding group (headers skipped). Pressing `↓` from the last
session in a group jumps to the first session of the next group.

### Tab / Shift+Tab

Cycles through sessions in render-list order across all groups. Groups are
transparent to Tab navigation.

### 1–9 number keys

Still jump to the Nth visible session in render-list order. Headers are not
counted. Behaviour is unchanged.

### g / G keys

`g` → first session of first non-empty group (or first ungrouped session if
all groups are empty).
`G` → last session of last non-empty group (or last ungrouped session).

---

## Render List Architecture

### Builder

`groups.py` exposes a single function:

```python
def build_render_list(
    groups: list[dict],
    order: list[str],
    assignments: dict[str, str],
    session_order: dict[str, list[str]],
    sessions: list[dict],
    search_query: str = "",
) -> list[RenderItem]:
    ...
```

Returns a flat list of `RenderItem` — either a header or a session:

```python
@dataclass
class RenderItem:
    kind:    Literal["header", "session"]
    # kind == "header"
    group:   dict | None = None          # None = UNGROUPED sentinel
    count:   int         = 0
    visible: int         = 0             # matches in current search
    # kind == "session"
    session: dict | None = None
    manual:  bool        = False         # has explicit position in session_order
```

### Ordering within a group

For each group, sessions are ordered:

1. Sessions listed in `session_order[group_id]` appear first, in that order.
2. Remaining sessions (not in `session_order`) appear after, sorted by
   last-active time descending (most recently used first).

### Collapsed groups

When `group["collapsed"] == True`, the builder emits the header item but no
session items for that group. The count on the header still reflects the total
(not just visible) sessions in the group.

### Search interaction

When `search_query` is non-empty, each session is matched against the query
(existing `_session_matches_search` logic). The builder:

- Sets `visible` on each header to the count of matching sessions in that group
- Emits only matching session items (collapsed or not)
- If `visible == 0`, the header is still emitted (so the user sees the group
  exists) but no sessions follow regardless of collapse state

### Ungrouped section

Sessions with no entry in `assignments` are collected into an UNGROUPED section
appended at the end of the render list. The UNGROUPED header is only emitted
when at least one ungrouped session exists.

---

## Renderer Changes (`renderer.py`)

### New function: `draw_group_header`

```python
def draw_group_header(
    stdscr,
    y: int,
    group: dict | None,      # None = UNGROUPED
    count: int,
    visible: int,
    width: int,
    search_active: bool,
) -> None:
```

Draws one row. Uses the group's color. Fills with `──` characters. Appends
`count` or `visible/count` and collapse arrow. UNGROUPED header uses `COLOR_DIM`
and no collapse arrow.

### Updated function: `draw_sessions`

Renamed conceptually to `draw_session_list`. Accepts the render list instead of
a flat sessions list:

```python
def draw_session_list(
    stdscr,
    render_list: list[RenderItem],
    width: int,
    height: int,
    scroll_offset: int,
    cursor_index: int | None,
) -> int:
```

Iterates the render list. For each item:
- `kind == "header"` → call `draw_group_header`, advance `y` by 1
- `kind == "session"` → call `_draw_session_row`, advance `y` by
  `session_row_height(session)`
- Stop when `y + next_item_height > height - 1`

### Updated function: `visible_session_indices`

Now operates on the render list. Returns `[(session_index_in_render_list, row_y)]`
for every session item that fits within the viewport. Header items are included
in `y` accounting but excluded from the returned pairs.

### Scroll indicator

`draw_scroll_indicator` counts only session items (not headers) when computing
`first/last/total`.

---

## App Changes (`app.py`)

### New state fields

```python
self.groups:        list[dict] = []
self.group_order:   list[str]  = []
self.assignments:   dict[str, str] = {}
self.session_order: dict[str, list[str]] = {}
```

Loaded at startup from `groups.json`. Saved on every mutation.

### New method: `_load_groups`

Loads `groups.json` from project root, falling back to global config, falling
back to built-in defaults. Creates the file if it does not exist.

### New method: `_save_groups`

Atomically writes `groups.json`. Called after every assignment change, collapse
toggle, group rename, group reorder, and session reorder.

### New method: `_assign_session_to_group`

```python
def _assign_session_to_group(self, session_name: str, group_id: str | None) -> None:
```

Updates `self.assignments`, removes the session from `self.session_order` of
the old group (if present), saves. Passing `None` removes the session from all
groups (moves to UNGROUPED).

### New method: `_group_picker_flow`

Opens the group picker UI at the bottom of the sidebar. Returns the selected
group id or `None` if cancelled.

### New method: `_group_management_flow`

Opens the group management overlay for the group containing the cursor session.
Dispatches to rename, reorder, sleep-all, wake-all, kill-all, delete.

### Updated method: `_display_sessions`

Unchanged in signature. Still returns a flat list of sessions matching the
current search. Groups are a rendering concern only — `_display_sessions` does
not know about groups.

### Updated method: `_build_render_list`

Calls `groups.build_render_list(...)` with current state. Called inside the
draw loop. Not cached — built fresh each draw cycle (fast: O(n) with small n).

### Updated: session creation

After a new session is created, auto-assign it to the group of the current
cursor session (if any). If cursor is in UNGROUPED, new session is also
UNGROUPED.

### Updated: session deletion

On session kill, remove the session name from `assignments` and from any
`session_order` list. Save immediately.

### Updated: session rename

On rename, update the key in `assignments` and any entry in `session_order`.
Save immediately.

### Updated key handler: `G` key

```python
elif ch == ord("G"):
    self._group_picker_flow(stdscr, width, height)
```

Replaces the current "go to last session" binding. `go to last` is still
reachable via the group management menu or the number keys.

> Note: the `G` (go-to-last) behaviour needs a new binding. Candidate: `End` key
> or `Ctrl+G` double-press. To be decided before implementation.

### Updated key handler: `Space`

```python
elif ch == ord(" "):
    self._toggle_current_group_collapsed()
```

`_toggle_current_group_collapsed` finds the group of the cursor session,
flips its `collapsed` boolean, saves.

### Updated key handler: `Ctrl+G`

```python
elif ch == 7:  # Ctrl+G
    self._group_management_flow(stdscr, width, height)
```

### Updated key handler: `Alt+↑` / `Alt+↓`

```python
elif ch == ALT_UP:
    self._move_session_within_group(-1)
elif ch == ALT_DOWN:
    self._move_session_within_group(1)
```

`_move_session_within_group` updates `session_order` for the current group.
If the session is not already in `session_order`, it is inserted at its current
position before being moved.

---

## New Module: `groups.py`

Owns all group logic. App and renderer both import from it.

```
scripts/tui/
  app.py
  renderer.py
  input.py
  config.py
  groups.py          ← new
  tmux.py
  ...
```

Public API:

```python
# Data
DEFAULT_GROUPS: list[dict]
UNGROUPED_SENTINEL: dict        # fake group object for UNGROUPED header

# I/O
def load_groups(project_root: str) -> dict:   ...
def save_groups(project_root: str, data: dict) -> None:  ...

# Render list
def build_render_list(...) -> list[RenderItem]:  ...

# Queries
def group_for_session(assignments: dict, session_name: str) -> str | None: ...
def sessions_in_group(assignments: dict, sessions: list[dict], group_id: str) -> list[dict]: ...
def ordered_sessions_in_group(...) -> list[dict]: ...

# Mutations (return updated data dicts, do not mutate in place)
def assign(assignments: dict, session_name: str, group_id: str | None) -> dict: ...
def rename_group(groups: list[dict], group_id: str, new_name: str) -> list[dict]: ...
def reorder_groups(order: list[str], group_id: str, delta: int) -> list[str]: ...
def move_session_in_group(session_order: dict, group_id: str, session_name: str, delta: int) -> dict: ...
def toggle_collapsed(groups: list[dict], group_id: str) -> list[dict]: ...
def delete_group(groups, order, assignments, group_id: str) -> tuple[list, list, dict]: ...
def add_group(groups: list[dict], order: list[str], name: str, color: int) -> tuple[list, list]: ...
```

All mutation functions are pure — they return new data structures. The app
calls them, gets the new state, saves, and replaces `self.groups` etc.

---

## UNGROUPED Nudge

Logic lives in `app.py`. On every refresh:

1. Count sessions with no assignment
2. If count > 0: record first-seen timestamp in memory (not persisted)
3. If `now - first_seen > 24h` and count > 0: set an info message
   `"N sessions ungrouped — press G to assign"`
4. Nudge clears when ungrouped count drops to 0

Nudge fires at most once per 24h period. Does not block any action.

---

## Integration With Existing Features

### Search (`/` key)

- `_display_sessions()` is unchanged — still returns flat filtered list
- `build_render_list` receives the search query and uses it to compute
  `visible` counts per group and decide which sessions to include
- Group headers with 0 visible sessions are still emitted (so layout is
  recognisable) but no session rows follow them
- The inline search bar draws below the grouped list as before

### Agent filter

- Agent filter operates on the flat session list before grouping
- `build_render_list` receives only the already-filtered sessions
- Groups with no sessions after filtering show `(0/N)` where N is the
  unfiltered count

### Scroll

- `scroll_offset` now counts render-list rows (both headers and sessions)
- `_ensure_cursor_visible` accounts for header rows when computing visibility
- Headers are never the "first visible" item — if scroll would show only a
  header, scroll one more row

### Cursor (`cursor_index`)

- Still indexes into the flat session portion of the render list
- `_set_cursor_by_name` and `_move_cursor` are unchanged in contract
- `_ensure_cursor_visible` uses the updated `visible_session_indices` that
  accounts for headers

### Session count in header bar

- Header shows total sessions regardless of groups: `amux (8)`
- A possible future enhancement: `amux (1+3+1+0+2)` for per-group breakdown,
  but this is out of scope for the initial implementation

### Keyboard help overlay (`?` key)

- Group-related shortcuts are added to the help table:
  `G: assign group`, `Space: collapse group`, `Ctrl+G: group menu`

---

## Edge Cases

| Situation | Behaviour |
|---|---|
| Session renamed | `assignments` and `session_order` keys updated immediately |
| Session killed | Removed from `assignments` and `session_order`. Group stays (possibly empty). |
| Group deleted | Member sessions move to UNGROUPED. Their `session_order` entries are removed. |
| Group file missing | Create from global defaults. All sessions land in UNGROUPED. |
| Group file corrupted | Log warning, fall back to defaults. Do not crash. |
| Two sessions same name | Impossible — tmux enforces unique names. |
| Session created outside amux | Appears in UNGROUPED on next refresh. |
| tmux-resurrect restores a session | Name may already be in `assignments` if user had it before. If so, it lands in the right group. If not, UNGROUPED. |
| All groups collapsed | Sidebar shows only headers. Sessions accessible by expanding with `Space`. |
| Max exceeded on FOCUS | Header shows `3/2 !` warning. Assignment still succeeds. |
| Reorder group to top when already at top | No-op, no error. |
| Delete last group | Allowed. All sessions go to UNGROUPED. `order` becomes empty list. |

---

## Acceptance Criteria

### Core

- [ ] Sessions can be assigned to groups via `G` key group picker
- [ ] Assignments persist in `.amux/groups.json` across restarts
- [ ] Group headers appear in the sidebar with name, count, collapse indicator
- [ ] `Space` collapses and expands a group; state persists
- [ ] Collapsed groups hide their sessions but show the count
- [ ] Session creation auto-assigns to cursor's current group
- [ ] Session deletion removes the assignment from groups.json
- [ ] Session rename updates the assignment key

### Groups management

- [ ] `Ctrl+G` opens group management menu
- [ ] Groups can be renamed inline; `id` is preserved
- [ ] Groups can be reordered (move up / move down)
- [ ] Groups can be deleted; sessions move to UNGROUPED
- [ ] New groups can be created from the group picker
- [ ] Sessions can be manually reordered within a group via `Alt+↑` / `Alt+↓`

### UNGROUPED

- [ ] Sessions with no assignment appear in UNGROUPED section at bottom
- [ ] UNGROUPED section is hidden when empty
- [ ] After 24h with ungrouped sessions, a nudge message appears
- [ ] `G` on UNGROUPED header opens batch assign picker

### Integration

- [ ] Search filters sessions within groups; group headers show `visible/total`
- [ ] Groups with 0 search matches auto-collapse but headers remain visible
- [ ] Agent filter composes with groups correctly
- [ ] Scroll accounts for header rows in offset calculation
- [ ] Cursor never lands on a group header
- [ ] Arrow navigation skips headers seamlessly
- [ ] Tab cycles through all sessions across all groups
- [ ] 1–9 number keys jump to Nth session in render-list order
- [ ] `g` goes to first session; `G` goes to last session

### Visual

- [ ] Group header uses group's assigned color
- [ ] Fill characters extend to full sidebar width
- [ ] `▾` / `▸` correctly reflect collapsed state
- [ ] FOCUS group with `max: 2` shows `!` warning when exceeded
- [ ] Empty groups show `(0)` and remain visible

---

## Implementation Phases

### Phase 1 — Foundation (data + render, no UX)

1. Create `groups.py` with `load_groups`, `save_groups`, `build_render_list`,
   and all pure mutation helpers
2. Update `renderer.py`: `draw_group_header`, update `draw_session_list` to
   accept render list, update `visible_session_indices`
3. Update `app.py`: add group state fields, `_load_groups`, `_save_groups`,
   `_build_render_list`, wire into draw loop
4. All existing sessions appear in UNGROUPED. Groups JSON created with
   defaults. Sidebar renders correctly.

**Milestone**: sidebar shows group headers and UNGROUPED section.
All existing features still work. No assignment UI yet.

### Phase 2 — Assignment

5. `_group_picker_flow` — picker UI at bottom of sidebar
6. `G` key handler on sessions — opens picker, saves assignment
7. Auto-assign on session creation (inherit cursor's group)
8. Update session kill and rename to maintain assignments
9. UNGROUPED nudge logic

**Milestone**: users can assign sessions to groups. Assignments persist.
UNGROUPED nudge fires after 24h.

### Phase 3 — Collapse and Navigation

10. `Space` key handler — `_toggle_current_group_collapsed`, save
11. Update `_ensure_cursor_visible` for header rows
12. Update scroll indicator for render-list
13. Verify all navigation (arrows, Tab, 1-9, g/G) works correctly with headers

**Milestone**: collapse/expand works. Navigation is seamless across groups.

### Phase 4 — Group Management

14. `_group_management_flow` — overlay panel, `Ctrl+G`
15. Rename inline
16. Reorder groups (↑/↓ in management menu)
17. Delete group (with confirmation)
18. Add group (from picker "+new group" option)
19. Kill all / sleep all / wake all in group
20. `Alt+↑` / `Alt+↓` session reordering within group

**Milestone**: full group management. Users can create, rename, reorder,
delete groups and manage sessions within them.

### Phase 5 — Polish

21. Search integration: `visible/total` counts, auto-collapse on 0 matches
22. Agent filter integration
23. FOCUS max warning (`!` on header)
24. Group management in keyboard help overlay
25. Global defaults file (`~/.config/amux/groups.json`)
26. Batch assign for UNGROUPED header

**Milestone**: feature-complete. All acceptance criteria pass.

---

## Future Extensions (out of scope)

- **Group color picker** — choose from palette in management menu
- **Group-level token spend** — aggregate cost badge per group header
- **Group export** — export all sessions in a group as a bundle
- **Group templates** — save a group structure as a named template,
  apply to a new project
- **Activity-based suggestions** — "auth-refactor idle 3 days → move to PARKED?"
- **Group RSS** — per-group last-active timestamp shown on header
