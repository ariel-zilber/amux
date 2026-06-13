# Command Palette Autocomplete — Query Statistics Learning

## Status
Planned — not yet implemented.

## Overview

The command palette learns from the user's own typing patterns. Every time a
command is selected, the query string typed at that moment is recorded alongside
the command ID. On subsequent opens, the palette reorders its results so that
the command you historically chose after typing those same characters floats to
the top — before any other action is needed.

Autocomplete emerges as a side-effect of personalized ranking. After a few uses,
typing a single character is enough to put your intended command at position 1.
A Tab key then executes it immediately. No explicit completion engine, no ML
library, no external dependency.

---

## Problem

The current palette sorts by fuzzy score alone. Everyone who types `n` sees the
same ordering. But for one user `n` always means `new session`; for another it
always means `note`. The palette forces both to arrow-down or type more
characters to disambiguate — even after the hundredth time the pattern repeats.

More generally: the palette forgets every session. It has no memory of what you
actually use it for.

---

## Goals

- Surface the command the user wants with less typing over time
- Require zero configuration — learning is automatic and silent
- Work correctly on day one (no data) with graceful degradation
- Add Tab as a one-shot "accept top prediction" key
- Show a preview line so the prediction is visible before committing
- Compose cleanly with existing fuzzy filtering — statistics are a tiebreaker,
  not a replacement

---

## Data Model

### Storage location

```
~/.config/amux/palette_stats.json   ← global, across all projects
```

A single JSON object. Keys are the exact query strings the user had typed at
selection time (including the empty string for zero-typing selections). Values
are objects mapping command ID to selection count.

```json
{
  "":    { "new": 3, "delete": 1, "filter": 2 },
  "d":   { "delete": 9, "agent-filter": 1 },
  "dl":  { "delete": 5 },
  "n":   { "new": 11, "note": 3 },
  "ren": { "rename": 7 },
  "cl":  { "cleanup": 4 },
  "ref": { "refresh": 6 }
}
```

### Schema constraints

- Keys: UTF-8 strings, max 80 characters (no query is ever longer in practice)
- Values: object with string keys (command IDs) and integer counts ≥ 1
- Unknown command IDs in the file are ignored — safe across version changes
- The file is created on first selection if it does not exist

### Growth bound

There are ~22 command IDs. Queries are short (typically 1–5 chars). In the
worst case after years of use the file might hold a few hundred entries. It will
never exceed a few kilobytes.

---

## Recording

A selection is recorded when the user commits a command from the palette — via
Enter, Tab, or mouse click. The recording happens after the command ID is
determined and before the palette closes.

```
record(query=current_query, command_id=selected_id)
```

The empty string `""` is a valid query and is recorded normally. It represents
"I opened the palette and pressed Enter/Tab without typing anything." Over time
`stats[""]` captures the user's most-reached-for commands cold.

### Atomic write

```
load file → increment stats[query][command_id] → write to temp → os.replace
```

Same atomic-write pattern already used by `groups.py` and `settings.py`.

---

## Ranking

### Current flow

```
actions → fuzzy filter → sort by fuzzy score → display
```

### New flow

```
actions → fuzzy filter → sort by (history_count DESC, fuzzy_score DESC, original_index ASC) → display
```

The history count for a given action at query `q` is:

```python
stats.get(q, {}).get(action_id, 0)
```

When the query is empty, no fuzzy filtering runs (all actions are shown), so
history count becomes the sole ranking signal.

### Tie-breaking chain

| Priority | Key | Meaning |
|---|---|---|
| 1 | `history_count` DESC | what you chose last time you typed this |
| 2 | `fuzzy_score` DESC | how well the query matches the label |
| 3 | `original_index` ASC | stable original ordering |

History count only displaces a result that has a lower history count — it cannot
surface a result that the fuzzy filter has already excluded.

### Cold start

When `stats` is empty or `stats[query]` has no entry, all history counts are 0.
Tie-breaking falls through to fuzzy score and then original index. Behaviour is
identical to today. No special casing needed.

---

## Tab Key — Accept Top Prediction

Tab is added as a new key in `get_command_palette()`. When the visible result
list is non-empty, Tab immediately selects `visible[0]` and exits — identical
to pressing `↓` zero times then `Enter`.

This makes the autocomplete loop fast:

1. Open palette (`p`)
2. Type one character (or nothing)
3. Glance at preview line to confirm prediction
4. Press Tab — done

The entire flow can become muscle memory: `p` → one char → Tab.

Tab only fires if there is at least one visible result. If the list is empty
(no matches), Tab does nothing.

---

## Preview Line

A single dim line is rendered between the search field and the item divider.
It shows the top visible result as a forward-looking hint.

```
─── COMMANDS ──────────────────────────────────────────
Command > d_
→  Delete selected session          d        Tab to run
──────────────────────────────────────────────────────
   d    Delete selected session   kill the highlighted…
   e    Edit session note         save a note on the…
```

