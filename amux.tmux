#!/usr/bin/env bash

CURRENT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Set up hooks to ensure the sidebar is always present
tmux set-hook -g client-attached "run-shell '$CURRENT_DIR/scripts/ensure_sidebar.sh'"
tmux set-hook -g client-session-changed "run-shell '$CURRENT_DIR/scripts/ensure_sidebar.sh'"
tmux set-hook -g after-new-window "run-shell '$CURRENT_DIR/scripts/ensure_sidebar.sh'"
tmux set-hook -g window-pane-changed "run-shell '$CURRENT_DIR/scripts/ensure_sidebar.sh'"

# Enable mouse support for sidebar interaction
tmux set-option -g mouse on

# Also run it once immediately
tmux run-shell "$CURRENT_DIR/scripts/ensure_sidebar.sh"
