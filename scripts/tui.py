import curses
import subprocess
import time
import sys
import random
import string

# UI Constants
COLOR_ACCENT = 1  # Selection / Highlight
COLOR_DIM = 2     # Borders / Less important text
COLOR_SUCCESS = 3 # Active session
COLOR_SESSION = 4 # Session name
COLOR_HEADER = 5  # Headers
COLOR_DANGER = 6  # Red for kill icon
COLOR_AI = 7      # Cyan for AI CLIs

ICONS = {
    "session": " ≡ ",
    "active": " ● ",
    "idle": " ○ ",
    "new": " [+] ",
    "kill": " × ",
    "claude": " (C) ",
    "codex": " (X) ",
    "opencode": " (O) ",
    "ai": " (A) ",
}

_session_type_cache = {}

def get_session_type(session_name):
    if session_name in _session_type_cache:
        return _session_type_cache[session_name]
    try:
        win_output = subprocess.check_output(["tmux", "list-windows", "-t", session_name, "-F", "#{window_name}"]).decode("utf-8")
        if "claude" in win_output.lower():
            _session_type_cache[session_name] = "claude"
            return "claude"
        if "codex" in win_output.lower():
            _session_type_cache[session_name] = "codex"
            return "codex"
        if "opencode" in win_output.lower():
            _session_type_cache[session_name] = "opencode"
            return "opencode"

        pane_pids = subprocess.check_output(["tmux", "list-panes", "-t", session_name, "-F", "#{pane_pid}"]).decode("utf-8").strip().split("\n")
        tree_output = subprocess.check_output(["ps", "-ao", "ppid,args"]).decode("utf-8")

        for ppid in pane_pids:
            if not ppid:
                continue
            for line in tree_output.split("\n"):
                if line.strip().startswith(ppid) or f" {ppid} " in line:
                    lower_line = line.lower()
                    if "claude" in lower_line:
                        _session_type_cache[session_name] = "claude"
                        return "claude"
                    if "codex" in lower_line:
                        _session_type_cache[session_name] = "codex"
                        return "codex"
                    if "opencode" in lower_line:
                        _session_type_cache[session_name] = "opencode"
                        return "opencode"
                    if "anthropic" in lower_line:
                        _session_type_cache[session_name] = "claude"
                        return "claude"

        _session_type_cache[session_name] = None
        return None
    except Exception:
        return None

def get_sessions():
    try:
        current_session = subprocess.check_output(["tmux", "display-message", "-p", "#{session_name}"]).decode("utf-8").strip()

        output = subprocess.check_output(["tmux", "list-sessions", "-F", "#{session_name} #{session_attached}"]).decode("utf-8")
        sessions = []
        for line in output.strip().split("\n"):
            parts = line.split()
            if len(parts) >= 2:
                name = parts[0]
                attached = parts[1] == "1"
                sessions.append({
                    "name": name,
                    "attached": attached,
                    "is_current": name == current_session,
                    "type": get_session_type(name)
                })
        return sessions
    except Exception:
        return []

def switch_session(name):
    subprocess.run(["tmux", "switch-client", "-t", name])

def kill_session(name):
    _session_type_cache.pop(name, None)
    subprocess.run(["tmux", "kill-session", "-t", name])

def rename_session(old_name, new_name):
    cached = _session_type_cache.pop(old_name, None)
    if cached is not None:
        _session_type_cache[new_name] = cached
    subprocess.run(["tmux", "rename-session", "-t", old_name, new_name])

def create_temp_session():
    suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
    tmp_name = f"tmp-{suffix}"
    subprocess.run(["tmux", "new-session", "-d", "-s", tmp_name])
    return tmp_name

def init_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(COLOR_ACCENT, 153, -1)
    curses.init_pair(COLOR_DIM, 242, -1)
    curses.init_pair(COLOR_SUCCESS, 114, -1)
    curses.init_pair(COLOR_SESSION, 252, -1)
    curses.init_pair(COLOR_HEADER, 141, -1)
    curses.init_pair(COLOR_DANGER, 196, -1)
    curses.init_pair(COLOR_AI, 81, -1)

