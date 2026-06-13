# General Settings Page

## Status
Implemented.

## Overview

Replace the single-purpose privileged mode overlay (key `P`) with a unified
settings page that covers all user-configurable behaviour in one place. Settings
are grouped into named sections and navigated with a flat scroll. Changes are
written atomically to `.amux/config.json` on save.

---

## Problem

Configurable behaviour is currently split across three places:

- JSON config files (edited by hand, no validation, no discoverability)
- The `P` overlay (only privileged mode, nothing else)
- Hardcoded constants (`REFRESH_INTERVAL = 1.5`, confirm-before-kill always on)

Users who want to change the model Claude uses must know the exact CLI flag
(`--model`), the exact model ID string, and that `agent_flags` in config.json
is the right key to set it. There is no guided UI for any of this.

---

## Goals

- Surface the most useful per-project settings in a single TUI page
- Require no JSON editing for common configuration tasks
- Keep the UI consistent with the existing overlay pattern (flat scroll, `↑↓`,
  `Space` toggle, `S` save, `Esc` cancel)
- Compose cleanly with the existing settings layer — reads via `load_settings()`,
  writes via atomic JSON merge to `.amux/config.json`

---

## Key binding

| Key | Action |
|---|---|
| `P` | Open settings page (replaces privileged-mode-only overlay) |

The existing privileged mode section moves inside this page as one section among
several.

---

## Page layout

```
─── SETTINGS ──────────────────────────────────────────────
↑↓ navigate   Space/←→ change   S save   Esc cancel

─── MODEL SELECTION ───────────────────────────────────────
  ✦ claude    ◀ claude-sonnet-4-6 ▶
  ⎔ codex     ◀ o4-mini ▶
  ✧ gemini    ◀ gemini-2.5-pro ▶
  ⬢ opencode  ◀ (default) ▶

─── PRIVILEGED MODE ───────────────────────────────────────
  ○ OFF  ◉ ON
  ☑ claude   ☑ codex
  ☑ write audit log

─── BEHAVIOR ──────────────────────────────────────────────
  default agent      ◀ claude ▶
  auto-switch on create   ◀ yes ▶
  refresh interval        ◀ 1.5s ▶
  confirm before kill     ◀ yes ▶
  auto-sleep idle after   ◀ never ▶
```

Section headers are dim, non-focusable dividers. All other rows are focusable.
`↑↓` skips section headers automatically.

---

## Section: Model Selection

### Purpose

Control which model each agent CLI uses when starting a new session. Injects
`--model {model_id}` into the agent command before any other flags.

### Model discovery

On startup, amux retrieves selectable model IDs from installed agent CLIs once
and caches the result for the settings page. It probes non-interactive help/list
output with short timeouts and prefers structured JSON IDs or explicit
`--model {choice}` style choices. If a CLI only exposes a generic `--model`
option, the row uses a small built-in fallback list plus any currently
configured model.

The first option in each list is `(default)` — no `--model` flag is injected,
the CLI uses whatever its own default is. This is the out-of-the-box behaviour
and requires no config.

### UI interaction

`←` / `→` or `Space` cycles through the model list for the focused agent row.
The current selection is shown between `◀` and `▶` chevrons.

### Storage

New top-level key in `.amux/config.json`:

```json
{
  "models": {
    "claude": "claude-opus-4-8",
    "gemini": "gemini-2.5-pro"
  }
}
```

Agents absent from the `models` dict use the CLI default (no flag injected).

### Injection point

`_agent_command()` in `tmux_client.py` — after resolving `agent_flags`, before
privileged flags:

```python
model = settings.model_for_agent(agent_id, project_path)
if model:
    args.extend(["--model", model])
```

### New settings.py helpers

```python
def model_for_agent(agent_id: str, project_path: str | None = None) -> str | None:
    raw = load_settings(project_path).get("models", {})
    return str(raw[agent_id]) if isinstance(raw, dict) and agent_id in raw else None

def save_models(project_path: str | None, models: dict[str, str]) -> None:
    # atomic merge write to .amux/config.json
```

---

## Section: Privileged Mode

Identical behaviour to the current `P` overlay, moved here as a section:

