# Ticket Status Index

Last reviewed: 2026-06-13

This is a compact index for the current tickets in `docs/feature-requests` and `docs/issues`. It keeps the tickets intact and groups them by practical next action for AMUX: preserve the small tmux sidebar, keep text readable in narrow panes, and make switching between agent sessions predictable.

Status terms:

- Shipped: the ticket is explicitly marked implemented/fixed, or the current feature snapshot says the capability exists.
- Partial: the core capability exists, but the ticket still has useful follow-up work.
- Open: still looks actionable from the docs.
- Risky: useful, but likely to need more design, dependency, or agent-specific validation.

## Best Next Work

These are the highest-value open items because they improve daily session switching without making the UI heavier.

| Priority | Ticket | Why it matters | Status |
| --- | --- | --- | --- |
| P2 | [Session count in header](feature-requests/session-count-in-header.md) | Shows filtered vs total session count without a new panel. | Open |

## Implemented Or Fixed

These tickets appear done from their own status blocks or from the current feature snapshot in `docs/potential-enhancements.md`.

| Ticket | Status | Notes |
| --- | --- | --- |
| [Clone session with context](feature-requests/clone-session-with-context.md) | Shipped | Explicitly implemented for Claude history cloning. |
| [Search sessions by date, content, and name](feature-requests/search-sessions-by-date-content-and-name.md) | Shipped | Explicitly implemented in the load picker. |
| [Use agent session name](feature-requests/use-claude-session-name.md) | Fixed | Agent names are passed only where supported. |
| [Agent indicator should not toggle](issues/agent-indicator-should-not-toggle.md) | Fixed | Action bar pill is display-only. |
| [Mouse selection does not work](issues/mouse-selection-not-working.md) | Fixed | Mouse routing accepts common primary-click events. |
| [Session creation kills tmux](issues/session-creation-kills-tmux.md) | Fixed | New agent sessions keep tmux alive and surface launch errors. |
| [Command palette](feature-requests/command-palette.md) | Shipped | Current snapshot lists a fuzzy command palette. |
| [Favorites and sleeping sessions](feature-requests/favorites-and-sleeping-sessions.md) | Shipped | Current snapshot lists favorite and sleeping metadata. |
| [Git context in session list](feature-requests/git-context-in-session-list.md) | Shipped | Current snapshot lists branch and dirty indicators. |
| [Project-scoped session filters](feature-requests/project-scoped-session-filters.md) | Shipped | Current snapshot lists project, agent, and tag filters. |
| [Session activity indicators](feature-requests/session-activity-indicators.md) | Shipped | Current snapshot lists activity state. |
| [Session notes and tags](feature-requests/session-notes-and-tags.md) | Shipped | Current snapshot lists notes and tags. |
| [Workmux-style session navigation](feature-requests/workmux-style-session-navigation.md) | Shipped | README lists next, previous, first, last, and numeric jumps. |
| [Compact single-line session rows](feature-requests/compact-single-line-session-rows.md) | Shipped | Plain sessions now use one row; metadata creates detail rows only when needed. |
| [Keyboard help overlay](feature-requests/keyboard-help-overlay.md) | Shipped | `?` opens a compact shortcut reference derived from the command list. |
| [Status notification colors](feature-requests/status-notification-colors.md) | Shipped | Routine status messages now use info severity instead of red error styling. |
| [Project name in header](feature-requests/project-name-in-header.md) | Shipped | Header shows the current project basename and truncates long names. |
| [Sleeping sessions should dim the entire row](feature-requests/sleeping-session-dim-row.md) | Shipped | Sleeping rows now dim the dot, name, and metadata without hiding the agent badge. |
| [Stale session visual indicator](feature-requests/stale-session-visual-indicator.md) | Shipped | Stale sessions now use a distinct status glyph/color unless sleeping. |
| [Import and kill icons overlap on narrow sidebars](issues/import-kill-icons-overlap-narrow-sidebar.md) | Fixed | Row action icons now hide before colliding with the session name. |
| [Informational messages use error color](issues/info-messages-use-error-color.md) | Fixed | Duplicate of the shipped status color feature. |
| [Scrollable session list](feature-requests/scrollable-session-list.md) | Shipped | The list now scrolls with a compact overflow indicator. |
| [Session list cursor navigation](feature-requests/session-list-cursor-navigation.md) | Shipped | A highlighted row can be moved independently and acted on without switching first. |
| [Inline session search](feature-requests/inline-session-search.md) | Shipped | `/` filters current sessions in-place and Enter switches to the highlighted match. |
| [Replace ASCII import icon](feature-requests/replace-ascii-import-icon.md) | Shipped | The row action now uses `⇄` for switch/convert instead of a bare `I`. |
| [Auto retry per session](feature-requests/claude-auto-retry-per-session.md) | Shipped | `R` and row `↻` toggle retry metadata for Claude, Codex, Devin, and Gemini; Claude starts a built-in pane monitor immediately. |