def draw_header(stdscr, width):
    stdscr.attron(curses.color_pair(COLOR_HEADER) | curses.A_BOLD)
    header = " AMUX SESSION MANAGER "
    stdscr.addstr(0, max(0, (width - len(header)) // 2), header[:width])
    stdscr.attroff(curses.color_pair(COLOR_HEADER) | curses.A_BOLD)

    stdscr.attron(curses.color_pair(COLOR_DIM))
    stdscr.addstr(1, 0, "━" * width)
    stdscr.attroff(curses.color_pair(COLOR_DIM))

def draw_footer(stdscr, width, msg=""):
    stdscr.attron(curses.color_pair(COLOR_DIM))
    stdscr.addstr(curses.LINES - 2, 0, "━" * width)
    stdscr.attroff(curses.color_pair(COLOR_DIM))

    if msg:
        stdscr.addstr(curses.LINES - 1, 0, msg[:width-1])
    else:
        stdscr.attron(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
        stdscr.addstr(curses.LINES - 1, 1, " QUIT ")
        stdscr.attroff(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)

        stdscr.addstr(curses.LINES - 1, 8, " [n] New ")

def get_input(stdscr, prompt, width):
    stdscr.nodelay(False)
    stdscr.move(curses.LINES - 1, 0)
    stdscr.clrtoeol()
    stdscr.attron(curses.color_pair(COLOR_ACCENT) | curses.A_BOLD)
    stdscr.addstr(curses.LINES - 1, 0, prompt)
    stdscr.attroff(curses.color_pair(COLOR_ACCENT) | curses.A_BOLD)

    curses.echo()
    curses.curs_set(1)
    try:
        input_data = stdscr.getstr(curses.LINES - 1, len(prompt), 20)
        input_str = input_data.decode("utf-8")
    except Exception:
        input_str = ""
    finally:
        curses.noecho()
        curses.curs_set(0)
        stdscr.nodelay(True)
    return input_str.strip()

def confirm_action(stdscr, prompt, width):
    stdscr.nodelay(False)
    stdscr.move(curses.LINES - 1, 0)
    stdscr.clrtoeol()
    stdscr.attron(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
    stdscr.addstr(curses.LINES - 1, 0, (prompt + " (y/n)")[:width-1])
    stdscr.attroff(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
    stdscr.refresh()

    result = False
    while True:
        ch = stdscr.getch()
        if ch == ord('y') or ch == ord('Y'):
            result = True
            break
        if ch == ord('n') or ch == ord('N') or ch == 27:
            result = False
            break

    stdscr.nodelay(True)
    return result

def main(stdscr):
    init_colors()
    curses.curs_set(0)
    curses.mousemask(curses.ALL_MOUSE_EVENTS | curses.REPORT_MOUSE_POSITION)
    stdscr.nodelay(True)
    stdscr.keypad(True)

    last_update = 0
    sessions = []
    error_msg = ""
    error_time = 0
    running = True

    current_session = subprocess.check_output(["tmux", "display-message", "-p", "#{session_name}"]).decode("utf-8").strip()
    needs_naming = current_session.startswith("tmp-")

    while running:
        width = curses.COLS
        height = curses.LINES
        now = time.time()

        if now - last_update > 1.5:
            sessions = get_sessions()
            last_update = now
            current_session = next((s["name"] for s in sessions if s["is_current"]), current_session)
            needs_naming = current_session.startswith("tmp-")

        if error_msg and now - error_time > 2:
            error_msg = ""

        stdscr.erase()
        draw_header(stdscr, width)

        new_btn = ICONS["new"]
        stdscr.attron(curses.color_pair(COLOR_ACCENT))
        stdscr.addstr(2, 0, new_btn)
        stdscr.attroff(curses.color_pair(COLOR_ACCENT))

        for i, session in enumerate(sessions):
            y = i + 4
            if y >= height - 2:
                break

            icon = ICONS["active"] if session["attached"] else ICONS["idle"]
            icon_color = COLOR_SUCCESS if session["attached"] else COLOR_DIM

            stdscr.attron(curses.color_pair(icon_color))
            stdscr.addstr(y, 1, icon)
            stdscr.attroff(curses.color_pair(icon_color))

            name_attr = curses.A_BOLD if session["attached"] else curses.A_NORMAL
            name_color = COLOR_ACCENT if session["attached"] else COLOR_SESSION

            display_name = session["name"]
            if session["type"]:
                badge = ICONS.get(session["type"], ICONS["ai"])
                stdscr.attron(curses.color_pair(COLOR_AI) | curses.A_BOLD)
                stdscr.addstr(y, 4, badge)
                stdscr.attroff(curses.color_pair(COLOR_AI) | curses.A_BOLD)
                stdscr.attron(curses.color_pair(name_color) | name_attr)
                stdscr.addstr(y, 4 + len(badge), display_name[:width-10-len(badge)])
                stdscr.attroff(curses.color_pair(name_color) | name_attr)
            else:
                stdscr.attron(curses.color_pair(name_color) | name_attr)
                stdscr.addstr(y, 5, display_name[:width-10])
                stdscr.attroff(curses.color_pair(name_color) | name_attr)

            kill_color = COLOR_DIM if session["is_current"] else COLOR_DANGER
            stdscr.attron(curses.color_pair(kill_color))
            stdscr.addstr(y, width - 4, ICONS["kill"])
            stdscr.attroff(curses.color_pair(kill_color))

        if needs_naming:
            error_msg = " ! Name this session"

        draw_footer(stdscr, width, error_msg)
        stdscr.refresh()

        try:
            ch = stdscr.getch()
        except KeyboardInterrupt:
            running = False
            continue

        if needs_naming:
            name = get_input(stdscr, " Name: ", width)
            if name:
                if any(s["name"] == name for s in sessions):
                    error_msg = " ! Name exists"
                    error_time = time.time()
                else:
                    rename_session(current_session, name)
                    needs_naming = False
                    sessions = get_sessions()
            continue

        if ch == ord('q'):
            running = False
        elif ch == curses.KEY_MOUSE:
            try:
                _, x, y, _, bstate = curses.getmouse()
                if bstate & (curses.BUTTON1_PRESSED | curses.BUTTON1_RELEASED | curses.BUTTON1_CLICKED):
                    if y == 2:
                        tmp_name = create_temp_session()
                        switch_session(tmp_name)
                    elif y == height - 1:
                        if 0 <= x <= 8:
                            running = False
                    elif 4 <= y < len(sessions) + 4:
                        idx = y - 4
                        session_metadata = sessions[idx]
                        session_name = session_metadata["name"]
                        if x >= width - 6:
                            if session_metadata["is_current"]:
                                error_msg = " ! Cannot kill current session"
                                error_time = time.time()
                            else:
                                if confirm_action(stdscr, f" Kill {session_name}?", width):
                                    kill_session(session_name)
                                    sessions = get_sessions()
                        else:
                            switch_session(session_name)
                            sessions = get_sessions()
            except Exception:
                pass
        elif ch == ord('n'):
            tmp_name = create_temp_session()
            switch_session(tmp_name)

        time.sleep(0.05)

if __name__ == "__main__":
    curses.wrapper(main)
