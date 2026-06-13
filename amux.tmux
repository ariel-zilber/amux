#!/usr/bin/env bash

CURRENT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
ENSURE_CMD="run-shell '$CURRENT_DIR/scripts/ensure_sidebar.sh \"#{window_id}\"'"

# Set up hooks to ensure the sidebar is always present
tmux set-hook -g client-attached "$ENSURE_CMD"
tmux set-hook -g client-session-changed "$ENSURE_CMD"
tmux set-hook -g after-new-window "$ENSURE_CMD"
tmux set-hook -g window-pane-changed "$ENSURE_CMD"

# Enable mouse support for sidebar interaction
tmux set-option -g mouse on

# Also run it once immediately
tmux run-shell "$CURRENT_DIR/scripts/ensure_sidebar.sh \"#{window_id}\""