The preview line:
- Shows `→  {label}  {shortcut}  Tab to run` when there is a top result
- Shows nothing (blank line) when the result list is empty
- Uses `COLOR_DIM` — it is informational, not a focus target
- Does not appear when there is only one result and it exactly matches (the item
  row itself is enough context)

The preview line occupies one fixed row. The item list starts one row lower than
today. Total height budget is unchanged.

---

## Predicted Items Marker (optional, phase 2)

When the query is empty and history data exists, the top N predicted commands
(N = min(3, results with count > 0)) can be visually separated:

```
─── COMMANDS ──────────────────────────────────────────
Command > _
  Suggested
  ✦  new session           n
  ✦  delete session        d
  ✦  filter by project     f
  ──────────────────────────────────────────────────
     new session           n
     load session          l
     ...
```

The `✦` marker uses `COLOR_PRIMARY`. The dim separator visually groups the
suggestions. When typing begins, the suggestions section collapses and the
normal filtered list takes over.

This is a phase-2 addition — the core ranking and Tab key work without it.

---

## Implementation Plan

### Phase 1 — core (3 small pieces)

#### 1. `palette_stats.py` (new file, ~55 lines)

```python
STATS_PATH = Path("~/.config/amux/palette_stats.json").expanduser()

def load_stats() -> dict[str, dict[str, int]]:
    # read STATS_PATH, return {} on missing/corrupt

def record(query: str, command_id: str) -> None:
    # load → increment stats[query][command_id] → atomic write

def top_for_query(stats: dict, query: str, action_id: str) -> int:
    # return stats.get(query, {}).get(action_id, 0)
```

#### 2. `input.py` — three changes

**a) Load stats once per palette open**

At the top of `get_command_palette()`:

```python
stats = _load_palette_stats()   # thin wrapper around palette_stats.load_stats()
```

**b) Pass stats into `_filtered_actions()`**

```python
visible = _filtered_actions(actions, query, stats)
```

Inside `_filtered_actions()`, after the existing fuzzy scoring:

```python
history = stats.get(query, {})
scored.sort(key=lambda item: (
    -history.get(item[2]["id"], 0),
    -item[0],
    item[1],
))
```

**c) Record on selection and add Tab key**

```python
# Tab key handler — in the event loop
if ch == ord("\t"):
    if visible:
        selected = str(visible[selected_idx].get("id"))
        _record_palette_stat(query, selected)
        break
    continue

# Enter handler — add recording
if _is_enter(ch):
    if not visible:
        continue
    selected = str(visible[selected_idx].get("id"))
    _record_palette_stat(query, selected)
    break

# Mouse click handler — add recording inside the click block
selected = str(visible[action_idx].get("id"))
_record_palette_stat(query, selected)
break
```

**d) Preview line in `_draw_command_palette()`**

One additional `addstr` call between the search field row and the divider row,
rendering `→  {visible[0]["label"]}` in `COLOR_DIM` when `visible` is non-empty.

#### 3. `app.py` — no changes needed

Recording happens inside `input.py` at the moment of selection, before the
palette returns. `app.py` receives only the selected command ID, same as today.

---

### Phase 2 — suggested items section (optional)

Adds the `✦` markers and dim separator when query is empty and history exists.
Changes confined to `_draw_command_palette()` and a helper that splits the
action list into `(predicted, rest)`.

---

## File layout

```
scripts/tui/
  palette_stats.py        ← new
  input.py                ← modified (~30 lines)
  app.py                  ← unchanged

~/.config/amux/
  palette_stats.json      ← created on first use, user-owned data
```

---

## Keyboard reference changes

| Key | Behaviour |
|---|---|
| `Tab` | Execute top visible result immediately |
| `Enter` | Execute selected result (unchanged) |
| `↑ ↓` | Navigate result list (unchanged) |
| `Esc` | Cancel (unchanged) |

---

## Edge cases

| Case | Behaviour |
|---|---|
| Stats file missing | `load_stats()` returns `{}` — cold start, no reordering |
| Stats file corrupt | Same as missing — silently return `{}` |
| Command ID in stats no longer exists | Ignored — unknown IDs score 0 |
| Query never seen before | `stats.get(query, {})` returns `{}` — all counts 0, fuzzy order wins |
| Tab with empty result list | No-op — Tab only fires when `visible` is non-empty |
| Write failure on record | Silently swallowed — stats are best-effort, not critical |

---

## Acceptance Criteria

- [ ] Selecting a command records `(query, command_id)` to `~/.config/amux/palette_stats.json`
- [ ] On re-open with the same query, the previously selected command appears first
- [ ] With no stats file, palette behaves identically to current behaviour
- [ ] Tab executes the top visible result without pressing Enter
- [ ] Preview line shows the top result label in dim colour below the search field
- [ ] Recording fires for Enter, Tab, and mouse-click selections
- [ ] The stats file is written atomically (no partial writes on crash)
- [ ] Phase 2: top-3 cold-open predictions marked with `✦` when query is empty
