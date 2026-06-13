#!/usr/bin/env bash
set -euo pipefail

CURRENT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
TUI_DIR="$CURRENT_DIR/tui"
ENSURE_SELF="$CURRENT_DIR/ensure_sidebar.sh"
TARGET_WINDOW="${1:-}"

install_hooks() {
    local hook_cmd="run-shell '$ENSURE_SELF \"#{window_id}\"'"
    tmux set-hook -g client-attached        "$hook_cmd"
    tmux set-hook -g client-session-changed "$hook_cmd"
    tmux set-hook -g after-new-window       "$hook_cmd"
    tmux set-hook -g window-pane-changed    "$hook_cmd"
}

session_exists() {
    local session_name="$1"
    tmux list-sessions -F "#{session_name}" 2>/dev/null | grep -Fx -- "$session_name" >/dev/null
}

bootstrap_session_name() {
    local base name
    base="${AMUX_BOOTSTRAP_SESSION:-$(basename "${PWD:-}")}"
    [ -n "$base" ] || base="amux"
    name="$(printf '%s' "$base" | tr -c '[:alnum:]_.-' '_')"
    [ -n "$name" ] || name="amux"
    printf '%s\n' "$name"
}

new_bootstrap_session() {
    local cols lines
    local session_name
    session_name="${1:-$(bootstrap_session_name)}"
    cols="$(tput cols 2>/dev/null || true)"
    lines="$(tput lines 2>/dev/null || true)"
    if [[ "$cols" =~ ^[0-9]+$ && "$lines" =~ ^[0-9]+$ && "$cols" -gt 0 && "$lines" -gt 0 ]]; then
        tmux new-session -d -s "$session_name" -x "$cols" -y "$lines"
    else
        tmux new-session -d -s "$session_name"
    fi
    tmux set-option -q -t "$session_name" @amux_internal 1
}

# ── Outside-tmux bootstrap ───────────────────────────────────────────────────
# When invoked from a plain terminal (not from inside a tmux session or hook),
# start the server and attach.  The client-attached hook will then re-invoke
# this script from within the proper tmux context.
if [ -z "${TMUX:-}" ] && [ -z "$TARGET_WINDOW" ]; then
    BOOTSTRAP_SESSION_NAME="$(bootstrap_session_name)"
    if ! tmux info &>/dev/null 2>&1; then
        new_bootstrap_session "$BOOTSTRAP_SESSION_NAME"
    elif ! session_exists "$BOOTSTRAP_SESSION_NAME"; then
        new_bootstrap_session "$BOOTSTRAP_SESSION_NAME"
    fi
    tmux set-option -q -t "$BOOTSTRAP_SESSION_NAME" @amux_internal 1
    install_hooks
    tmux set-option -g mouse on
    exec tmux attach-session -t "$BOOTSTRAP_SESSION_NAME"
fi

# ── Inside-tmux: ensure the sidebar pane exists ──────────────────────────────
if [ -z "$TARGET_WINDOW" ]; then
    TARGET_WINDOW="$(tmux display-message -p "#{window_id}" 2>/dev/null || true)"
fi

if [ -z "$TARGET_WINDOW" ]; then
    exit 0
fi

SIDEBAR_PANE=$(tmux list-panes -t "$TARGET_WINDOW" -F "#{pane_id} #{@amux_sidebar}" | awk '/ 1$/{print $1; exit}')

if [ -z "$SIDEBAR_PANE" ]; then
    ACTIVE_PANE="$(tmux display-message -p -t "$TARGET_WINDOW" "#{pane_id}" 2>/dev/null || true)"
    PANE_PATH="$(tmux display-message -p -t "$TARGET_WINDOW" "#{pane_current_path}" 2>/dev/null || true)"

    SPLIT_CMD=(tmux split-window -h -b -l 30 -d -t "$TARGET_WINDOW")
    if [ -n "$PANE_PATH" ]; then
        SPLIT_CMD+=(-c "$PANE_PATH")
    fi
    SPLIT_CMD+=(-P -F "#{pane_id}" "python3 \"$TUI_DIR\"")

    NEW_PANE_ID="$("${SPLIT_CMD[@]}")"
    tmux set-option -p -t "$NEW_PANE_ID" @amux_sidebar 1

    if [ -n "$ACTIVE_PANE" ]; then
        tmux select-pane -t "$ACTIVE_PANE" 2>/dev/null || true
    fi
fi
