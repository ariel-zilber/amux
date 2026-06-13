# Potential Enhancements

Last reviewed: 2026-06-13

This backlog was produced by comparing the README feature list, existing docs under `docs/feature-requests` and `docs/issues`, and the current TUI implementation in `scripts/tui`.

## Current Feature Snapshot

- Always-on tmux sidebar with mouse and keyboard navigation.
- Agent session creation for Claude, Codex, Gemini, Devin, OpenCode, and shell sessions.
- Saved Claude/Codex session loading, fuzzy history search, date filters, resume, clone, and compatible history import.
- Fuzzy command palette for common actions.
- Session notes, tags, favorite/sleeping flags, project filters, agent filters, and tag filters.
- Git branch/dirty indicators, activity state, compact export summaries, resurrect, safe cleanup, lifecycle hooks, prompt templates, pane layouts, and `bin/amux doctor`.

## UI Enhancements

- Add a compact help/shortcuts panel available from the command palette or `?`. The TUI has many shortcuts now, but the main screen only exposes a few controls.
- Add overflow/scroll indicators to the sidebar when the session list is clipped by the terminal height.
- Improve narrow-sidebar behavior by truncating or hiding low-priority row metadata before action icons are crowded.
- Show explicit reasons in cleanup and resurrect preview flows before changing sessions.
- Make action icons self-describing in a keyboard-first path, for example by exposing "import", "kill", and filter actions in the palette with the same hit targets.
- Add a clearer empty state for no sessions, no matching filters, no resumable history, and unsupported agent import paths.
- Add configurable sidebar width and a documented compact mode for small terminals.
- Consider an ASCII fallback mode for terminals that render Unicode icons or line drawing poorly.

## Feature List And Docs Enhancements

- Keep the README feature list as the implemented capability list and keep planned work in docs, rather than mixing both in one section.
- Add a status index for `docs/feature-requests` and `docs/issues` so implemented, partial, proposed, and fixed items are easy to scan.
- Mark request docs that are now implemented or partially implemented. Candidates include command palette, favorites/sleeping sessions, git context, project filters, session activity indicators, notes/tags, diagnostics, project config, pane layouts, lifecycle hooks, navigation, session resurrect, safe cleanup, prompt templates, quick-open path, and export summary.
- Add a user-facing configuration reference for `.amux.json`, `.amux.yaml`, global config paths, hooks, prompt templates, agent flags, and panes.
- Add an agent support matrix that shows which agents support create, resume, clone, import, prompt injection, session naming, and config flags.
- Document metadata storage under `.amux/state.json` and export output under `.amux/exports`.

## Feature Enhancements

- Extend active session search beyond filters by adding searchable current-session names, notes, tags, agent type, git branch, and project path.
- Make export summaries richer by pulling a concise source from agent history when available, not just metadata and notes.
- Expand quick-open path actions to copy the path and run a configured editor command, in addition to opening a shell.
- Add cleanup dry-run output to `bin/amux` and include candidate reasons such as sleeping, stale, unattached, duplicate, or exited process.
- Add a resurrect preview that lists sessions to restore, skipped sessions, missing paths, and commands before restoration.
- Add prompt template placeholders for session name, project path, branch, and agent id before prompt injection.
- Add diagnostics repair suggestions for missing hooks, missing sidebar panes, missing dependencies, and ignored config files.
- Expand native cross-agent import support when reliable history formats are available for Devin, OpenCode, and Gemini saved history beyond live pane context.

## Bug Fixes And Hardening

- Add `PyYAML` to dependencies or remove/document YAML config support. The settings loader checks `.yaml` and `.yml`, but YAML files are ignored when `yaml` is unavailable.
- Surface config parse errors instead of silently falling back to defaults. Bad project config currently looks the same as no config.
- Validate tmux session names before creation and rename. The form only checks non-empty and duplicate names, so invalid tmux characters or awkward whitespace can fail later.
- Preserve metadata for sessions from other projects in the all-sessions view. Current metadata loading is centered on the current project path, which can hide notes/tags/favorite state for sessions created elsewhere.
- Improve long text editing in single-line prompts. Notes, tags, and searches can exceed the visible field, but the input view does not horizontally scroll with the cursor.
- Avoid returning an empty session list on broad tmux query failures without a visible diagnostic. A transient tmux or process scan failure should be shown as an actionable error.
- Make success/error toasts distinguish status severity and keep long paths inspectable instead of truncating important export or restore messages.
- Add regression tests for narrow terminal widths, long tags/notes, invalid names, missing YAML dependency behavior, and cross-project metadata display.