## Partial Capabilities

These are useful follow-ups on capabilities that already exist in some form.

| Ticket | Current read | Best follow-up |
| --- | --- | --- |
| [Startup diagnostics](feature-requests/startup-diagnostics.md) | Partial | `bin/amux doctor` exists; add repair suggestions and config/hook checks. |
| [Workmux-style project configuration](feature-requests/workmux-style-project-config.md) | Partial | Config exists; harden YAML dependency handling and parse-error visibility. |
| [Per-agent default flags](feature-requests/per-agent-default-flags.md) | Partial | Defaults exist through config; document validation and redaction behavior. |
| [Workmux-style lifecycle hooks](feature-requests/workmux-style-lifecycle-hooks.md) | Partial | Hooks exist; improve diagnostics for missing or failing hooks. |
| [Prompt templates](feature-requests/prompt-templates.md) | Partial | Templates exist; add placeholders for session name, path, branch, and agent id. |
| [Workmux-style configurable pane layouts](feature-requests/workmux-style-configurable-pane-layouts.md) | Partial | Pane layouts exist; keep failure handling and docs tight. |
| [Workmux-style session resurrect](feature-requests/workmux-style-session-resurrect.md) | Partial | Resurrect exists; add preview detail for restored, skipped, and missing sessions. |
| [Safe session cleanup](feature-requests/safe-session-cleanup.md) | Partial | Cleanup exists; add CLI dry-run output and clear candidate reasons. |
| [Quick open session path](feature-requests/quick-open-session-path.md) | Partial | Path shell exists; add copy path and configurable editor command. |
| [Session export summary](feature-requests/session-export-summary.md) | Partial | Compact export exists; enrich summaries from agent history when safe. |

## Open Issues

These are concrete defects or hardening tasks from `docs/issues`.

| Ticket | Priority | Why |
| --- | --- | --- |
| [Session name limit not indicated](issues/session-name-limit-not-indicated.md) | P2 | Small UX fix that avoids silent truncation confusion. |
| [Action bar row is hardcoded](issues/action-bar-row-hardcoded.md) | P2 | Small maintenance fix before adding hint rows or layout changes. |
| [_visible_width return value discarded](issues/visible-width-return-value-discarded.md) | P3 | Code clarity/hardening; likely low user-facing impact unless redraw bugs appear. |

## Recently Fixed Outside Ticket List

- Sidebar redraw now reads the current curses window size every render, handles resize events, and forces a curses redraw when the pane size changes.
- Session row metadata now skips notes, branches, and tags that exactly duplicate the session name, keeping the name in one visible place.
- The full-row highlight now marks the row you are acting on; the attached/current tmux session remains visible via the status dot instead of creating two selected-looking rows.

## Lower Priority Polish

Good ideas, but less urgent than the list, navigation, and status-message issues above.

| Ticket | Why lower priority |
| --- | --- |
| [Shortcut hint strip](feature-requests/shortcut-hint-strip.md) | Persistent hints cost a row; prefer the help overlay first. |
| [Session group dividers](feature-requests/session-group-dividers.md) | Adds layout complexity around mouse routing and row indexing. |
| [Session duration display](feature-requests/session-duration-display.md) | More metadata may compete with notes, tags, and branch text. |

## Complexity Or Validation Risk

These can be valuable, but they need a narrower design or agent-specific validation before implementation.

| Ticket | Risk |
| --- | --- |
| [Gemini and Devin session resume](feature-requests/gemini-devin-session-resume.md) | Depends on reliable history locations and supported resume semantics for each CLI. |
| [Workmux-style agent status refresh](feature-requests/workmux-style-agent-status-refresh.md) | Rich agent state can become expensive or speculative without a stable source of truth. |

## Docs Backlog

These are documentation-only follow-ups already called out by `docs/potential-enhancements.md`.

- Add a configuration reference for `.amux.json`, `.amux.yaml`, global config paths, hooks, prompt templates, agent flags, and panes.
- Add an agent support matrix for create, resume, clone, import, prompt injection, session naming, and config flags.
- Document metadata storage under `.amux/state.json` and export output under `.amux/exports`.
- Add explicit status blocks to tickets that are currently listed here as Shipped or Partial.
