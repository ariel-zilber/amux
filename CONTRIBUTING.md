# Contributing to amux

Thanks for taking the time to improve `amux`.

This project is a tmux plugin and Python terminal UI. The most useful contributions are small, focused changes that keep the workflow fast, keyboard friendly, and predictable.

## Local setup

Clone the repository:

```sh
git clone https://github.com/ariel-zilber/amux
cd amux
```

Install dependencies:

```sh
python3 -m pip install -r requirements.txt
```

Run diagnostics:

```sh
bin/amux doctor
```

## Tests

Run the unit test suite:

```sh
PYTHONPATH=scripts/tui python3 -m unittest discover -s scripts/tui/tests
```

Compile the Python modules:

```sh
python3 -m py_compile scripts/tui/*.py
```

If you change tmux pane creation, hooks, mouse handling, session attach, or retry behavior, also test manually inside tmux.

## Pull request guidelines

- Keep changes scoped to one behavior or one small feature.
- Prefer the existing TUI patterns over new abstractions.
- Add or update tests for behavior changes.
- Update `README.md` or `docs/` when adding config keys, shortcuts, or user-visible behavior.
- Avoid committing local runtime state from `.amux/`, `.claude/`, `.codex/`, `.gemini/`, or `.devin/`.

## UI guidelines

`amux` should stay minimal. Before adding a new control or panel, check whether the same workflow can be handled by an existing command, shortcut, or compact menu.

Good UI changes:

- improve text clarity
- reduce repeated labels
- preserve keyboard flow
- make mouse behavior match keyboard behavior
- keep narrow terminals usable

Risky UI changes:

- adding large dashboards
- hiding important state behind too many panels
- making common actions require more steps
- changing existing shortcuts without a strong reason

## Reporting bugs

When reporting a bug, include:

- operating system
- tmux version
- Python version
- agent CLI and version, if relevant
- output from `bin/amux doctor`
- steps to reproduce
- expected behavior
- actual behavior

Screenshots or terminal recordings are useful for UI bugs.