- `OFF` / `ON` radio
- Per-agent checkboxes (claude, codex)
- Audit log checkbox
- Injects `--dangerously-skip-permissions` (claude) or `--yolo` (codex) at
  session launch time when enabled

No behaviour change — only the entry point changes from a dedicated overlay to
a section within this page.

---

## Section: Behavior

### Default agent

Which agent is pre-selected when the new session form opens. Currently always
the first entry in `AGENTS` (claude). Stored as:

```json
{ "default_agent": "codex" }
```

### Auto-switch on create

Whether creating a new session immediately switches the tmux client to it.
Currently always switches. Toggle lets power users create several sessions in
sequence without losing their place in the sidebar.

```json
{ "auto_switch_on_create": true }
```

### Refresh interval

How often the session list polls tmux for changes. Hardcoded at `1.5s` today.

Options: `0.5s`, `1.0s`, `1.5s` (default), `3.0s`, `5.0s`, `manual`

`manual` disables automatic refresh — only `Ctrl-R` triggers a refresh. Useful
on slow machines or when tmux has many sessions.

```json
{ "refresh_interval": 3.0 }
```

### Confirm before kill

Whether pressing `d` prompts for confirmation before killing a session. Default
`yes`. Setting to `no` makes kill instant — useful when doing rapid cleanup but
easy to misfire.

```json
{ "confirm_kill": false }
```

### Auto-sleep idle after

Sessions with no tmux activity for longer than this threshold are automatically
flagged as sleeping on the next refresh. Default `never`.

Options: `never`, `1h`, `2h`, `4h`, `8h`, `24h`

```json
{ "auto_sleep_after_hours": 2 }
```

---

## Storage — full example

```json
{
  "models": {
    "claude": "claude-opus-4-8",
    "gemini": "gemini-2.5-pro"
  },
  "privileged_mode": {
    "enabled": true,
    "agents": ["claude"],
    "audit": true
  },
  "default_agent": "claude",
  "auto_switch_on_create": true,
  "refresh_interval": 1.5,
  "confirm_kill": true,
  "auto_sleep_after_hours": null
}
```

All keys are optional. Missing keys fall back to the values in `DEFAULT_SETTINGS`.

---

## Implementation plan

### Phase 1 — Model selection (highest value)

1. Add `"models": {}` to `DEFAULT_SETTINGS` in `settings.py`
2. Add `model_for_agent()` and `save_models()` to `settings.py`
3. Inject `--model` in `_agent_command()` in `tmux_client.py`
4. Add model selection section to the settings page in `input.py`

### Phase 2 — Behavior settings

5. Add new keys to `DEFAULT_SETTINGS`
6. Add getters (`default_agent()`, `confirm_kill()`, etc.) to `settings.py`
7. Wire each getter into the relevant call site in `app.py` / `tmux_client.py`
8. Add behavior section to the settings page in `input.py`

### Phase 3 — Unified page

9. Merge the existing privileged mode overlay into the new multi-section page
10. Update key binding docs and keyboard help overlay

---

## Files changed

| File | Change |
|---|---|
| `settings.py` | New keys in `DEFAULT_SETTINGS`, new getters, `save_models()`, `save_behavior()` |
| `tmux_client.py` | Inject `--model` in `_agent_command()`, use `confirm_kill()`, `auto_switch()` |
| `app.py` | Use `default_agent()`, `refresh_interval()`, wire new settings through |
| `input.py` | New multi-section settings page replacing `get_privileged_mode_page()` |
| `config.py` | No changes needed |

---

## Acceptance criteria

- [x] `P` opens a unified settings page with all three sections visible
- [x] Model selection row shows current model between `◀` `▶` chevrons
- [x] `←` / `→` cycles through dynamically discovered models for the focused agent
- [x] `(default)` option injects no `--model` flag
- [x] Selected model is injected as `--model {id}` when a session starts
- [x] Privileged mode section behaves identically to the current `P` overlay
- [x] Behavior settings are read from config and applied at their respective call sites
- [x] `S` saves all sections atomically in a single write
- [x] `Esc` discards all unsaved changes across all sections
- [x] Settings survive restart (written to `.amux/config.json`)
- [x] Missing keys in config fall back to defaults silently
