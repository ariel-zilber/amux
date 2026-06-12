# amux: Tmux Sidebar Session Manager

`amux` is a tmux plugin that provides a persistent left sidebar for managing and creating sessions with ease.

## Features
- **Always-on Sidebar**: Automatically attaches a sidebar to every window.
- **Visual Session List**: See all active sessions by name.
- **Easy Creation**: Click the `[+] New Session` button (or press `n`) to create a new session.
- **Mandatory Naming**: Ensures every session has a name upon creation.
- **Mouse Support**: Switch sessions instantly with a mouse click.

## Installation

### Via Tmux Plugin Manager (TPM)
Add this line to your `.tmux.conf`:
```tmux
set -g @plugin 'your-username/amux'
```
Then press `prefix + I` to install.

### Manual Installation
Clone the repository and add this to your `.tmux.conf`:
```tmux
run-shell /path/to/amux/amux.tmux
```

## Usage
- The sidebar will appear on the left (30 columns wide).
- **Mouse**: Click on a session name to switch to it. Click `[+] New Session` to create a new one.
- **Keyboard (while sidebar is focused)**:
  - `n`: Create new session.
  - `q`: Exit the sidebar script (it will automatically respawn on the next hook trigger).
