#!/usr/bin/env bash

CURRENT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
TUI_PATH="$CURRENT_DIR/tui.py"

# Check if a sidebar pane already exists in the current window
# We look for a pane with the @amux_sidebar option set
SIDEBAR_PANE=$(tmux list-panes -F "#{pane_id} #{@amux_sidebar}" | grep " 1" | awk '{print $1}')

if [ -z "$SIDEBAR_PANE" ]; then
    # Create the sidebar pane: horizontal split, on the left, 30 columns, don't focus
    # We use -P and -F to get the new pane's ID immediately
    NEW_PANE_ID=$(tmux split-window -h -b -l 30 -d -P -F "#{pane_id}" "python3 $TUI_PATH")
    
    # Set the @amux_sidebar option to 1 so we can find it later
    tmux set-option -p -t "$NEW_PANE_ID" @amux_sidebar 1
fi
