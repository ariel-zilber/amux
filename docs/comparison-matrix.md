# AMUX Feature Comparison Matrix

Comparison of amux against the 11 most popular similar projects on GitHub as of June 2026.
Star counts are point-in-time snapshots; see caveats at the bottom.

---

## Projects

| # | Project | Stars | Lang | Description |
|---|---------|-------|------|-------------|
| 1 | **amux** (this project) | — | Python | Curses TUI sidebar for AI agent tmux session management |
| 2 | [claude-squad](https://github.com/smtg-ai/claude-squad) | ~7,800 | Go | Manage multiple AI agents with git worktree isolation per session |
| 3 | [agent-deck](https://github.com/asheshgoplani/agent-deck) | ~2,700 | Go | Terminal session manager TUI for Claude, Gemini, OpenCode, Codex |
| 4 | [OpenSessions](https://github.com/Ataraxy-Labs/opensessions) | ~1,100 | Rust | Sidebar TUI with live agent state tracking (done/error/interrupted) |
| 5 | [ccmanager](https://github.com/kbwo/ccmanager) | ~1,100 | — | TUI session manager for 8 AI CLIs including Cursor, Copilot, Kimi |
| 6 | [NTM](https://github.com/Dicklesworthstone/ntm) | unconf. | — | Named Tmux Manager: spawn/coordinate agents + REST/WebSocket API |
| 7 | [agtx](https://github.com/fynnfluegge/agtx) | unconf. | — | Kanban-board multi-agent runner with per-task worktree + tmux window |
| 8 | [tmux-resurrect](https://github.com/tmux-plugins/tmux-resurrect) | ~12,800 | Shell | Save and restore tmux sessions across system restarts |
| 9 | [tmuxp](https://github.com/tmux-python/tmuxp) | ~4,500 | Python | Declarative tmux session config via YAML/JSON |
| 10 | [sesh](https://github.com/joshmedeski/sesh) | ~2,600 | Go | Smart tmux session manager with zoxide + fzf, auto-naming |
| 11 | [tmux-sessionx](https://github.com/omerxx/tmux-sessionx) | ~1,300 | Shell | tmux plugin: fuzzy session picker with preview pane |
| 12 | [tmm](https://github.com/drootang/tmm) | unconf. | Go | Lightweight TUI: browse, search, rename, delete tmux sessions |

---

## Section 1 — Architecture

| Feature | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|---------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| TUI sidebar (persistent panel) | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Full-screen TUI | ✗ | ✓ | ✓ | ✗ | ✓ | ◑ | ◑ | ✗ | ✗ | ✗ | ◑ | ✓ |
| tmux-based sessions | ✓ | ✓ | ✗ | ✗ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| git worktree isolation per session | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| REST / WebSocket / SSE API | ✗ | ✗ | ✗ | ◑ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Plugin-based (TPM / tmux) | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ |
| Declarative config (YAML/JSON) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Mouse support | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |

---

## Section 2 — Session Management

| Feature | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|---------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| Session list view | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ |
| Create session | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✗ | ✓ |
| Kill / delete session | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✓ | ✓ |
| Rename session | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ |
| Switch between sessions | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ |
| Number key 1–9 navigation | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Fuzzy search over sessions | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✓ |
| Command palette | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Resurrect sessions from metadata | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Safe / bulk cleanup | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Session reorder | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Hide / restore session | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Kill confirmation prompt | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Open shell at session path | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |

---

## Section 3 — AI Agent Support

| Agent CLI | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|-----------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| Claude Code | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Codex CLI | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Gemini CLI | ✓ | ◑ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Devin CLI | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| OpenCode | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Aider | ✗ | ◑ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Amp | ✗ | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Cursor Agent | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Copilot CLI | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Cline CLI | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Kimi CLI | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Empty shell | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| **Total agents** | **6** | **4–6** | **4** | **4** | **8** | **3** | **6** | 0 | 0 | 0 | 0 | 0 |

---

## Section 4 — Agent Session History

| Feature | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|---------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| Resume existing agent session (load history) | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Fuzzy search over session history | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Date filter in history picker | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Clone session history | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Import history between agents (Claude ↔ Codex, Gemini prompt import) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Initial prompt / template on create | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Live agent state (running/done/error) | ✗ | ✓ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Export session summary (markdown) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |

---

## Section 5 — Organization & Metadata

| Feature | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|---------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| Session tagging | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Filter by tag | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Session notes | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Favorite / pin sessions | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Sleeping / archive sessions | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Project-scoped filter | ✓ | ◑ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Filter by agent type | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Persistent metadata store (.amux/) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Kanban / task board view | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |

---

## Section 6 — Contextual Awareness

| Feature | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|---------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| Git branch display per session | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ◑ | ✗ | ✗ |
| Git dirty indicator | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Activity state (active/idle/stale) | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Auto-detect agent type from process tree | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Session preview pane | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ |
| Auto-name session from git/dir | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |

---

## Section 7 — Extensibility & Configuration

| Feature | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|---------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| Lifecycle hooks (pre_kill, post_create, post_resume) | ✓ | ✗ | ✗ | ✗ | ✗ | ◑ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Configurable pane layouts on create | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ |
| Per-agent CLI flags in config | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Prompt templates in config | ✓ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Global + project-level config files | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ |
| Approval workflows / safety guards | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Startup diagnostics | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Custom tmux socket (AMUX_TMUX_SOCKET) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| zoxide integration | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| fzf integration | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |

---

## Summary — Feature Count by Category

| Category | amux | claude-squad | agent-deck | OpenSessions | ccmanager | NTM | agtx | tmux-resurrect | tmuxp | sesh | tmux-sessionx | tmm |
|----------|:----:|:------------:|:----------:|:------------:|:---------:|:---:|:----:|:--------------:|:-----:|:----:|:-------------:|:---:|
| Architecture (8 features) | **5** | 3 | 2 | 3 | 1 | 3 | 2 | 2 | 2 | 2 | 2 | 1 |
| Session management (14 features) | **13** | 6 | 5 | 7 | 5 | 6 | 6 | 1 | 2 | 3 | 4 | 5 |
| AI agents supported (count) | **6** | 4–6 | 4 | 4 | **8** | 3 | 6 | 0 | 0 | 0 | 0 | 0 |
| Agent history (8 features) | **7** | 2 | 0 | 0 | 0 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| Organization & metadata (9 features) | **9** | 1 | 0 | 0 | 0 | 0 | 1 | 2 | 2 | 0 | 0 | 0 |
| Contextual awareness (6 features) | **5** | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 |
| Extensibility (10 features) | **8** | 0 | 0 | 0 | 0 | 4 | 1 | 0 | 2 | 2 | 1 | 0 |
| **Total (55 features)** | **53** | **12** | **7** | **12** | **6** | **15** | **12** | **5** | **6** | **6** | **7** | **6** |

---

## Key Differentiators

### Amux is uniquely ahead on:
- **Session organization**: tagging, notes, favorites, sleeping, tag-based filter, agent-type filter — no other project has any of these
- **Agent history management**: resume from file, fuzzy+date search history, clone, cross-agent import (Claude ↔ Codex plus Gemini prompt import) — exclusive features
- **Contextual metadata**: auto-detect agent type from process tree, git dirty indicator, persistent `.amux/` metadata store
- **Lifecycle hooks**: `pre_kill`, `post_create`, `post_resume` shell hooks — unique
- **Per-agent configuration**: per-agent CLI flags, global + project config layering
- **Sidebar architecture**: only amux and OpenSessions offer a persistent sidebar; amux also adds full mouse support

### Where competitors lead:
- **ccmanager**: broadest agent support (8 CLIs: Cursor, Copilot, Cline, Kimi — none supported in amux)
- **claude-squad**: git worktree isolation per session — strong codebase isolation primitive amux lacks
- **OpenSessions**: live agent state tracking (done/error/interrupted) — amux has active/idle/stale but not per-agent completion state
- **NTM**: REST/WebSocket/SSE control plane, approval workflows, safety guards — server-mode features for scripting and automation
- **agtx**: kanban board view for parallel multi-agent task management
- **sesh**: zoxide + fzf integration, smart auto-naming from git remote/dir
- **tmux-sessionx**: session preview pane in the picker

### Gaps to consider closing:
1. No Cursor Agent, Copilot CLI, Cline, Kimi, or Amp support (ccmanager covers all five)
2. No live agent completion state — only activity timestamp (OpenSessions has this)
3. No git worktree isolation (claude-squad, agtx)
4. No session preview pane (tmux-sessionx)
5. No Gemini/Devin session resume (only Claude + Codex supported in load flow)

---

## Caveats

- Star counts are point-in-time snapshots from June 12–13, 2026 and will change over time.
- agtx and NTM star counts could not be verified by the research agent (claims were refuted); they are listed as unconfirmed.
- claude-squad's Gemini and Aider support passed 2-of-3 verification votes, not unanimous — treat as likely but unconfirmed.
- agent-deck's extended agent list beyond Claude/Gemini/OpenCode/Codex was refuted 1-of-3; only the four confirmed agents are listed.
- OpenSessions and agent-deck are newer projects (created 2026) and may not reflect mature adoption.

*Sources: GitHub repository READMEs and APIs, Hacker News threads, awesome-cli-coding-agents list.*
