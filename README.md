# amux

`amux` is a tmux-native sidebar for working with multiple agentic CLI sessions from one project window.

It gives you a compact terminal UI for creating, naming, switching, grouping, filtering, loading, cloning, importing, retrying, and cleaning up AI agent sessions without leaving tmux.

The project is built around a simple idea: keep the terminal as the main workspace, but make agent sessions visible and easy to move between.

## Contents

- [Why amux exists](#why-amux-exists)
- [Feature overview](#feature-overview)
- [Supported agents](#supported-agents)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [User interface](#user-interface)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Core workflows](#core-workflows)
- [Configuration](#configuration)
- [Session metadata](#session-metadata)
- [History conversion](#history-conversion)
- [Auto retry](#auto-retry)
- [Templates](#templates)
- [Diagnostics](#diagnostics)
- [Development](#development)
- [Project layout](#project-layout)
- [Security notes](#security-notes)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Why amux exists

Modern CLI agents are useful, but the terminal workflow around them can get messy:

- each tool has its own session model
- session names are easy to lose
- switching between agents usually means remembering tmux panes or commands
- resuming old work differs between Claude, Codex, Gemini, Devin, and others
- retries, tags, notes, groups, and cleanup are usually manual
- long-lived tmux setups need a clear view of what is running

`amux` adds a narrow tmux sidebar that acts like a session control surface. Your actual agent CLIs still run in normal tmux panes. The sidebar only coordinates them.

## Feature overview

- tmux sidebar that follows the current window
- create named sessions for supported agent CLIs
- keep tmux session/window names aligned with agent session names where possible
- switch between live sessions from the sidebar
- keyboard-first command palette
- mouse selection and pane-aware interaction
- filter live sessions by agent, project, tag, and date
- tag, favorite, sleep, rename, and annotate sessions
- group sessions into collapsible named groups
- load resumable sessions from supported CLI history
- clone sessions in the same agent where supported
- import sessions from one agent format to another where supported
- fuzzy search powered by `rapidfuzz`
- conversion pipeline built on `langchain-core` message primitives
- built-in auto retry helpers for supported CLIs
- project and global settings page
- prompt templates for repeatable session creation
- cleanup tools for stale panes and dead sessions
- diagnostic command for tmux, PATH, config, and project checks

## Supported agents

The project supports several agent CLIs, but not every feature is available for every agent. This table describes the current implementation.

| Agent | Create | Load / resume | Clone | Import / convert | Auto retry | Privileged mode |
| --- | --- | --- | --- | --- | --- | --- |
| Claude CLI | Yes | Yes | Yes | Yes | Yes | `--dangerously-skip-permissions` |
| Codex CLI | Yes | Yes | Yes | Yes | Yes | `--yolo` |
| Gemini CLI | Yes | Limited | Limited | Partial | Yes | Configurable |
| Devin CLI | Yes | No native history loader yet | No | No | Yes | Configurable |
| OpenCode | Yes | No native history loader yet | No | No | No | Configurable |
| Shell | Yes | Not applicable | No | No | No | Not applicable |

Notes:

- Claude and Codex have the most complete support today.
- Gemini support is useful for launching and receiving converted context, but native session resume behavior is still limited by the CLI history format.
- Devin support currently focuses on launching and retry behavior.
- Cross-agent import is best-effort. `amux` converts known history formats into a standard message representation, then writes the destination format where supported.

## Requirements

Required:

- macOS or Linux
- `tmux`
- Python 3.11 or newer
- a terminal with Unicode support

Recommended:

- `rapidfuzz` for fuzzy search
- `langchain-core` for session conversion
- the agent CLIs you want to control

Install Python dependencies:

```sh
python3 -m pip install -r requirements.txt
```

Current `requirements.txt`:

```txt
rapidfuzz>=3.0.0
langchain-core>=0.3.0
```

Optional:

- `PyYAML` if you want YAML config files
- `claude-auto-retry` if you prefer an external retry wrapper, although `amux` includes a built-in Claude retry monitor

## Installation

### Install with TPM

Add this to `~/.tmux.conf`:

```tmux
set -g @plugin 'ariel-zilber/amux'
```

Then install plugins with your TPM prefix followed by `I`.

Reload tmux:

```sh
tmux source-file ~/.tmux.conf
```

### Manual install

Clone the repository:

```sh
git clone https://github.com/ariel-zilber/amux ~/.tmux/plugins/amux
```

Install Python dependencies:

```sh
python3 -m pip install -r ~/.tmux/plugins/amux/requirements.txt
```

Add the plugin to `~/.tmux.conf`:

```tmux
run-shell ~/.tmux/plugins/amux/amux.tmux
```

Reload tmux:

```sh
tmux source-file ~/.tmux.conf
```

### Add the launcher to PATH

This is optional, but convenient:

```sh
export PATH="$HOME/.tmux/plugins/amux/bin:$PATH"
```

Then you can run:

```sh
amux
```

## Quick start

Run diagnostics:

```sh
bin/amux doctor
```

Start `amux` outside tmux:

```sh
bin/amux
```

When run outside tmux, `amux` creates or attaches to a tmux session for the current directory and opens the sidebar.

Inside an existing tmux session, the plugin automatically creates the sidebar. You can also start it manually:

```sh
bash scripts/ensure_sidebar.sh
```

Once the sidebar is visible:

- press `n` to create a new agent session
- press `Tab` to switch to the next visible session
- press `l` to load a previous Claude or Codex session
- press `i` to import or clone a selected session
- press `p` to open settings
- press `?` to view keyboard help
- press `q` to quit the sidebar

## User interface

The sidebar is intentionally small. It is designed to sit beside your active terminal panes without turning the whole workflow into a dashboard.

Typical layout:

```txt
AMUX SESSIONS

 ● CLAUDE   FILTER       QUIT
──────────────────────────────
▾ Work
  ● example_c1
    #backend
    #bugfix

  ○ codex_review
    #review

COMMANDS
 n New       l Load
 i Import    p Settings
 q Quit
```

Common symbols:

| Symbol | Meaning |
| --- | --- |
| `●` | Active session |
| `○` | Idle session |
| `⊙` | Stale session |
| `×` | Kill / close action |
| `↻` | Auto retry |
| `⇄` | Import / clone |
| `⚡` | Privileged mode |
| `✦` | Claude |
| `⎔` | Codex |
| `✧` | Gemini |
| `◈` | Devin |
| `⬢` | OpenCode |
| `·` | Plain shell |

## Keyboard shortcuts

### Navigation

| Key | Action |
| --- | --- |
| `Up` / `Down` | Move selection |
| `Tab` | Switch to next visible session |
| `Enter` | Attach / focus selected session |
| `b` | Go back from a panel |
| `Esc` | Clear input or leave current panel |
| `Ctrl-R` | Refresh sidebar state |
| `q` | Quit sidebar |
| `?` | Open help |

### Session actions

| Key | Action |
| --- | --- |
| `n` | New session |
| `l` | Load existing session |
| `m` | New from template |
| `r` | Rename selected session |
| `d` | Kill selected session |
| `,` | Kill current selected session |
| `i` | Import / clone selected session |
| `E` | Export selected session summary |
| `u` | Resurrect sessions |
| `o` | Open a shell at the selected path |

### Metadata

| Key | Action |
| --- | --- |
| `e` | Edit session note |
| `t` | Edit session tags |
| `#` | Attach tags |
| `*` | Toggle favorite |
| `z` | Toggle sleeping |

### Filters and groups

| Key | Action |
| --- | --- |
| `f` | Project filter |
| `a` | Agent / tag filter |
| `G` | Assign selected session to a group |
| `Ctrl-G` | Manage current group |

### Settings and retry

| Key | Action |
| --- | --- |
| `p` | Open settings |
| `R` | Toggle auto retry for selected session |
| `x` | Safe cleanup |

## Core workflows

### Create a session

Press `n`, choose an agent, enter a name, and confirm.

`amux` creates a tmux session or pane for the selected agent and stores metadata for the sidebar.

For Claude and supported agents, the display name is kept aligned with the tmux session name where possible.

### Switch sessions

Use `Up` and `Down` to select a visible session.

Press `Enter` to focus it.

Press `Tab` to cycle through visible sessions without opening the command menu.

If a group is collapsed or a filter hides sessions, `Tab` only cycles through the sessions currently visible in the sidebar.

### Group sessions

Groups keep related sessions together without changing the underlying tmux sessions.

Use:

- `G` to assign the selected session to a group
- `Ctrl-G` to manage the current group
- mouse or keyboard controls to collapse and expand groups

Groups are metadata. They are safe to rename, collapse, or remove without deleting the actual tmux session.

### Filter sessions

Use `f` for project filtering and `a` for agent/tag filtering.

The search panel supports:

- agent type
- tags
- dates
- session names
- descriptions and notes where metadata exists
- fuzzy matching through `rapidfuzz`

### Attach tags and notes

Use `t` or `#` to attach tags to a session.

Use `e` to edit a note.

Tags are shown under the session name. Multiple tags are displayed across multiple lines up to the UI limit, so the row remains readable.

### Load an old session

Press `l` to open the load panel.

Currently, the most complete load support is for:

- Claude CLI
- Codex CLI

The load panel shows created and updated dates where the underlying history source provides them.

For unsupported agents, the UI marks the feature as unsupported instead of showing an empty shell list.

### Import or clone a session

Select a session and press `i`.

From the import / clone flow you can:

- clone the selected session into the same agent type
- import the selected session into another supported agent type

`amux` uses its history conversion layer to translate source history into a standard representation, then creates the destination session format where supported.

### Kill a session

Select a session and press `d` or `,`.

If `confirm_kill` is enabled, `amux` asks for confirmation before killing the tmux session or pane.

### Cleanup stale sessions

Press `x` to run safe cleanup.

Cleanup is intended for stale metadata and dead tmux references. It should not delete active sessions.

## Configuration

`amux` supports global and project-level configuration.

Config locations:

| Scope | Path |
| --- | --- |
| Global | `~/.config/amux/config.json` |
| Global YAML | `~/.config/amux/config.yaml` or `config.yml` |
| Project | `.amux/config.json` |
| Project | `.amux.json` |
| Project YAML | `.amux/config.yaml`, `.amux.yaml`, `.amux.yml` |

Project config overrides global config.

Example:

```json
{
  "default_agent": "claude",
  "auto_switch_on_create": true,
  "refresh_interval": 2,
  "confirm_kill": true,
  "auto_sleep_after_hours": 12,
  "agent_flags": {
    "claude": ["--model", "sonnet"],
    "codex": ["--model", "gpt-5-codex"]
  },
  "models": {
    "claude": ["sonnet", "opus"],
    "codex": ["gpt-5-codex"]
  },
  "privileged_mode": {
    "enabled": false,
    "agents": {
      "claude": true,
      "codex": true
    }
  },
  "prompt_templates": [
    {
      "name": "Bug investigation",
      "agent": "codex",
      "prompt": "Investigate the failing behavior and propose the smallest safe fix."
    }
  ],
  "hooks": {
    "before_create": [],
    "after_create": [],
    "before_kill": [],
    "after_kill": []
  }
}
```

### Settings page

Press `p` to open the settings page.

The settings page includes:

- default agent
- per-agent models
- per-agent flags
- prompt templates
- hooks
- pane behavior
- privileged mode controls
- behavior settings such as refresh interval and kill confirmation

Model options are discovered once at startup from supported CLI commands, then cached for the running sidebar.

### Agent flags

Use `agent_flags` to add default CLI arguments when creating sessions.

Example:

```json
{
  "agent_flags": {
    "claude": ["--model", "sonnet"],
    "gemini": ["--model", "gemini-2.5-pro"]
  }
}
```

### Privileged mode

Privileged mode injects stronger agent permissions for CLIs that support them.

Current defaults:

| Agent | Privileged flag |
| --- | --- |
| Claude | `--dangerously-skip-permissions` |
| Codex | `--yolo` |

Use this carefully. See [Security notes](#security-notes).

### Hooks

Hooks let you run commands before and after important session events.

Supported hook groups include:

- `before_create`
- `after_create`
- `before_kill`
- `after_kill`

Hooks execute shell commands on your machine. Keep them explicit and reviewable.

## Session metadata

`amux` stores UI metadata separately from the agent CLI history.

Metadata can include:

- display name
- agent type
- tmux session or pane identifier
- project path
- tags
- note
- favorite state
- sleeping state
- group
- created date
- updated date
- retry state

This separation means you can rename, tag, group, and filter sessions without changing the underlying agent history.

## History conversion

The conversion layer exists so a session from one agent can become useful context for another agent.

The flow is:

1. Read source history.
2. Convert source messages into a standard `langchain-core` message representation.
3. Render destination-specific history or prompt context.
4. Create or launch the destination session.

Current conversion coverage is strongest for:

- Claude
- Codex
- Gemini prompt-style import

The conversion layer is intentionally conservative. If a target CLI requires metadata that cannot be safely generated, `amux` avoids pretending that the generated file is a native resumable session.

## Auto retry

Press `R` on a selected session to toggle retry behavior.

Claude retry support includes a built-in monitor that watches the tmux pane for rate-limit style output and sends a continuation message when it is safe to continue.

Relevant environment variables:

| Variable | Purpose |
| --- | --- |
| `AMUX_AUTO_RETRY_MESSAGE` | Message sent when retrying, defaults to `continue` |
| `AMUX_AUTO_RETRY_POLL_SECONDS` | Monitor polling interval |
| `AMUX_AUTO_RETRY_MARGIN_SECONDS` | Extra wait time after detected retry time |
| `AMUX_AUTO_RETRY_FALLBACK_SECONDS` | Fallback delay when no retry time is found |
| `AMUX_AUTO_RETRY_MAX_ATTEMPTS` | Maximum retry attempts |

Codex, Gemini, and Devin retry support uses wrapper behavior appropriate to each CLI. The exact behavior depends on how the underlying CLI reports interruptions and resume state.

## Templates

Templates let you create repeatable agent sessions from predefined prompts.

Press `m` to create from a template.

Template example:

```json
{
  "prompt_templates": [
    {
      "name": "Review current diff",
      "agent": "codex",
      "prompt": "Review the current git diff. Prioritize bugs, regressions, and missing tests."
    },
    {
      "name": "Implement ticket",
      "agent": "claude",
      "prompt": "Implement the selected ticket with focused changes and run relevant tests."
    }
  ]
}
```

## Diagnostics

Run:

```sh
bin/amux doctor
```

The doctor checks:

- tmux availability
- whether you are inside tmux
- tmux socket information
- configured agent CLI commands
- project path detection
- config file parsing
- sidebar script availability
- TUI entrypoint availability

Use this first when the sidebar does not start or an agent command is missing.

## Troubleshooting

### The sidebar does not open

Run:

```sh
bin/amux doctor
```

Then verify:

- `tmux` is installed
- Python 3.11+ is available as `python3`
- `amux.tmux` is loaded by tmux
- `scripts/ensure_sidebar.sh` is executable

### I do not see old Claude or Codex sessions

Make sure the corresponding CLI can list or resume its own sessions outside `amux`.

For Codex, test:

```sh
codex resume
```

For Claude, test the native resume command supported by your installed Claude CLI.

If the CLI cannot see the history, `amux` cannot reliably load it.

### Imported Codex history exists but does not show in the CLI

Codex requires session files to start with valid session metadata. `amux` writes destination history conservatively, but Codex CLI behavior can change between versions. Run `bin/amux doctor` and check your Codex CLI version if imported sessions fail to appear.

### Text is clipped in the sidebar

The sidebar is intentionally compact, but some panels expand when more space is needed. If a command panel or settings view is hard to read, widen the tmux pane or use fullscreen tmux zoom for that pane.

### Mouse selection does not work

Make sure tmux mouse mode is enabled:

```tmux
set -g mouse on
```

The plugin enables mouse mode when loaded, but your tmux configuration may override it later.

## Development

Clone the repository:

```sh
git clone https://github.com/ariel-zilber/amux
cd amux
```

Install dependencies:

```sh
python3 -m pip install -r requirements.txt
```

Run unit tests:

```sh
PYTHONPATH=scripts/tui python3 -m unittest discover -s scripts/tui/tests
```

Compile the TUI modules:

```sh
python3 -m py_compile scripts/tui/*.py
```

Run diagnostics from the working tree:

```sh
bin/amux doctor
```

### Working on tmux behavior

Most tmux integration work touches:

- `amux.tmux`
- `scripts/ensure_sidebar.sh`
- `scripts/tui/tmux_client.py`
- `scripts/tui/app.py`

Because tmux state is external to the Python tests, verify tmux behavior manually after changing pane creation, session attach, hooks, mouse handling, or retry monitoring.

## Project layout

```txt
.
├── .github/
│   └── ISSUE_TEMPLATE/        # GitHub issue templates
├── .gitignore                 # local cache, runtime state, and agent worktree ignores
├── CONTRIBUTING.md            # contribution setup and guidelines
├── LICENSE                    # MIT license text
├── SECURITY.md                # vulnerability reporting and security notes
├── amux.tmux                  # tmux plugin entrypoint
├── bin/
│   └── amux                   # command-line launcher and doctor entry
├── docs/
│   ├── issues/                # issue notes and bug tickets
│   └── feature-requests/      # feature design notes and roadmap tickets
├── requirements.txt           # Python runtime dependencies
├── scripts/
│   ├── ensure_sidebar.sh      # creates and maintains the tmux sidebar pane
│   └── tui/
│       ├── __main__.py        # TUI entrypoint
│       ├── app.py             # main sidebar application
│       ├── config.py          # agent definitions and symbols
│       ├── diagnostics.py     # doctor command
│       ├── history_conversion.py
│       ├── input.py
│       ├── settings.py
│       ├── tmux_client.py
│       └── tests/
└── README.md
```

## Security notes

`amux` controls local terminal sessions. It can start processes, send keys to tmux panes, and run configured hooks.

Review these features before enabling them:

- Privileged mode can disable agent approval prompts for supported CLIs.
- Auto retry can send text into an agent pane automatically.
- Hooks execute shell commands.
- Imported session context may include sensitive conversation history.
- Session metadata is stored locally and may include tags, notes, paths, and names.

Do not enable privileged mode or hooks from configuration you do not trust.

## Roadmap

Near-term improvement areas:

- stronger Gemini native resume support
- fuller Devin history import support
- more reliable cross-agent conversion validation
- richer template variables
- import previews before creating destination sessions
- better terminal width adaptation for dense panels
- optional screenshots or asciinema demo for the public README
- packaging for easier install outside TPM

The `docs/feature-requests/` directory contains design notes and candidate features. Some files are historical tickets from development, so treat them as planning material rather than guaranteed behavior.

## Contributing

Contributions are welcome.

Read [CONTRIBUTING.md](CONTRIBUTING.md) for local setup, test commands, and pull request guidelines.

Good first areas:

- agent history parsers
- CLI model discovery
- tmux integration tests
- terminal UI polish
- documentation
- config examples

Before opening a pull request:

1. Run the unit tests.
2. Run `bin/amux doctor`.
3. Manually verify any changed tmux behavior.
4. Keep UI changes compact and keyboard friendly.
5. Document any new config keys or shortcuts.

## License

[MIT](LICENSE)
