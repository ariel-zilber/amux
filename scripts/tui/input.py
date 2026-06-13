import curses
import datetime as _dt
import os
import re
from pathlib import Path

try:
    from rapidfuzz import fuzz as _rapidfuzz
except ImportError:
    _rapidfuzz = None

from config import (
    AGENTS, COLOR_DANGER, COLOR_DIM, COLOR_HL, COLOR_PRIMARY,
    COLOR_SUCCESS, ICONS,
)

# ── Creation form ─────────────────────────────────────────────────────────────

# Rows (below the divider at row 3)
_R_HEADER  = 4
_R_ALABEL  = 5
_R_AGENTS  = 6                        # one row per agent starting here
_R_NLABEL  = _R_AGENTS + len(AGENTS) + 1
_R_NAME    = _R_NLABEL + 1
_R_ERROR   = _R_NAME   + 1
_R_BUTTONS = _R_ERROR  + 2

_NAME_MAX         = 20
_NAME_FIELD_INNER = _NAME_MAX         # visible chars inside [ … ]
_CONFIRM_X        = 1
_CANCEL_X         = 12
_SESSION_LIST_ROW = 8
_SESSION_ROW_HEIGHT = 3
BACK              = "__amux_back__"
CLONE             = "__amux_clone__"
NEW_GROUP         = "__amux_new_group__"
UNGROUPED         = "__amux_ungrouped__"
_MIN_FUZZY_SCORE  = 70
_DATE_FILTER_MODES = ("all", "today", "yesterday", "7d", "30d")
_DATE_TOKEN_RE    = re.compile(
    r"^(?:(date|on|after|before|from|to|since|until):)?(\d{4}-\d{2}-\d{2})$",
    re.IGNORECASE,
)
_DAYS_TOKEN_RE    = re.compile(
    r"^(?:days|last|within):(\d{1,4})d?$",
    re.IGNORECASE,
)


def _pill_bounds(x: int, text: str) -> tuple[int, int]:
    return x, x + len(f" {text} ")


def _inside_pill(mx: int, x: int, text: str) -> bool:
    start, end = _pill_bounds(x, text)
    return start <= mx < end


def _is_resize(ch: int) -> bool:
    key_resize = getattr(curses, "KEY_RESIZE", None)
    return key_resize is not None and ch == key_resize


def _refresh_terminal_size(stdscr: "curses._CursesWindow") -> None:
    update = getattr(curses, "update_lines_cols", None)
    if update:
        try:
            update()
        except Exception:
            pass
    for method_name in ("clear", "redrawwin"):
        method = getattr(stdscr, method_name, None)
        if method:
            try:
                method()
            except Exception:
                pass


def _panel_width(stdscr: "curses._CursesWindow", fallback: int) -> int:
    try:
        size = stdscr.getmaxyx()
        if isinstance(size, tuple) and len(size) >= 2 and isinstance(size[1], int):
            return max(1, size[1])
    except Exception:
        pass
    return max(1, fallback)


def _visible_text_window(value: str, cursor_pos: int, width: int) -> tuple[str, int]:
    width = max(1, width)
    cursor_pos = max(0, min(len(value), cursor_pos))
    if cursor_pos <= width:
        start = 0
    else:
        start = cursor_pos - width
    start = min(start, max(0, len(value) - width))
    return value[start:start + width], start


def _search_cursor_from_mouse(
    mx: int,
    prompt: str,
    query: str,
    cursor_pos: int,
    query_width: int,
) -> int:
    _visible, start = _visible_text_window(query, cursor_pos, query_width)
    offset = max(0, mx - (1 + len(prompt)))
    return min(len(query), start + offset)


def _new_form_layout(agent_idx: int) -> dict[str, int]:
    max_agent_rows = max(1, curses.LINES - _R_AGENTS - 6)
    visible_agent_count = min(len(AGENTS), max_agent_rows)
    agent_scroll = _scroll_offset_for_selection(
        agent_idx,
        0,
        len(AGENTS),
        visible_agent_count,
    )
    name_label_row = _R_AGENTS + visible_agent_count + 1
    return {
        "agent_scroll": agent_scroll,
        "agent_count": visible_agent_count,
        "name_label": name_label_row,
        "name": name_label_row + 1,
        "error": name_label_row + 2,
        "buttons": name_label_row + 4,
    }


def _draw_form(
    stdscr: "curses._CursesWindow",
    width: int,
    agent_idx: int,
    name: str,
    focus: str,
    error: str,
) -> None:
    from renderer import draw_pill

    layout = _new_form_layout(agent_idx)
    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    # ── Header ──────────────────────────────────────────────────────
    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_HEADER, 0, "─" * width)
        stdscr.addstr(_R_HEADER, 1, " NEW SESSION ")
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    # ── Agent list ───────────────────────────────────────────────────
    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_ALABEL, 1, "AGENT")
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    if layout["agent_count"] < len(AGENTS):
        start = layout["agent_scroll"] + 1
        end = layout["agent_scroll"] + layout["agent_count"]
        try:
            stdscr.addstr(
                _R_ALABEL,
                max(8, width - 12),
                f"{start}-{end}/{len(AGENTS)}"[:max(0, width - max(8, width - 12) - 1)],
            )
        except curses.error:
            pass

    for visible_idx, i in enumerate(
        range(layout["agent_scroll"], layout["agent_scroll"] + layout["agent_count"])
    ):
        agent = AGENTS[i]
        y      = _R_AGENTS + visible_idx
        is_sel = (i == agent_idx)

        # Highlight entire row for selected agent
        if is_sel:
            stdscr.attron(curses.color_pair(COLOR_HL))
            try:
                stdscr.addstr(y, 0, " " * width)
            except curses.error:
                pass

        # Agent icon in its own colour
        stdscr.attron(curses.color_pair(agent["color"]) |
                      (curses.A_BOLD if is_sel else curses.A_NORMAL))
        try:
            stdscr.addstr(y, 2, ICONS[agent["icon"]])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(agent["color"]))

        # Agent name
        attr = curses.A_BOLD if is_sel else curses.A_NORMAL
        try:
            stdscr.addstr(y, 4, agent["name"], attr)
        except curses.error:
            pass

        if is_sel:
            stdscr.attroff(curses.color_pair(COLOR_HL))

    # ── Name input ───────────────────────────────────────────────────
    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(layout["name_label"], 1, "NAME")
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    name_color = COLOR_PRIMARY if focus == "name" else COLOR_DIM
    stdscr.attron(curses.color_pair(name_color) | curses.A_BOLD)
    try:
        inner = name[:_NAME_FIELD_INNER].ljust(_NAME_FIELD_INNER)
        stdscr.addstr(layout["name"], 1, f"[{inner}]")
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(name_color) | curses.A_BOLD)

    # ── Error ────────────────────────────────────────────────────────
    if error:
        stdscr.attron(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
        try:
            stdscr.addstr(layout["error"], 1, f"! {error}"[:width - 2])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)

    # ── Buttons ──────────────────────────────────────────────────────
    draw_pill(stdscr, layout["buttons"], _CONFIRM_X, "CONFIRM", COLOR_SUCCESS,
              bold=True, reverse=(focus == "confirm"))
    draw_pill(stdscr, layout["buttons"], _CANCEL_X,  "CANCEL",  COLOR_DANGER,
              bold=True, reverse=(focus == "cancel"))

    # Text cursor inside name field
    if focus == "name":
        curses.curs_set(1)
        try:
            stdscr.move(layout["name"], 2 + len(name[:_NAME_FIELD_INNER]))
        except curses.error:
            pass
    else:
        curses.curs_set(0)

    stdscr.refresh()


def _validate(name: str, existing: list[dict]) -> str:
    if not name.strip():
        return "NAME REQUIRED"
    if any(s["name"] == name.strip() for s in existing):
        return "ALREADY EXISTS"
    return ""


def _is_primary_click(bstate: int) -> bool:
    primary = (
        curses.BUTTON1_PRESSED |
        curses.BUTTON1_RELEASED |
        curses.BUTTON1_CLICKED
    )
    return bool(bstate & primary)


def _is_wheel_up(bstate: int) -> bool:
    return bool(bstate & getattr(curses, "BUTTON4_PRESSED", 0))


def _is_wheel_down(bstate: int) -> bool:
    button5 = getattr(curses, "BUTTON5_PRESSED", 0)
    if button5:
        return bool(bstate & button5)
    # Some curses builds expose only button 4. In those builds tmux/ncurses can
    # still report downward wheel motion as the release side of button 4.
    return bool(bstate & getattr(curses, "BUTTON4_RELEASED", 0))


def _is_enter(ch: int) -> bool:
    key_enter = getattr(curses, "KEY_ENTER", None)
    return ch in (10, 13) or (key_enter is not None and ch == key_enter)


def _is_backspace(ch: int) -> bool:
    key_backspace = getattr(curses, "KEY_BACKSPACE", None)
    return ch in (127, 8) or (key_backspace is not None and ch == key_backspace)


def get_session_name(
    stdscr: "curses._CursesWindow",
    prompt: str,
    width: int,
    existing_sessions: list[dict],
) -> str | None:
    error = ""
    while True:
        label = prompt if not error else f"{prompt}{error}: "
        name = get_text_input(
            stdscr,
            label,
            width,
            max_len=_NAME_MAX,
            allow_empty=True,
        )
        if name is None:
            return None
        error = _validate(name, existing_sessions)
        if not error:
            return name


def get_text_input(
    stdscr: "curses._CursesWindow",
    prompt: str,
    width: int,
    *,
    initial: str = "",
    max_len: int = 160,
    allow_empty: bool = True,
) -> str | None:
    stdscr.nodelay(False)
    value = initial[:max_len]
    cursor_pos = len(value)
    scroll_offset = 0

    while True:
        width = _panel_width(stdscr, width)
        stdscr.move(curses.LINES - 1, 0)
        stdscr.clrtoeol()
        visible_width = max(1, width - len(prompt) - 1)
        if cursor_pos < scroll_offset:
            scroll_offset = cursor_pos
        elif cursor_pos > scroll_offset + visible_width:
            scroll_offset = cursor_pos - visible_width
        max_offset = max(0, len(value) - visible_width)
        scroll_offset = max(0, min(scroll_offset, max_offset))
        visible = value[scroll_offset:scroll_offset + visible_width]
        stdscr.attron(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
        try:
            stdscr.addstr(curses.LINES - 1, 0, prompt[:width])
            stdscr.addstr(curses.LINES - 1, min(len(prompt), width - 1), visible)
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
        curses.curs_set(1)
        try:
            stdscr.move(
                curses.LINES - 1,
                min(width - 1, len(prompt) + cursor_pos - scroll_offset),
            )
        except curses.error:
            pass
        stdscr.refresh()

        ch = stdscr.getch()
        if _is_resize(ch):
            width = _panel_width(stdscr, width)
            _refresh_terminal_size(stdscr)
            continue
        if ch == 27:
            result = None
            break
        if _is_enter(ch):
            stripped = value.strip()
            result = stripped if (stripped or allow_empty) else None
            break
        if ch == curses.KEY_LEFT:
            cursor_pos = max(0, cursor_pos - 1)
            continue
        if ch == curses.KEY_RIGHT:
            cursor_pos = min(len(value), cursor_pos + 1)
            continue
        if _is_backspace(ch):
            if cursor_pos > 0:
                value = value[:cursor_pos - 1] + value[cursor_pos:]
                cursor_pos -= 1
            continue
        if 32 <= ch <= 126 and len(value) < max_len:
            value = value[:cursor_pos] + chr(ch) + value[cursor_pos:]
            cursor_pos += 1

    curses.curs_set(0)
    stdscr.nodelay(True)
    return result


def get_new_session_form(
    stdscr: "curses._CursesWindow",
    width: int,
    initial_agent_idx: int,
    existing_sessions: list[dict],
) -> tuple[str, str] | None:
    """
    Combined creation form with an agent list, name input, and Confirm/Cancel.
    Returns (agent_id, name) or None if cancelled.
    The two sections are independent; Tab / arrows / mouse navigate freely.
    """
    stdscr.nodelay(False)
    agent_idx = initial_agent_idx
    name      = ""
    focus     = "name"    # start in name so typing works immediately
    error     = ""

    while True:
        width = _panel_width(stdscr, width)
        _draw_form(stdscr, width, agent_idx, name, focus, error)
        ch = stdscr.getch()
        if _is_resize(ch):
            width = _panel_width(stdscr, width)
            _refresh_terminal_size(stdscr)
            continue

        # ── Global ────────────────────────────────────────────────────
        if ch == 27:
            name = None
            break

        # ── Mouse ─────────────────────────────────────────────────────
        if ch == curses.KEY_MOUSE:
            try:
                _, mx, my, _, bstate = curses.getmouse()
                layout = _new_form_layout(agent_idx)
                if _is_primary_click(bstate):
                    if _R_AGENTS <= my < _R_AGENTS + layout["agent_count"]:
                        agent_idx = layout["agent_scroll"] + my - _R_AGENTS
                        error = ""
                    elif my == layout["name"]:
                        focus = "name"
                        error = ""
                    elif my == layout["buttons"]:
                        if _inside_pill(mx, _CONFIRM_X, "CONFIRM"):
                            error = _validate(name, existing_sessions)
                            if not error:
                                break
                        elif _inside_pill(mx, _CANCEL_X, "CANCEL"):
                            name = None
                            break
            except Exception:
                pass
            continue

        # ── Tab cycles focus between name / confirm / cancel ──────────
        if ch == ord("\t"):
            order = ["name", "confirm", "cancel"]
            f = focus if focus in order else "name"
            focus = order[(order.index(f) + 1) % len(order)]
            error = ""
            continue

        # ── Arrow keys always navigate the agent list ─────────────────
        if ch == curses.KEY_UP:
            agent_idx = (agent_idx - 1) % len(AGENTS)
            error = ""
            continue
        if ch == curses.KEY_DOWN:
            agent_idx = (agent_idx + 1) % len(AGENTS)
            error = ""
            continue

        # ── Name field ────────────────────────────────────────────────
        if focus == "name":
            if _is_backspace(ch):
                name  = name[:-1];  error = ""
            elif _is_enter(ch):
                focus = "confirm"
            elif 32 <= ch <= 126 and len(name) < _NAME_MAX:
                name += chr(ch);    error = ""

        # ── Confirm ───────────────────────────────────────────────────
        elif focus == "confirm":
            if _is_enter(ch):
                error = _validate(name, existing_sessions)
                if not error:
                    break

        # ── Cancel ────────────────────────────────────────────────────
        elif focus == "cancel":
            if _is_enter(ch):
                name = None
                break

    curses.curs_set(0)
    stdscr.nodelay(True)

    if name is None:
        return None
    stripped = name.strip()
    return (AGENTS[agent_idx]["id"], stripped) if stripped else None


# ── Load-session forms ───────────────────────────────────────────────────────

def _draw_agent_choice_form(
    stdscr: "curses._CursesWindow",
    width: int,
    title: str,
    agent_idx: int,
    focus: str,
    agents: list[dict] | None = None,
) -> None:
    from renderer import draw_pill

    agents = agents or AGENTS
    layout = _agent_choice_layout(agent_idx, agents)
    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_HEADER, 0, "─" * width)
        stdscr.addstr(_R_HEADER, 1, title[:max(0, width - 2)])
        stdscr.addstr(_R_ALABEL, 1, "AGENT")
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    if layout["agent_count"] < len(agents):
        start = layout["agent_scroll"] + 1
        end = layout["agent_scroll"] + layout["agent_count"]
        try:
            stdscr.addstr(
                _R_ALABEL,
                max(8, width - 12),
                f"{start}-{end}/{len(agents)}"[:max(0, width - max(8, width - 12) - 1)],
                curses.A_BOLD,
            )
        except curses.error:
            pass

    for visible_idx, i in enumerate(
        range(layout["agent_scroll"], layout["agent_scroll"] + layout["agent_count"])
    ):
        agent = agents[i]
        y = _R_AGENTS + visible_idx
        is_sel = i == agent_idx
        if is_sel:
            stdscr.attron(curses.color_pair(COLOR_HL))
            try:
                stdscr.addstr(y, 0, " " * width)
            except curses.error:
                pass

        stdscr.attron(curses.color_pair(agent["color"]) | (curses.A_BOLD if is_sel else 0))
        try:
            stdscr.addstr(y, 2, ICONS[agent["icon"]])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(agent["color"]))

        try:
            stdscr.addstr(y, 4, agent["name"], curses.A_BOLD if is_sel else curses.A_NORMAL)
        except curses.error:
            pass

        if is_sel:
            stdscr.attroff(curses.color_pair(COLOR_HL))

    draw_pill(stdscr, layout["buttons"], _CONFIRM_X, "CONFIRM", COLOR_SUCCESS,
              bold=True, reverse=(focus == "confirm"))
    draw_pill(stdscr, layout["buttons"], _CANCEL_X, "CANCEL", COLOR_DANGER,
              bold=True, reverse=(focus == "cancel"))
    curses.curs_set(0)
    stdscr.refresh()


def _agent_choice_layout(agent_idx: int, agents: list[dict]) -> dict[str, int]:
    max_agent_rows = max(1, curses.LINES - _R_AGENTS - 2)
    visible_agent_count = min(len(agents), max_agent_rows)
    agent_scroll = _scroll_offset_for_selection(
        agent_idx,
        0,
        len(agents),
        visible_agent_count,
    )
    return {
        "agent_scroll": agent_scroll,
        "agent_count": visible_agent_count,
        "buttons": _R_AGENTS + visible_agent_count + 1,
    }


def get_agent_choice_form(
    stdscr: "curses._CursesWindow",
    width: int,
    initial_agent_idx: int,
    title: str,
    agents: list[dict] | None = None,
) -> str | None:
    agents = agents or AGENTS
    if not agents:
        return None

    stdscr.nodelay(False)
    agent_idx = min(max(initial_agent_idx, 0), len(agents) - 1)
    focus = "confirm"

    while True:
        width = _panel_width(stdscr, width)
        _draw_agent_choice_form(stdscr, width, title, agent_idx, focus, agents)
        ch = stdscr.getch()
        if _is_resize(ch):
            width = _panel_width(stdscr, width)
            _refresh_terminal_size(stdscr)
            continue

        if ch in (27, ord("b"), ord("B")):
            agent_idx = None
            break
        if ch == curses.KEY_UP:
            agent_idx = (agent_idx - 1) % len(agents)
            continue
        if ch == curses.KEY_DOWN:
            agent_idx = (agent_idx + 1) % len(agents)
            continue
        if ch == ord("\t"):
            focus = "cancel" if focus == "confirm" else "confirm"
            continue
        if _is_enter(ch):
            if focus == "cancel":
                agent_idx = None
            break
        if ch == curses.KEY_MOUSE:
            try:
                _, mx, my, _, bstate = curses.getmouse()
                if not _is_primary_click(bstate):
                    continue
                layout = _agent_choice_layout(agent_idx, agents)
                if _R_AGENTS <= my < _R_AGENTS + layout["agent_count"]:
                    agent_idx = layout["agent_scroll"] + my - _R_AGENTS
                    focus = "confirm"
                elif my == layout["buttons"]:
                    if _inside_pill(mx, _CONFIRM_X, "CONFIRM"):
                        break
                    if _inside_pill(mx, _CANCEL_X, "CANCEL"):
                        agent_idx = None
                        break
            except Exception:
                pass

    curses.curs_set(0)
    stdscr.nodelay(True)
    if agent_idx is None:
        return None
    return agents[agent_idx]["id"]


# ── Current-session filter panel ─────────────────────────────────────────────

def _agent_filter_button_row(agents: list[dict]) -> int:
    return _filter_button_row(agents, [])


def _filter_button_row(agents: list[dict], tags: list[str]) -> int:
    return _filter_button_row_for_visible_tags(
        agents,
        tags,
        min(len(tags), _max_filter_tag_rows(agents)),
    )


def _filter_button_row_for_visible_tags(
    agents: list[dict],
    tags: list[str],
    visible_tag_count: int,
) -> int:
    if not tags:
        return _R_AGENTS + len(agents) + 3
    return _tag_rows_start(agents) + visible_tag_count + 3


def _tag_label_row(agents: list[dict]) -> int:
    return _R_AGENTS + len(agents) + 1


def _tag_rows_start(agents: list[dict]) -> int:
    return _tag_label_row(agents) + 1


def _max_filter_tag_rows(agents: list[dict]) -> int:
    return max(1, curses.LINES - _tag_rows_start(agents) - 4)


def _draw_agent_filter_panel(
    stdscr: "curses._CursesWindow",
    width: int,
    agents: list[dict],
    selected: set[str],
    tags: list[str],
    selected_tags: set[str],
    focused_idx: int,
    tag_scroll_offset: int = 0,
) -> None:
    from renderer import draw_pill

    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    all_ids = {agent["id"] for agent in agents}
    active_label = "all session types"
    if selected != all_ids:
        active_names = [
            agent["name"].replace(" CLI", "")
            for agent in agents
            if agent["id"] in selected
        ]
        active_label = ", ".join(active_names) if active_names else "all session types"
    tag_label = ", ".join(f"#{tag}" for tag in sorted(selected_tags)) if selected_tags else "all tags"
    tag_row_count = min(len(tags), _max_filter_tag_rows(agents))
    tag_scroll_offset = max(
        0,
        min(tag_scroll_offset, max(0, len(tags) - tag_row_count)),
    )
    visible_tags = tags[tag_scroll_offset:tag_scroll_offset + tag_row_count]

    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_HEADER, 0, "─" * width)
        stdscr.addstr(_R_HEADER, 1, " FILTER SESSIONS "[:max(0, width - 2)])
        stdscr.addstr(_R_ALABEL, 1, f"AGENT TYPE: {active_label}"[:max(0, width - 2)])
        if tags:
            range_label = ""
            if len(tags) > tag_row_count:
                start = tag_scroll_offset + 1
                end = tag_scroll_offset + len(visible_tags)
                range_label = f" {start}-{end}/{len(tags)}"
            stdscr.addstr(
                _tag_label_row(agents),
                1,
                f"TAGS{range_label}: {tag_label}"[:max(0, width - 2)],
            )
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    for i, agent in enumerate(agents):
        y = _R_AGENTS + i
        is_focused = i == focused_idx
        is_checked = agent["id"] in selected
        if is_focused:
            stdscr.attron(curses.color_pair(COLOR_HL))
            try:
                stdscr.addstr(y, 0, " " * width)
            except curses.error:
                pass

        try:
            stdscr.addstr(y, 2, "[x]" if is_checked else "[ ]", curses.A_BOLD)
        except curses.error:
            pass

        stdscr.attron(curses.color_pair(agent["color"]) | (curses.A_BOLD if is_focused else 0))
        try:
            stdscr.addstr(y, 6, ICONS[agent["icon"]])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(agent["color"]))

        try:
            stdscr.addstr(
                y,
                8,
                agent["name"][:max(0, width - 9)],
                curses.A_BOLD if is_focused else curses.A_NORMAL,
            )
        except curses.error:
            pass

        if is_focused:
            stdscr.attroff(curses.color_pair(COLOR_HL))

    tag_start = _tag_rows_start(agents)
    for visible_idx, tag in enumerate(visible_tags):
        tag_idx = tag_scroll_offset + visible_idx
        y = tag_start + visible_idx
        focus_idx = len(agents) + tag_idx
        is_focused = focus_idx == focused_idx
        is_checked = tag in selected_tags
        if is_focused:
            stdscr.attron(curses.color_pair(COLOR_HL))
            try:
                stdscr.addstr(y, 0, " " * width)
            except curses.error:
                pass
        try:
            stdscr.addstr(y, 2, "[x]" if is_checked else "[ ]", curses.A_BOLD)
            stdscr.addstr(
                y,
                6,
                f"#{tag}"[:max(0, width - 7)],
                curses.A_BOLD if is_focused else curses.A_NORMAL,
            )
        except curses.error:
            pass
        if is_focused:
            stdscr.attroff(curses.color_pair(COLOR_HL))

    help_row = (
        _filter_button_row_for_visible_tags(agents, tags, len(visible_tags)) - 1
        if tags else _R_AGENTS + len(agents) + 1
    )
    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(
            help_row,
            1,
            "Space toggle  Enter apply  c clear filter  b back"[:max(0, width - 2)],
        )
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    button_row = _filter_button_row_for_visible_tags(agents, tags, len(visible_tags))
    draw_pill(stdscr, button_row, _CONFIRM_X, "APPLY", COLOR_SUCCESS, bold=True, reverse=True)
    draw_pill(stdscr, button_row, _CANCEL_X, "CANCEL", COLOR_DANGER, bold=True)
    draw_pill(stdscr, button_row, 24, "ALL", COLOR_PRIMARY, bold=True)
    curses.curs_set(0)
    stdscr.refresh()


def get_agent_filter_panel(
    stdscr: "curses._CursesWindow",
    width: int,
    active_filters: set[str],
    available_tags: list[str] | None = None,
    active_tag_filters: set[str] | None = None,
) -> set[str] | dict[str, set[str]] | None:
    """Return selected filters, empty sets for all, or None when cancelled."""
    agents = AGENTS
    all_ids = {agent["id"] for agent in agents}
    selected = set(active_filters) & all_ids
    if not selected:
        selected = set(all_ids)
    tags = sorted({str(tag).strip() for tag in (available_tags or []) if str(tag).strip()})
    selected_tags = set(active_tag_filters or set()) & set(tags)
    include_tags = available_tags is not None or active_tag_filters is not None
    focused_idx = 0
    tag_scroll_offset = 0

    stdscr.nodelay(False)
    while True:
        width = _panel_width(stdscr, width)
        if tags:
            if focused_idx < len(agents):
                tag_scroll_offset = min(
                    tag_scroll_offset,
                    max(0, len(tags) - _max_filter_tag_rows(agents)),
                )
            else:
                tag_scroll_offset = _scroll_offset_for_selection(
                    focused_idx - len(agents),
                    tag_scroll_offset,
                    len(tags),
                    _max_filter_tag_rows(agents),
                )
        _draw_agent_filter_panel(
            stdscr,
            width,
            agents,
            selected,
            tags,
            selected_tags,
            focused_idx,
            tag_scroll_offset,
        )
        ch = stdscr.getch()
        if _is_resize(ch):
            width = _panel_width(stdscr, width)
            _refresh_terminal_size(stdscr)
            continue

        if ch in (27, ord("b"), ord("B")):
            selected = None
            break
        if _is_enter(ch):
            break
        if ch == curses.KEY_UP:
            focused_idx = (focused_idx - 1) % max(1, len(agents) + len(tags))
            continue
        if ch == curses.KEY_DOWN:
            focused_idx = (focused_idx + 1) % max(1, len(agents) + len(tags))
            continue
        key_ppage = getattr(curses, "KEY_PPAGE", None)
        if key_ppage is not None and ch == key_ppage:
            focused_idx = max(0, focused_idx - _max_filter_tag_rows(agents))
            continue
        key_npage = getattr(curses, "KEY_NPAGE", None)
        if key_npage is not None and ch == key_npage:
            focused_idx = min(
                max(0, len(agents) + len(tags) - 1),
                focused_idx + _max_filter_tag_rows(agents),
            )
            continue
        if ch in (ord(" "), ord("x"), ord("X")):
            if focused_idx < len(agents):
                agent_id = agents[focused_idx]["id"]
                if agent_id in selected:
                    selected.remove(agent_id)
                else:
                    selected.add(agent_id)
            else:
                tag = tags[focused_idx - len(agents)]
                if tag in selected_tags:
                    selected_tags.remove(tag)
                else:
                    selected_tags.add(tag)
            continue
        if ch in (ord("c"), ord("C"), ord("a"), ord("A")):
            selected = set(all_ids)
            selected_tags = set()
            continue
        if ch == curses.KEY_MOUSE:
            try:
                _, mx, my, _, bstate = curses.getmouse()
                if _is_wheel_up(bstate):
                    focused_idx = max(0, focused_idx - 3)
                    continue
                if _is_wheel_down(bstate):
                    focused_idx = min(
                        max(0, len(agents) + len(tags) - 1),
                        focused_idx + 3,
                    )
                    continue
                if not _is_primary_click(bstate):
                    continue
                if _R_AGENTS <= my < _R_AGENTS + len(agents):
                    focused_idx = my - _R_AGENTS
                    agent_id = agents[focused_idx]["id"]
                    if agent_id in selected:
                        selected.remove(agent_id)
                    else:
                        selected.add(agent_id)
                elif _tag_rows_start(agents) <= my < _tag_rows_start(agents) + min(len(tags), _max_filter_tag_rows(agents)):
                    tag_idx = tag_scroll_offset + my - _tag_rows_start(agents)
                    if tag_idx >= len(tags):
                        continue
                    focused_idx = len(agents) + tag_idx
                    tag = tags[tag_idx]
                    if tag in selected_tags:
                        selected_tags.remove(tag)
                    else:
                        selected_tags.add(tag)
                elif my == _filter_button_row(agents, tags):
                    if _inside_pill(mx, _CONFIRM_X, "APPLY"):
                        break
                    if _inside_pill(mx, _CANCEL_X, "CANCEL"):
                        selected = None
                        break
                    if _inside_pill(mx, 24, "ALL"):
                        selected = set(all_ids)
                        selected_tags = set()
            except Exception:
                pass

    curses.curs_set(0)
    stdscr.nodelay(True)
    if selected is None:
        return None
    selected_agents = set() if selected == all_ids else set(selected)
    if include_tags:
        return {"agents": selected_agents, "tags": set(selected_tags)}
    return selected_agents


# ── Command palette ──────────────────────────────────────────────────────────

def _command_haystack(action: dict) -> str:
    return " ".join([
        str(action.get("label", "")),
        str(action.get("shortcut", "")),
        str(action.get("description", "")),
    ])


def _filtered_actions(actions: list[dict], query: str) -> list[dict]:
    terms = [term for term in query.strip().split() if term]
    if not terms:
        return actions

    scored = []
    for index, action in enumerate(actions):
        haystack = _command_haystack(action)
        scores = [_fuzzy_token_score(term, haystack) for term in terms]
        if scores and min(scores) >= _MIN_FUZZY_SCORE:
            scored.append((min(scores), index, action))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [action for _, _, action in scored]


def _command_shortcut_action(actions: list[dict], ch: int) -> str | None:
    if ch < 0:
        return None
    key = chr(ch)
    if key.isalpha():
        return None

    for action in actions:
        shortcut = str(action.get("shortcut") or "").strip()
        if shortcut == key:
            return str(action.get("id"))
    return None


def _draw_command_palette(
    stdscr: "curses._CursesWindow",
    width: int,
    actions: list[dict],
    query: str,
    selected_idx: int,
    cursor_pos: int,
    scroll_offset: int = 0,
    title: str = " COMMANDS ",
    prompt: str = "Command > ",
    placeholder: str = "type to search actions",
) -> None:
    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_HEADER, 0, "─" * width)
        stdscr.addstr(_R_HEADER, 1, title[:max(0, width - 2)])
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    query_width = max(1, width - len(prompt) - 2)
    visible_query, query_start = _visible_text_window(query, cursor_pos, query_width)
    stdscr.attron(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_ALABEL, 1, prompt[:max(0, width - 2)])
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
    try:
        if query:
            stdscr.addstr(_R_ALABEL, 1 + len(prompt), visible_query)
        else:
            stdscr.attron(curses.color_pair(COLOR_DIM))
            stdscr.addstr(
                _R_ALABEL,
                1 + len(prompt),
                placeholder[:query_width],
            )
            stdscr.attroff(curses.color_pair(COLOR_DIM))
    except curses.error:
        pass

    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        if actions:
            max_rows = max(1, curses.LINES - _SESSION_LIST_ROW - 1)
            start = scroll_offset + 1
            end = min(len(actions), scroll_offset + max_rows)
            label = f"{len(actions)} commands  {start}-{end}  Enter run  Esc back"
        else:
            label = "0 commands  Esc back"
        stdscr.addstr(_R_AGENTS, 1, label[:max(0, width - 2)])
        stdscr.addstr(_R_AGENTS + 1, 0, "─" * width)
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    if not actions:
        stdscr.attron(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
        try:
            stdscr.addstr(_SESSION_LIST_ROW, 1, "No actions match"[:max(0, width - 2)])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
    else:
        max_rows = max(1, curses.LINES - _SESSION_LIST_ROW - 1)
        window = actions[scroll_offset:scroll_offset + max_rows]
        for row, action in enumerate(window):
            action_idx = scroll_offset + row
            y = _SESSION_LIST_ROW + row
            is_sel = action_idx == selected_idx
            if is_sel:
                stdscr.attron(curses.color_pair(COLOR_HL))
                try:
                    stdscr.addstr(y, 0, " " * width)
                except curses.error:
                    pass

            shortcut = str(action.get("shortcut") or "").strip()
            label = str(action.get("label") or "").strip()
            description = str(action.get("description") or "").strip()
            if width >= 72:
                shortcut_text = shortcut[:6].ljust(7)
                label_width = min(28, max(18, width // 3))
                text = f"{shortcut_text}{label[:label_width].ljust(label_width)}"
                if description:
                    text = f"{text}  {description}"
            else:
                prefix = f"{shortcut}  " if shortcut else ""
                text = f"{prefix}{label}"
                if description:
                    text = f"{text}  {description}"
            attr = curses.A_BOLD if is_sel else curses.A_NORMAL
            try:
                stdscr.addstr(y, 1, text[:max(0, width - 2)], attr)
            except curses.error:
                pass

            if is_sel:
                stdscr.attroff(curses.color_pair(COLOR_HL))

    curses.curs_set(1)
    try:
        stdscr.move(
            _R_ALABEL,
            min(width - 1, 1 + len(prompt) + cursor_pos - query_start),
        )
    except curses.error:
        pass
    stdscr.refresh()


def _clear_panel(stdscr: "curses._CursesWindow") -> None:
    try:
        stdscr.move(_R_HEADER, 0)
        stdscr.clrtobot()
        stdscr.refresh()
    except curses.error:
        pass


def _shortcut_help_text(action: dict, width: int) -> str:
    shortcut = str(action.get("shortcut") or "").strip()
    label = str(action.get("label") or "").strip()
    text = f"{shortcut} {label}".strip()
    return text[:max(0, width)]


def _draw_keyboard_help(
    stdscr: "curses._CursesWindow",
    width: int,
    actions: list[dict],
) -> None:
    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_HEADER, 0, "─" * width)
        stdscr.addstr(_R_HEADER, 1, " KEYBOARD "[:max(0, width - 2)])
        stdscr.addstr(_R_ALABEL, 1, "Any key closes"[:max(0, width - 2)])
        stdscr.addstr(_R_AGENTS, 0, "─" * width)
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    content_top = _R_AGENTS + 1
    row_count = max(1, curses.LINES - content_top - 1)
    column_count = 3 if width >= 96 else 2 if width >= 56 else 1
    column_width = max(1, (width - 2) // column_count)
    slot_count = max(1, row_count * column_count)
    show_more = len(actions) > slot_count
    action_limit = max(0, slot_count - 1) if show_more else slot_count

    rows = [
        _shortcut_help_text(action, column_width - 1)
        for action in actions[:action_limit]
    ]
    if show_more:
        rows.append(f"+{len(actions) - action_limit} more")

    for index, text in enumerate(rows):
        column = index // row_count
        row = index % row_count
        x = 1 + column * column_width
        y = content_top + row
        cell_width = max(0, min(column_width - 1, width - x - 1))
        if cell_width <= 0:
            continue
        try:
            stdscr.addstr(y, x, text[:cell_width])
        except curses.error:
            pass

    curses.curs_set(0)
    stdscr.refresh()


def get_keyboard_help(
    stdscr: "curses._CursesWindow",
    width: int,
    actions: list[dict],
) -> None:
    stdscr.nodelay(False)
    try:
        while True:
            width = _panel_width(stdscr, width)
            _draw_keyboard_help(stdscr, width, actions)
            ch = stdscr.getch()
            if _is_resize(ch):
                width = _panel_width(stdscr, width)
                _refresh_terminal_size(stdscr)
                continue
            break
    finally:
        curses.curs_set(0)
        stdscr.nodelay(True)
        _clear_panel(stdscr)


def get_group_picker(
    stdscr: "curses._CursesWindow",
    width: int,
    session_name: str,
    groups: list[dict],
    current_group_id: str | None,
    counts: dict,
) -> str | None:
    actions = []
    for index, group in enumerate(groups):
        group_id = str(group.get("id") or "")
        count = counts.get(group_id, 0)
        max_value = group.get("max")
        cap = f"/{max_value}" if max_value is not None else ""
        marker = "current" if group_id == current_group_id else f"{count}{cap}"
        actions.append({
            "id": group_id,
            "label": str(group.get("name") or group_id),
            "shortcut": str(index + 1) if index < 9 else "",
            "description": marker,
        })
    actions.append({
        "id": UNGROUPED,
        "label": "UNGROUPED",
        "shortcut": "u",
        "description": "remove group assignment",
    })
    actions.append({
        "id": NEW_GROUP,
        "label": "+ new group",
        "shortcut": "+",
        "description": "create and assign",
    })
    selected = get_command_palette(
        stdscr,
        width,
        actions,
        title=" ASSIGN GROUP ",
        prompt="Group > ",
        placeholder=f"move {session_name}",
    )
    return selected


def get_command_palette(
    stdscr: "curses._CursesWindow",
    width: int,
    actions: list[dict],
    title: str = " COMMANDS ",
    prompt: str = "Command > ",
    placeholder: str = "type to search actions",
) -> str | None:
    stdscr.nodelay(False)
    query = ""
    cursor_pos = 0
    selected_idx = 0
    scroll_offset = 0

    while True:
        width = _panel_width(stdscr, width)
        visible = _filtered_actions(actions, query)
        if selected_idx >= len(visible):
            selected_idx = max(0, len(visible) - 1)
        scroll_offset = _scroll_offset_for_selection(
            selected_idx,
            scroll_offset,
            len(visible),
            max(1, curses.LINES - _SESSION_LIST_ROW - 1),
        )

        _draw_command_palette(
            stdscr,
            width,
            visible,
            query,
            selected_idx,
            cursor_pos,
            scroll_offset,
            title,
            prompt,
            placeholder,
        )
        ch = stdscr.getch()
        if _is_resize(ch):
            width = _panel_width(stdscr, width)
            _refresh_terminal_size(stdscr)
            continue

        if ch == 27:
            selected = None
            break
        if _is_enter(ch):
            if not visible:
                continue
            selected = str(visible[selected_idx].get("id")) if visible else None
            break
        if ch == curses.KEY_UP:
            if visible:
                selected_idx = (selected_idx - 1) % len(visible)
            continue
        if ch == curses.KEY_DOWN:
            if visible:
                selected_idx = (selected_idx + 1) % len(visible)
            continue
        key_ppage = getattr(curses, "KEY_PPAGE", None)
        if key_ppage is not None and ch == key_ppage:
            if visible:
                selected_idx = max(0, selected_idx - max(1, curses.LINES - _SESSION_LIST_ROW - 1))
            continue
        key_npage = getattr(curses, "KEY_NPAGE", None)
        if key_npage is not None and ch == key_npage:
            if visible:
                selected_idx = min(
                    len(visible) - 1,
                    selected_idx + max(1, curses.LINES - _SESSION_LIST_ROW - 1),
                )
            continue
        if ch == curses.KEY_LEFT:
            cursor_pos = max(0, cursor_pos - 1)
            continue
        if ch == curses.KEY_RIGHT:
            cursor_pos = min(len(query), cursor_pos + 1)
            continue
        if _is_backspace(ch):
            if cursor_pos > 0:
                query = query[:cursor_pos - 1] + query[cursor_pos:]
                cursor_pos -= 1
                selected_idx = 0
                scroll_offset = 0
            continue
        if ch == curses.KEY_MOUSE:
            try:
                _, _, my, _, bstate = curses.getmouse()
                if _is_wheel_up(bstate):
                    if visible:
                        selected_idx = max(
                            0,
                            selected_idx - max(1, curses.LINES - _SESSION_LIST_ROW - 1),
                        )
                    continue
                if _is_wheel_down(bstate):
                    if visible:
                        selected_idx = min(
                            len(visible) - 1,
                            selected_idx + max(1, curses.LINES - _SESSION_LIST_ROW - 1),
                        )
                    continue
                if not _is_primary_click(bstate):
                    continue
                row = my - _SESSION_LIST_ROW
                action_idx = scroll_offset + row
                if 0 <= row < max(1, curses.LINES - _SESSION_LIST_ROW - 1) and action_idx < len(visible):
                    selected = str(visible[action_idx].get("id"))
                    break
            except Exception:
                pass
            continue
        if not query:
            selected = _command_shortcut_action(visible, ch)
            if selected is not None:
                break
        if 32 <= ch <= 126 and len(query) < _NAME_MAX * 4:
            query = query[:cursor_pos] + chr(ch) + query[cursor_pos:]
            cursor_pos += 1
            selected_idx = 0
            scroll_offset = 0

    curses.curs_set(0)
    stdscr.nodelay(True)
    if selected is None:
        _clear_panel(stdscr)
    return selected


def _parse_date(value: str) -> _dt.date | None:
    try:
        return _dt.date.fromisoformat(value)
    except ValueError:
        return None


def _record_date(record: dict) -> _dt.date | None:
    updated_date = str(record.get("updated_date") or "").strip()
    if updated_date:
        parsed = _parse_date(updated_date[:10])
        if parsed:
            return parsed

    updated_at = record.get("updated_at")
    if isinstance(updated_at, (int, float)):
        return _dt.datetime.fromtimestamp(updated_at).date()

    updated_label = str(record.get("updated_label") or "").strip()
    if updated_label:
        return _parse_date(updated_label[:10])
    return None


def _query_parts(query: str) -> tuple[list[str], list[tuple[str, _dt.date]]]:
    text_terms = []
    date_filters: list[tuple[str, _dt.date]] = []

    for raw in query.split():
        token = raw.strip()
        lower = token.lower()
        if lower in ("today", "yesterday"):
            day = _dt.date.today()
            if lower == "yesterday":
                day -= _dt.timedelta(days=1)
            date_filters.append(("date", day))
            continue

        days_match = _DAYS_TOKEN_RE.match(token)
        if days_match:
            days = max(1, int(days_match.group(1)))
            date_filters.append(("since", _dt.date.today() - _dt.timedelta(days=days - 1)))
            continue

        match = _DATE_TOKEN_RE.match(token)
        if match:
            op = (match.group(1) or "date").lower()
            parsed = _parse_date(match.group(2))
            if parsed:
                date_filters.append((op, parsed))
                continue

        text_terms.append(token)

    return text_terms, date_filters


def _date_filters_match(record: dict, filters: list[tuple[str, _dt.date]]) -> bool:
    if not filters:
        return True

    date = _record_date(record)
    if not date:
        return False

    for op, expected in filters:
        if op in ("date", "on") and date != expected:
            return False
        if op in ("after", "from", "since") and date < expected:
            return False
        if op in ("before", "to", "until") and date > expected:
            return False
    return True


def _date_filter_label(mode: str) -> str:
    return {
        "all": "all",
        "today": "today",
        "yesterday": "yesterday",
        "7d": "last 7d",
        "30d": "last 30d",
    }.get(mode, "all")


def _date_filter_match(record: dict, mode: str) -> bool:
    if mode == "all":
        return True

    date = _record_date(record)
    if not date:
        return False

    today = _dt.date.today()
    if mode == "today":
        return date == today
    if mode == "yesterday":
        return date == today - _dt.timedelta(days=1)
    if mode == "7d":
        return today - _dt.timedelta(days=6) <= date <= today
    if mode == "30d":
        return today - _dt.timedelta(days=29) <= date <= today
    return True


def _compact(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _is_subsequence(needle: str, haystack: str) -> bool:
    if not needle:
        return True
    pos = 0
    for char in haystack:
        if char == needle[pos]:
            pos += 1
            if pos == len(needle):
                return True
    return False


def _fuzzy_token_match(token: str, haystack: str) -> bool:
    return _fuzzy_token_score(token, haystack) >= _MIN_FUZZY_SCORE


def _fuzzy_token_score(token: str, haystack: str) -> int:
    needle = _compact(token)
    if not needle:
        return 100

    compact_haystack = _compact(haystack)
    if needle in compact_haystack:
        return 100

    score = 0
    if _rapidfuzz:
        score = int(max(
            _rapidfuzz.WRatio(token, haystack, processor=str.lower),
            _rapidfuzz.partial_ratio(token, haystack, processor=str.lower),
        ))

    # Keep abbreviation search useful: "rszng" should still find "resizing".
    if len(needle) >= 4 and _is_subsequence(needle, compact_haystack):
        score = max(score, 85)

    return score


def _record_search_haystack(record: dict) -> str:
    return " ".join([
        str(record.get("name", "")),
        str(record.get("title", "")),
        str(record.get("description", "")),
        str(record.get("id", "")),
        str(record.get("created_label", "")),
        str(record.get("created_date", "")),
        str(record.get("updated_label", "")),
        str(record.get("updated_date", "")),
        str(record.get("search_text", "")),
    ])


def _match_score(record: dict, query: str, date_filter: str = "all") -> int | None:
    if not _date_filter_match(record, date_filter):
        return None

    text_terms, date_filters = _query_parts(query.strip())
    if not _date_filters_match(record, date_filters):
        return None
    if not text_terms:
        return 0

    haystack = _record_search_haystack(record)
    scores = [_fuzzy_token_score(term, haystack) for term in text_terms]
    if any(score < _MIN_FUZZY_SCORE for score in scores):
        return None
    return min(scores)


def _matches_query(record: dict, query: str) -> bool:
    return _match_score(record, query) is not None


def _filtered_records(
    records: list[dict],
    query: str,
    date_filter: str = "all",
) -> list[dict]:
    scored = []
    for index, record in enumerate(records):
        score = _match_score(record, query, date_filter)
        if score is not None:
            scored.append((score, index, record))

    has_text_terms = bool(_query_parts(query.strip())[0])
    if has_text_terms:
        scored.sort(key=lambda item: (-item[0], item[1]))
    return [record for _, _, record in scored]


def _record_preview(record: dict, width: int) -> str:
    if width <= 0:
        return ""
    candidates = [
        str(record.get("description") or ""),
        str(record.get("search_text") or ""),
        str(record.get("id") or ""),
    ]
    for candidate in candidates:
        preview = re.sub(r"\s+", " ", candidate).strip()
        if preview:
            return preview[:width]
    return ""


def _max_session_rows() -> int:
    return max(1, (curses.LINES - _SESSION_LIST_ROW - 1) // _SESSION_ROW_HEIGHT)


def _scroll_offset_for_selection(
    selected_idx: int,
    scroll_offset: int,
    record_count: int,
    max_rows: int,
) -> int:
    if record_count <= max_rows:
        return 0
    if selected_idx < scroll_offset:
        scroll_offset = selected_idx
    elif selected_idx >= scroll_offset + max_rows:
        scroll_offset = selected_idx - max_rows + 1

    max_offset = max(0, record_count - max_rows)
    return min(max(scroll_offset, 0), max_offset)


def _draw_resume_picker(
    stdscr: "curses._CursesWindow",
    width: int,
    agent: dict,
    records: list[dict],
    query: str,
    selected_idx: int,
    scroll_offset: int,
    cursor_pos: int,
    date_filter: str = "all",
) -> None:
    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_HEADER, 0, "─" * width)
        stdscr.addstr(_R_HEADER, 1, f" {agent['name'].upper()} HISTORY "[:max(0, width - 2)])
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    search_prefix = "Search > "
    search_width = max(1, width - len(search_prefix) - 2)
    visible_query, query_start = _visible_text_window(query, cursor_pos, search_width)
    stdscr.attron(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
    try:
        stdscr.addstr(_R_ALABEL, 1, search_prefix[:max(0, width - 2)])
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
    try:
        if query:
            stdscr.addstr(_R_ALABEL, 1 + len(search_prefix), visible_query)
        else:
            stdscr.attron(curses.color_pair(COLOR_DIM))
            stdscr.addstr(
                _R_ALABEL,
                1 + len(search_prefix),
                "names, content, days:N, date:YYYY-MM-DD"[:search_width],
            )
            stdscr.attroff(curses.color_pair(COLOR_DIM))
    except curses.error:
        pass

    stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    try:
        if records:
            max_rows = _max_session_rows()
            start = scroll_offset + 1
            end = min(len(records), scroll_offset + max_rows)
            label = (
                f"{len(records)} matches  {start}-{end}  "
                f"Date:{_date_filter_label(date_filter)}  "
                "Ctrl-D date  Enter/Ctrl-R resume  Ctrl-F clone"
            )
        else:
            label = (
                f"0 matches  Date:{_date_filter_label(date_filter)}  "
                "Ctrl-D date  Esc clear/back"
            )
        stdscr.addstr(_R_AGENTS, 1, label[:max(0, width - 2)])
        stdscr.addstr(_R_AGENTS + 1, 0, "─" * width)
    except curses.error:
        pass
    stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)

    if not records:
        stdscr.attron(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
        try:
            stdscr.addstr(_SESSION_LIST_ROW, 1, "No sessions match"[:max(0, width - 2)])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
    else:
        max_rows = _max_session_rows()
        window = records[scroll_offset:scroll_offset + max_rows]
        for i, record in enumerate(window):
            record_idx = scroll_offset + i
            y = _SESSION_LIST_ROW + (i * _SESSION_ROW_HEIGHT)
            is_sel = record_idx == selected_idx
            if is_sel:
                stdscr.attron(curses.color_pair(COLOR_HL))
                try:
                    for highlight_row in range(_SESSION_ROW_HEIGHT):
                        if y + highlight_row < curses.LINES:
                            stdscr.addstr(y + highlight_row, 0, " " * width)
                except curses.error:
                    pass

            stdscr.attron(curses.color_pair(agent["color"]) | (curses.A_BOLD if is_sel else 0))
            try:
                stdscr.addstr(y, 1, ICONS[agent["icon"]])
            except curses.error:
                pass
            stdscr.attroff(curses.color_pair(agent["color"]))

            session_name = str(record.get("name") or "").strip()
            label = str(record.get("title") or record.get("id")).strip()
            created = str(record.get("created_label") or "").strip()
            suffix = str(record.get("updated_label", "")).strip()
            row_text = session_name or label
            try:
                stdscr.addstr(y, 3, row_text[:max(0, width - 4)], curses.A_BOLD if is_sel else 0)
            except curses.error:
                pass

            if y + 1 < curses.LINES:
                created_text = f"Created {created}" if created else "Created unknown"
                updated_text = f"Updated {suffix}" if suffix else "Updated unknown"
                date_text = f"{created_text}  {updated_text}"
                try:
                    stdscr.attron(curses.color_pair(COLOR_DIM))
                    stdscr.addstr(y + 1, 5, date_text[:max(0, width - 6)])
                    stdscr.attroff(curses.color_pair(COLOR_DIM))
                except curses.error:
                    pass

            preview = _record_preview(record, width - 5)
            if preview and y + 2 < curses.LINES:
                try:
                    stdscr.attron(curses.color_pair(COLOR_DIM))
                    stdscr.addstr(y + 2, 5, preview[:max(0, width - 6)])
                    stdscr.attroff(curses.color_pair(COLOR_DIM))
                except curses.error:
                    pass

            if is_sel:
                stdscr.attroff(curses.color_pair(COLOR_HL))

    curses.curs_set(1)
    try:
        stdscr.move(
            _R_ALABEL,
            min(width - 1, 1 + len(search_prefix) + cursor_pos - query_start),
        )
    except curses.error:
        pass
    stdscr.refresh()


def get_resumable_session_picker(
    stdscr: "curses._CursesWindow",
    width: int,
    agent_id: str,
    records: list[dict],
) -> dict | None:
    agent = next((a for a in AGENTS if a["id"] == agent_id), None)
    if not agent:
        return None

    stdscr.nodelay(False)
    query = ""
    cursor_pos = 0
    selected_idx = 0
    scroll_offset = 0
    date_filter_idx = 0

    while True:
        width = _panel_width(stdscr, width)
        date_filter = _DATE_FILTER_MODES[date_filter_idx]
        visible = _filtered_records(records, query, date_filter)
        if selected_idx >= len(visible):
            selected_idx = max(0, len(visible) - 1)
        scroll_offset = _scroll_offset_for_selection(
            selected_idx, scroll_offset, len(visible), _max_session_rows()
        )

        _draw_resume_picker(
            stdscr,
            width,
            agent,
            visible,
            query,
            selected_idx,
            scroll_offset,
            cursor_pos,
            date_filter,
        )
        ch = stdscr.getch()
        if _is_resize(ch):
            width = _panel_width(stdscr, width)
            _refresh_terminal_size(stdscr)
            continue

        if ch == 27:
            if query:
                query = ""
                cursor_pos = 0
                selected_idx = 0
                scroll_offset = 0
                continue
            if date_filter_idx:
                date_filter_idx = 0
                selected_idx = 0
                scroll_offset = 0
                continue
            selected = BACK
            break
        if ch == 4:
            date_filter_idx = (date_filter_idx + 1) % len(_DATE_FILTER_MODES)
            selected_idx = 0
            scroll_offset = 0
            continue
        if (ch == 6 or (query == "" and ch == ord("C"))) and visible:
            selected = {"_amux_action": CLONE, "record": visible[selected_idx]}
            break
        if _is_enter(ch) or ch == 18:
            if not visible:
                continue
            selected = visible[selected_idx] if visible else None
            break
        if ch == curses.KEY_UP:
            if visible:
                selected_idx = (selected_idx - 1) % len(visible)
            continue
        if ch == curses.KEY_DOWN:
            if visible:
                selected_idx = (selected_idx + 1) % len(visible)
            continue
        if ch == 16:
            if visible:
                selected_idx = (selected_idx - 1) % len(visible)
            continue
        if ch == 14:
            if visible:
                selected_idx = (selected_idx + 1) % len(visible)
            continue
        if ch == curses.KEY_LEFT:
            cursor_pos = max(0, cursor_pos - 1)
            continue
        if ch == curses.KEY_RIGHT:
            cursor_pos = min(len(query), cursor_pos + 1)
            continue
        key_ppage = getattr(curses, "KEY_PPAGE", None)
        if key_ppage is not None and ch == key_ppage:
            if visible:
                selected_idx = max(0, selected_idx - _max_session_rows())
            continue
        key_npage = getattr(curses, "KEY_NPAGE", None)
        if key_npage is not None and ch == key_npage:
            if visible:
                selected_idx = min(len(visible) - 1, selected_idx + _max_session_rows())
            continue
        key_home = getattr(curses, "KEY_HOME", None)
        if key_home is not None and ch == key_home:
            if visible:
                selected_idx = 0
            continue
        key_end = getattr(curses, "KEY_END", None)
        if key_end is not None and ch == key_end:
            if visible:
                selected_idx = len(visible) - 1
            continue
        if ch == 23:
            before = query[:cursor_pos].rstrip()
            word_start = before.rfind(" ") + 1
            query = query[:word_start] + query[cursor_pos:]
            cursor_pos = word_start
            selected_idx = 0
            scroll_offset = 0
            continue
        if _is_backspace(ch):
            if cursor_pos > 0:
                query = query[:cursor_pos - 1] + query[cursor_pos:]
                cursor_pos -= 1
                selected_idx = 0
                scroll_offset = 0
            continue
        if ch == curses.KEY_MOUSE:
            try:
                _, mx, my, _, bstate = curses.getmouse()
                if _is_wheel_up(bstate):
                    if visible:
                        selected_idx = max(0, selected_idx - 3)
                    continue
                if _is_wheel_down(bstate):
                    if visible:
                        selected_idx = min(len(visible) - 1, selected_idx + 3)
                    continue
                if not _is_primary_click(bstate):
                    continue
                row = (my - _SESSION_LIST_ROW) // _SESSION_ROW_HEIGHT
                record_idx = scroll_offset + row
                if (
                    _SESSION_LIST_ROW <= my
                    and 0 <= row < _max_session_rows()
                    and record_idx < len(visible)
                ):
                    selected = visible[record_idx]
                    break
                if my == _R_ALABEL:
                    selected_idx = 0
                    scroll_offset = 0
                    search_prefix = "Search > "
                    search_width = max(1, width - len(search_prefix) - 2)
                    cursor_pos = _search_cursor_from_mouse(
                        mx,
                        search_prefix,
                        query,
                        cursor_pos,
                        search_width,
                    )
            except Exception:
                pass
            continue
        if 32 <= ch <= 126 and len(query) < _NAME_MAX * 4:
            query = query[:cursor_pos] + chr(ch) + query[cursor_pos:]
            cursor_pos += 1
            selected_idx = 0
            scroll_offset = 0

    curses.curs_set(0)
    stdscr.nodelay(True)
    return selected


# ── Legacy helpers (still used by confirm_action) ─────────────────────────────

def _draw_confirm_action(
    stdscr: "curses._CursesWindow",
    prompt: str,
    width: int,
) -> None:
    stdscr.move(curses.LINES - 1, 0)
    stdscr.clrtoeol()
    attr = curses.color_pair(COLOR_DANGER) | curses.A_REVERSE | curses.A_BOLD
    try:
        stdscr.attron(attr)
        stdscr.addstr(curses.LINES - 1, 0, f" {prompt} (y/n) "[:width])
    except curses.error:
        pass
    finally:
        try:
            stdscr.attroff(attr)
        except curses.error:
            pass
    stdscr.refresh()


def confirm_action(stdscr: "curses._CursesWindow", prompt: str, width: int) -> bool:
    stdscr.nodelay(False)
    _draw_confirm_action(stdscr, prompt, width)

    while True:
        ch = stdscr.getch()
        if _is_resize(ch):
            width = _panel_width(stdscr, width)
            _refresh_terminal_size(stdscr)
            _draw_confirm_action(stdscr, prompt, width)
            continue
        if ch in (ord("y"), ord("Y")):
            stdscr.nodelay(True)
            return True
        if ch in (ord("n"), ord("N"), 27):
            stdscr.nodelay(True)
            return False


# ── Privileged mode settings page ─────────────────────────────────────────────

_PRIV_FLAGS = {
    "claude": "--dangerously-skip-permissions",
    "codex": "--yolo",
}
_PRIV_AGENTS = list(_PRIV_FLAGS)
_PRIV_FOCUS_ITEMS = [
    ("radio", "off"),
    ("radio", "on"),
    ("agent", "claude"),
    ("agent", "codex"),
    ("audit", "audit"),
    ("action", "save"),
    ("action", "cancel"),
]


def _priv_content_start() -> int:
    return _R_HEADER + 4


def _priv_content_end() -> int:
    return max(_priv_content_start(), curses.LINES - 2)


def _priv_content_height() -> int:
    return max(1, _priv_content_end() - _priv_content_start() + 1)


def _priv_screen_row(virtual_row: int, scroll_offset: int) -> int:
    return _priv_content_start() + virtual_row - scroll_offset


def _priv_row_visible(screen_row: int) -> bool:
    return _priv_content_start() <= screen_row <= _priv_content_end()


def _priv_supported_agent_defs() -> list[dict]:
    return [
        agent for agent in AGENTS
        if str(agent.get("id", "")) in _PRIV_FLAGS
    ]


def _priv_unsupported_agent_names() -> list[str]:
    return [
        str(agent.get("name") or agent.get("id") or "")
        for agent in AGENTS
        if str(agent.get("id", "")) not in _PRIV_FLAGS
        and str(agent.get("id", "")) != "none"
    ]


def _priv_layout(msg: str = "") -> tuple[dict[tuple[str, str], tuple[int, int]], int]:
    spans: dict[tuple[str, str], tuple[int, int]] = {}
    row = 0

    row += 1  # Status section.
    spans[("radio", "off")] = (row, row)
    row += 1
    spans[("radio", "on")] = (row, row)
    row += 2

    row += 1  # Agents section.
    for agent in _priv_supported_agent_defs():
        agent_id = str(agent.get("id", ""))
        spans[("agent", agent_id)] = (row, row + 1)
        row += 2
    if _priv_unsupported_agent_names():
        row += 2
    row += 1

    row += 1  # Audit section.
    spans[("audit", "audit")] = (row, row)
    row += 2

    row += 1  # Config section.
    row += 2

    row += 1  # Actions section.
    action_end = row + 1 if msg else row
    spans[("action", "save")] = (row, action_end)
    spans[("action", "cancel")] = (row, action_end)
    row += 1
    if msg:
        row += 1

    return spans, row


def _priv_scroll_offset_for_cursor(cursor: int, scroll_offset: int, msg: str = "") -> int:
    spans, total_rows = _priv_layout(msg)
    viewport_rows = _priv_content_height()
    max_offset = max(0, total_rows - viewport_rows)
    scroll_offset = max(0, min(scroll_offset, max_offset))

    kind, key = _priv_item_at_cursor(cursor)
    start, end = spans.get((kind, key), (0, 0))
    if start < scroll_offset:
        scroll_offset = start
    elif end >= scroll_offset + viewport_rows:
        scroll_offset = end - viewport_rows + 1

    return max(0, min(scroll_offset, max_offset))


def _priv_config_path(project_path: str | None) -> Path:
    return Path(project_path or os.getcwd()).expanduser() / ".amux" / "config.json"


def _priv_audit_path(project_path: str | None) -> Path:
    return Path(project_path or os.getcwd()).expanduser() / ".amux" / "audit.log"


def _priv_audit_today_count(project_path: str | None) -> int:
    path = _priv_audit_path(project_path)
    today = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d")
    try:
        return sum(
            1 for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith(today) and " PRIVILEGED " in line
        )
    except OSError:
        return 0


def _priv_short_path(path: Path, project_path: str | None) -> str:
    try:
        root = Path(project_path or os.getcwd()).expanduser()
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _priv_addstr(
    stdscr: "curses._CursesWindow",
    y: int,
    x: int,
    text: str,
    width: int,
    attr: int = 0,
) -> None:
    if y < 0 or y >= curses.LINES or x >= width:
        return
    limit = max(0, width - x)
    if limit <= 0:
        return
    try:
        if attr:
            stdscr.addstr(y, x, text[:limit], attr)
        else:
            stdscr.addstr(y, x, text[:limit])
    except curses.error:
        pass


def _priv_section(
    stdscr: "curses._CursesWindow",
    y: int,
    width: int,
    title: str,
    suffix: str = "",
) -> None:
    label = f"── {title} "
    tail = f" {suffix}" if suffix else ""
    fill = max(1, width - len(label) - len(tail))
    _priv_addstr(
        stdscr,
        y,
        0,
        f"{label}{'─' * fill}{tail}",
        width,
        curses.color_pair(COLOR_DIM) | curses.A_BOLD,
    )


def _priv_focus_index(kind: str, key: str) -> int | None:
    try:
        return _PRIV_FOCUS_ITEMS.index((kind, key))
    except ValueError:
        return None


def _priv_is_focused(cursor: int, kind: str, key: str) -> bool:
    return _priv_focus_index(kind, key) == cursor


def _priv_draw_focus(stdscr: "curses._CursesWindow", row: int, width: int, focused: bool) -> None:
    if not focused:
        return
    try:
        stdscr.attron(curses.color_pair(COLOR_HL))
        stdscr.addstr(row, 0, " " * width)
        stdscr.attroff(curses.color_pair(COLOR_HL))
    except curses.error:
        try:
            stdscr.attroff(curses.color_pair(COLOR_HL))
        except curses.error:
            pass


def _priv_radio_row(
    stdscr: "curses._CursesWindow",
    row: int,
    width: int,
    cursor: int,
    key: str,
    checked: bool,
    label: str,
    detail: str,
) -> None:
    focused = _priv_is_focused(cursor, "radio", key)
    _priv_draw_focus(stdscr, row, width, focused)
    marker = "(●)" if checked else "( )"
    color = COLOR_SUCCESS if checked and key == "on" else COLOR_DIM
    attr = curses.color_pair(color) | (curses.A_BOLD if checked or focused else 0)
    _priv_addstr(stdscr, row, 2, f"{marker} {label:<5} {detail}", width, attr)


def _priv_agent_row(
    stdscr: "curses._CursesWindow",
    row: int,
    width: int,
    cursor: int,
    agent_id: str,
    name: str,
    icon: str,
    enabled: bool,
    selected: bool,
) -> int:
    supported = agent_id in _PRIV_FLAGS
    focused = supported and _priv_is_focused(cursor, "agent", agent_id)
    _priv_draw_focus(stdscr, row, width, focused)
    _priv_draw_focus(stdscr, row + 1, width, focused)
    marker = "[x]" if selected and supported else "[ ]" if supported else "   "
    flag = _PRIV_FLAGS.get(agent_id, "(no privileged flag available)")
    color = COLOR_SUCCESS if selected and supported else COLOR_DIM
    attr = curses.color_pair(color) | (curses.A_BOLD if selected and supported else 0)
    if not supported or not enabled:
        attr = curses.color_pair(COLOR_DIM)
    state = "enabled" if selected and supported else "available" if supported else "unsupported"
    label = f"{marker} {icon} {name:<12} {state}"
    detail = f"flag: {flag}" if supported else flag
    _priv_addstr(stdscr, row, 2, label, width, attr)
    _priv_addstr(stdscr, row + 1, 7, detail, width, curses.color_pair(COLOR_DIM))
    return 2


def _priv_action_row(
    stdscr: "curses._CursesWindow",
    row: int,
    width: int,
    cursor: int,
    enabled: bool,
) -> None:
    save_focused = _priv_is_focused(cursor, "action", "save")
    cancel_focused = _priv_is_focused(cursor, "action", "cancel")
    save_color = COLOR_DANGER if enabled else COLOR_SUCCESS
    save_attr = curses.color_pair(save_color) | curses.A_BOLD
    cancel_attr = curses.color_pair(COLOR_DIM) | curses.A_BOLD
    if save_focused:
        save_attr |= curses.A_REVERSE
    if cancel_focused:
        cancel_attr |= curses.A_REVERSE
    _priv_addstr(stdscr, row, 2, " SAVE ", width, save_attr)
    _priv_addstr(stdscr, row, 11, " CANCEL ", width, cancel_attr)


def _priv_draw(
    stdscr: "curses._CursesWindow",
    width: int,
    enabled: bool,
    agents: list[str],
    audit: bool,
    cursor: int,
    msg: str,
    msg_ok: bool,
    project_path: str | None = None,
    scroll_offset: int = 0,
) -> None:
    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    attr_dim = curses.color_pair(COLOR_DIM)
    attr_head = curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD
    attr_status = curses.color_pair(COLOR_SUCCESS if enabled else COLOR_DIM) | curses.A_BOLD
    attr_warn = curses.color_pair(COLOR_DANGER) | curses.A_BOLD
    attr_ok = curses.color_pair(COLOR_SUCCESS) | curses.A_BOLD

    status = "ACTIVE" if enabled else "STANDARD"
    _, total_rows = _priv_layout(msg)
    viewport_rows = _priv_content_height()
    scroll_offset = max(0, min(scroll_offset, max(0, total_rows - viewport_rows)))

    def render_section(virtual_row: int, title: str, suffix: str = "") -> None:
        screen_row = _priv_screen_row(virtual_row, scroll_offset)
        if _priv_row_visible(screen_row):
            _priv_section(stdscr, screen_row, width, title, suffix)

    def render_line(virtual_row: int, x: int, text: str, attr: int = 0) -> None:
        screen_row = _priv_screen_row(virtual_row, scroll_offset)
        if _priv_row_visible(screen_row):
            _priv_addstr(stdscr, screen_row, x, text, width, attr)

    _priv_addstr(stdscr, _R_HEADER, 0, "─" * width, width, attr_dim | curses.A_BOLD)
    _priv_addstr(stdscr, _R_HEADER, 1, " PRIVILEGED MODE ", width, attr_head)
    if width > 30:
        badge = f" {status} "
        _priv_addstr(stdscr, _R_HEADER, max(1, width - len(badge) - 1), badge, width, attr_status)

    _priv_addstr(
        stdscr,
        _R_HEADER + 1,
        1,
        "No-approval launch flags for new agent sessions.",
        width,
        attr_dim,
    )
    _priv_addstr(
        stdscr,
        _R_HEADER + 2,
        1,
        "Existing tmux sessions keep their current flags.",
        width,
        attr_dim,
    )

    row = 0
    render_section(row, "Status", status.lower())
    row += 1
    screen_row = _priv_screen_row(row, scroll_offset)
    if _priv_row_visible(screen_row):
        _priv_radio_row(stdscr, screen_row, width, cursor, "off", not enabled, "OFF", "ask before privileged tool use")
    row += 1
    screen_row = _priv_screen_row(row, scroll_offset)
    if _priv_row_visible(screen_row):
        _priv_radio_row(stdscr, screen_row, width, cursor, "on", enabled, "ON", "pass privileged flags to selected CLIs")
    row += 2

    render_section(row, "Agents", "new sessions only")
    row += 1
    selected_agents = set(agents)
    for agent in _priv_supported_agent_defs():
        agent_id = str(agent.get("id", ""))
        name = str(agent.get("name") or agent_id)
        icon = ICONS.get(str(agent.get("icon") or agent_id), ICONS.get("ai", ""))
        screen_row = _priv_screen_row(row, scroll_offset)
        if _priv_row_visible(screen_row) and _priv_row_visible(screen_row + 1):
            _priv_agent_row(
                stdscr,
                screen_row,
                width,
                cursor,
                agent_id,
                name,
                icon,
                enabled,
                agent_id in selected_agents,
            )
        row += 2
    unsupported = _priv_unsupported_agent_names()
    if unsupported:
        render_line(row, 2, f"    Unsupported: {', '.join(unsupported)}", attr_dim)
        row += 1
        render_line(row, 7, "(no privileged flag available)", attr_dim)
        row += 1
    row += 1

    render_section(row, "Audit log", "on" if audit else "off")
    row += 1
    screen_row = _priv_screen_row(row, scroll_offset)
    if _priv_row_visible(screen_row):
        _priv_draw_focus(stdscr, screen_row, width, _priv_is_focused(cursor, "audit", "audit"))
    audit_marker = "[x]" if audit else "[ ]"
    audit_count = _priv_audit_today_count(project_path)
    audit_path = _priv_short_path(_priv_audit_path(project_path), project_path)
    audit_word = "session" if audit_count == 1 else "sessions"
    audit_text = f"{audit_marker} {audit_path}  {audit_count} privileged {audit_word} today"
    audit_attr = curses.color_pair(COLOR_SUCCESS if audit else COLOR_DIM) | (curses.A_BOLD if audit else 0)
    render_line(row, 2, audit_text, audit_attr)
    row += 2

    render_section(row, "Config")
    row += 1
    config_path = _priv_short_path(_priv_config_path(project_path), project_path)
    render_line(row, 2, config_path, attr_dim)
    row += 2

    render_section(row, "Actions")
    row += 1
    screen_row = _priv_screen_row(row, scroll_offset)
    if _priv_row_visible(screen_row):
        _priv_action_row(stdscr, screen_row, width, cursor, enabled)
    if msg:
        msg_attr = attr_ok if msg_ok else attr_warn
        render_line(row + 1, 1, msg, msg_attr)

    help_row = curses.LINES - 1
    help_text = "↑↓/jk navigate  Space/Enter toggle  S save  Esc/b close"
    if total_rows > viewport_rows:
        visible_start = scroll_offset + 1
        visible_end = min(total_rows, scroll_offset + viewport_rows)
        help_text = f"{visible_start}-{visible_end}/{total_rows}  {help_text}"
    _priv_addstr(
        stdscr,
        help_row,
        1,
        help_text,
        width,
        attr_dim,
    )

    curses.curs_set(0)
    stdscr.refresh()


def _priv_focusable_count() -> int:
    return len(_PRIV_FOCUS_ITEMS)


def _priv_item_at_cursor(cursor: int) -> tuple[str, str]:
    if 0 <= cursor < len(_PRIV_FOCUS_ITEMS):
        return _PRIV_FOCUS_ITEMS[cursor]
    return ("", "")


def get_privileged_mode_page(
    stdscr: "curses._CursesWindow",
    width: int,
    project_path: str | None,
) -> bool:
    import settings as _settings

    pm = _settings.privileged_mode(project_path)
    enabled: bool = bool(pm.get("enabled", False))
    agents: list[str] = [
        agent for agent in list(pm.get("agents", _PRIV_AGENTS))
        if agent in _PRIV_AGENTS
    ]
    audit:  bool = bool(pm.get("audit", True))

    if not agents:
        agents = list(_PRIV_AGENTS)

    cursor = 0
    msg    = ""
    msg_ok = True
    focusable_count = _priv_focusable_count()
    scroll_offset = 0

    stdscr.nodelay(False)
    try:
        while True:
            width = _panel_width(stdscr, width)
            scroll_offset = _priv_scroll_offset_for_cursor(cursor, scroll_offset, msg)
            _priv_draw(
                stdscr,
                width,
                enabled,
                agents,
                audit,
                cursor,
                msg,
                msg_ok,
                project_path,
                scroll_offset,
            )
            ch = stdscr.getch()

            if _is_resize(ch):
                _refresh_terminal_size(stdscr)
                continue

            if ch in (27, ord("b"), ord("B")):
                return False

            if ch in (curses.KEY_UP, ord("k")):
                cursor = (cursor - 1) % focusable_count
                msg = ""
                continue

            if ch in (curses.KEY_DOWN, ord("j")):
                cursor = (cursor + 1) % focusable_count
                msg = ""
                continue

            key_ppage = getattr(curses, "KEY_PPAGE", None)
            key_npage = getattr(curses, "KEY_NPAGE", None)
            if key_ppage is not None and ch == key_ppage:
                cursor = max(0, cursor - 3)
                msg = ""
                continue
            if key_npage is not None and ch == key_npage:
                cursor = min(focusable_count - 1, cursor + 3)
                msg = ""
                continue

            kind, key = _priv_item_at_cursor(cursor)

            if ch == ord(" ") or ch == ord("\n") or ch == curses.KEY_ENTER:
                if kind == "radio":
                    enabled = (key == "on")
                    msg = ""
                elif kind == "agent":
                    if key in agents:
                        agents.remove(key)
                    else:
                        agents.append(key)
                    msg = ""
                elif kind == "audit":
                    audit = not audit
                    msg = ""
                elif kind == "action":
                    if key == "save":
                        ch = ord("s")
                    else:
                        return False

            if ch == ord("s") or ch == ord("S"):
                save_cursor = _priv_focus_index("action", "save")
                if save_cursor is not None:
                    cursor = save_cursor
                if enabled and not agents:
                    msg    = "Select at least one agent before enabling"
                    msg_ok = False
                    continue
                ordered_agents = [agent for agent in _PRIV_AGENTS if agent in set(agents)]
                _settings.save_privileged_mode(project_path, enabled, ordered_agents, audit)
                msg    = "Saved."
                msg_ok = True
                scroll_offset = _priv_scroll_offset_for_cursor(cursor, scroll_offset, msg)
                _priv_draw(
                    stdscr,
                    width,
                    enabled,
                    ordered_agents,
                    audit,
                    cursor,
                    msg,
                    msg_ok,
                    project_path,
                    scroll_offset,
                )
                stdscr.getch()
                return True

    finally:
        curses.curs_set(0)
        stdscr.nodelay(True)
        _clear_panel(stdscr)


# ── Unified settings page ─────────────────────────────────────────────────────

_SETTINGS_MODEL_AGENTS = ("claude", "codex", "gemini", "opencode")
_SETTINGS_AGENT_OPTIONS = tuple(
    str(agent.get("id"))
    for agent in AGENTS
    if str(agent.get("id")) != "none"
)
_SETTINGS_REFRESH_CHOICES = (
    (0.5, "0.5s"),
    (1.0, "1.0s"),
    (1.5, "1.5s"),
    (3.0, "3.0s"),
    (5.0, "5.0s"),
    (None, "manual"),
)
_SETTINGS_SLEEP_CHOICES = (
    (None, "never"),
    (1, "1h"),
    (2, "2h"),
    (4, "4h"),
    (8, "8h"),
    (24, "24h"),
)


def _settings_focus_items() -> list[tuple[str, str]]:
    items = [("model", agent_id) for agent_id in _SETTINGS_MODEL_AGENTS]
    items.extend([
        ("radio", "off"),
        ("radio", "on"),
        ("agent", "claude"),
        ("agent", "codex"),
        ("audit", "audit"),
        ("behavior", "default_agent"),
        ("behavior", "auto_switch"),
        ("behavior", "refresh"),
        ("behavior", "confirm_kill"),
        ("behavior", "auto_sleep"),
        ("action", "save"),
        ("action", "cancel"),
    ])
    return items


def _settings_item_at_cursor(cursor: int) -> tuple[str, str]:
    items = _settings_focus_items()
    if 0 <= cursor < len(items):
        return items[cursor]
    return ("", "")


def _settings_focus_index(kind: str, key: str) -> int | None:
    try:
        return _settings_focus_items().index((kind, key))
    except ValueError:
        return None


def _settings_is_focused(cursor: int, kind: str, key: str) -> bool:
    return _settings_focus_index(kind, key) == cursor


def _settings_agent(agent_id: str) -> dict:
    return next((agent for agent in AGENTS if agent.get("id") == agent_id), {})


def _settings_agent_label(agent_id: str) -> str:
    agent = _settings_agent(agent_id)
    return str(agent.get("name") or agent_id).replace(" CLI", "")


def _settings_agent_icon(agent_id: str) -> str:
    agent = _settings_agent(agent_id)
    return ICONS.get(str(agent.get("icon") or agent_id), ICONS.get("ai", ""))


def _settings_choice_label(value: object, choices: tuple | list) -> str:
    for candidate, label in choices:
        if candidate == value:
            return str(label)
    return str(choices[0][1])


def _settings_cycle_choice(value: object, choices: tuple | list, delta: int = 1) -> object:
    values = [candidate for candidate, _ in choices]
    try:
        index = values.index(value)
    except ValueError:
        index = 0
    return values[(index + delta) % len(values)]


def _settings_model_choices(
    agent_id: str,
    model_choices: dict[str, list[str]],
    selected_model: str | None = None,
) -> list[tuple[str, str]]:
    choices: list[tuple[str, str]] = [("", "(default)")]
    seen = {""}
    for model in model_choices.get(agent_id, []):
        clean = str(model).strip()
        key = clean.lower()
        if clean and key not in seen:
            choices.append((clean, clean))
            seen.add(key)
    if selected_model:
        clean = str(selected_model).strip()
        key = clean.lower()
        if clean and key not in seen:
            choices.append((clean, clean))
    return choices


def _settings_model_label(
    agent_id: str,
    models: dict[str, str],
    model_choices: dict[str, list[str]],
) -> str:
    value = models.get(agent_id, "")
    return _settings_choice_label(
        value,
        _settings_model_choices(agent_id, model_choices, value),
    )


def _settings_layout(msg: str = "") -> tuple[dict[tuple[str, str], tuple[int, int]], int]:
    spans: dict[tuple[str, str], tuple[int, int]] = {}
    row = 0

    row += 1
    for agent_id in _SETTINGS_MODEL_AGENTS:
        spans[("model", agent_id)] = (row, row)
        row += 1
    row += 1

    row += 1
    spans[("radio", "off")] = (row, row)
    row += 1
    spans[("radio", "on")] = (row, row)
    row += 1
    for agent_id in _PRIV_AGENTS:
        spans[("agent", agent_id)] = (row, row)
        row += 1
    spans[("audit", "audit")] = (row, row)
    row += 2

    row += 1
    for key in ("default_agent", "auto_switch", "refresh", "confirm_kill", "auto_sleep"):
        spans[("behavior", key)] = (row, row)
        row += 1
    row += 1

    row += 1
    row += 2

    row += 1
    action_end = row + 1 if msg else row
    spans[("action", "save")] = (row, action_end)
    spans[("action", "cancel")] = (row, action_end)
    row += 1
    if msg:
        row += 1

    return spans, row


def _settings_scroll_offset_for_cursor(cursor: int, scroll_offset: int, msg: str = "") -> int:
    spans, total_rows = _settings_layout(msg)
    viewport_rows = _priv_content_height()
    max_offset = max(0, total_rows - viewport_rows)
    scroll_offset = max(0, min(scroll_offset, max_offset))

    kind, key = _settings_item_at_cursor(cursor)
    start, end = spans.get((kind, key), (0, 0))
    if start < scroll_offset:
        scroll_offset = start
    elif end >= scroll_offset + viewport_rows:
        scroll_offset = end - viewport_rows + 1

    return max(0, min(scroll_offset, max_offset))


def _settings_value_row(
    stdscr: "curses._CursesWindow",
    row: int,
    width: int,
    cursor: int,
    kind: str,
    key: str,
    label: str,
    value_label: str,
    icon: str = "",
) -> None:
    focused = _settings_is_focused(cursor, kind, key)
    _priv_draw_focus(stdscr, row, width, focused)
    prefix = f"{icon} " if icon else ""
    text = f"{prefix}{label:<20} ◀ {value_label} ▶"
    attr = curses.color_pair(COLOR_PRIMARY if focused else COLOR_DIM)
    if focused:
        attr |= curses.A_BOLD
    _priv_addstr(stdscr, row, 2, text, width, attr)


def _settings_check_row(
    stdscr: "curses._CursesWindow",
    row: int,
    width: int,
    cursor: int,
    kind: str,
    key: str,
    checked: bool,
    label: str,
    detail: str = "",
) -> None:
    focused = _settings_is_focused(cursor, kind, key)
    _priv_draw_focus(stdscr, row, width, focused)
    marker = "[x]" if checked else "[ ]"
    attr = curses.color_pair(COLOR_SUCCESS if checked else COLOR_DIM)
    if checked or focused:
        attr |= curses.A_BOLD
    text = f"{marker} {label}"
    if detail:
        text = f"{text:<26} {detail}"
    _priv_addstr(stdscr, row, 2, text, width, attr)


def _settings_radio_row(
    stdscr: "curses._CursesWindow",
    row: int,
    width: int,
    cursor: int,
    key: str,
    checked: bool,
    label: str,
    detail: str,
) -> None:
    focused = _settings_is_focused(cursor, "radio", key)
    _priv_draw_focus(stdscr, row, width, focused)
    marker = "(●)" if checked else "( )"
    attr = curses.color_pair(COLOR_SUCCESS if checked else COLOR_DIM)
    if checked or focused:
        attr |= curses.A_BOLD
    _priv_addstr(stdscr, row, 2, f"{marker} {label:<5} {detail}", width, attr)


def _settings_action_row(
    stdscr: "curses._CursesWindow",
    row: int,
    width: int,
    cursor: int,
) -> None:
    save_attr = curses.color_pair(COLOR_SUCCESS) | curses.A_BOLD
    cancel_attr = curses.color_pair(COLOR_DIM) | curses.A_BOLD
    if _settings_is_focused(cursor, "action", "save"):
        save_attr |= curses.A_REVERSE
    if _settings_is_focused(cursor, "action", "cancel"):
        cancel_attr |= curses.A_REVERSE
    _priv_addstr(stdscr, row, 2, " SAVE ", width, save_attr)
    _priv_addstr(stdscr, row, 11, " CANCEL ", width, cancel_attr)


def _settings_draw(
    stdscr: "curses._CursesWindow",
    width: int,
    models: dict[str, str],
    privileged_enabled: bool,
    privileged_agents: list[str],
    audit: bool,
    default_agent: str,
    auto_switch: bool,
    refresh_value: float | None,
    confirm_kill: bool,
    auto_sleep_hours: int | None,
    cursor: int,
    msg: str,
    msg_ok: bool,
    project_path: str | None,
    scroll_offset: int,
    model_choices: dict[str, list[str]],
) -> None:
    stdscr.move(_R_HEADER, 0)
    stdscr.clrtobot()

    attr_dim = curses.color_pair(COLOR_DIM)
    attr_head = curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD
    attr_warn = curses.color_pair(COLOR_DANGER) | curses.A_BOLD
    attr_ok = curses.color_pair(COLOR_SUCCESS) | curses.A_BOLD

    _, total_rows = _settings_layout(msg)
    viewport_rows = _priv_content_height()
    scroll_offset = max(0, min(scroll_offset, max(0, total_rows - viewport_rows)))

    def screen_row(virtual_row: int) -> int:
        return _priv_screen_row(virtual_row, scroll_offset)

    def visible(virtual_row: int) -> bool:
        return _priv_row_visible(screen_row(virtual_row))

    def section(virtual_row: int, title: str, suffix: str = "") -> None:
        if visible(virtual_row):
            _priv_section(stdscr, screen_row(virtual_row), width, title, suffix)

    def line(virtual_row: int, x: int, text: str, attr: int = 0) -> None:
        if visible(virtual_row):
            _priv_addstr(stdscr, screen_row(virtual_row), x, text, width, attr)

    _priv_addstr(stdscr, _R_HEADER, 0, "─" * width, width, attr_dim | curses.A_BOLD)
    _priv_addstr(stdscr, _R_HEADER, 1, " SETTINGS ", width, attr_head)
    _priv_addstr(
        stdscr,
        _R_HEADER + 1,
        1,
        "↑↓ navigate   Space/←→ change   S save   Esc cancel",
        width,
        attr_dim,
    )
    _priv_addstr(
        stdscr,
        _R_HEADER + 2,
        1,
        "Changes are written to .amux/config.json only when saved.",
        width,
        attr_dim,
    )

    row = 0
    section(row, "MODEL SELECTION")
    row += 1
    for agent_id in _SETTINGS_MODEL_AGENTS:
        if visible(row):
            _settings_value_row(
                stdscr,
                screen_row(row),
                width,
                cursor,
                "model",
                agent_id,
                agent_id,
                _settings_model_label(agent_id, models, model_choices),
                _settings_agent_icon(agent_id),
            )
        row += 1
    row += 1

    section(row, "PRIVILEGED MODE", "on" if privileged_enabled else "off")
    row += 1
    if visible(row):
        _settings_radio_row(
            stdscr,
            screen_row(row),
            width,
            cursor,
            "off",
            not privileged_enabled,
            "OFF",
            "ask before privileged tool use",
        )
    row += 1
    if visible(row):
        _settings_radio_row(
            stdscr,
            screen_row(row),
            width,
            cursor,
            "on",
            privileged_enabled,
            "ON",
            "pass privileged flags to selected CLIs",
        )
    row += 1
    for agent_id in _PRIV_AGENTS:
        if visible(row):
            _settings_check_row(
                stdscr,
                screen_row(row),
                width,
                cursor,
                "agent",
                agent_id,
                agent_id in set(privileged_agents),
                f"{_settings_agent_icon(agent_id)} {agent_id}",
                _PRIV_FLAGS[agent_id],
            )
        row += 1
    if visible(row):
        _settings_check_row(
            stdscr,
            screen_row(row),
            width,
            cursor,
            "audit",
            "audit",
            audit,
            "write audit log",
            _priv_short_path(_priv_audit_path(project_path), project_path),
        )
    row += 2

    section(row, "BEHAVIOR")
    row += 1
    behavior_rows = (
        ("default_agent", "default agent", _settings_agent_label(default_agent)),
        ("auto_switch", "auto-switch on create", "yes" if auto_switch else "no"),
        ("refresh", "refresh interval", _settings_choice_label(refresh_value, _SETTINGS_REFRESH_CHOICES)),
        ("confirm_kill", "confirm before kill", "yes" if confirm_kill else "no"),
        ("auto_sleep", "auto-sleep idle after", _settings_choice_label(auto_sleep_hours, _SETTINGS_SLEEP_CHOICES)),
    )
    for key, label, value_label in behavior_rows:
        if visible(row):
            _settings_value_row(
                stdscr,
                screen_row(row),
                width,
                cursor,
                "behavior",
                key,
                label,
                value_label,
            )
        row += 1
    row += 1

    section(row, "CONFIG")
    row += 1
    line(row, 2, _priv_short_path(_priv_config_path(project_path), project_path), attr_dim)
    row += 2

    section(row, "ACTIONS")
    row += 1
    if visible(row):
        _settings_action_row(stdscr, screen_row(row), width, cursor)
    if msg:
        line(row + 1, 1, msg, attr_ok if msg_ok else attr_warn)

    help_row = curses.LINES - 1
    help_text = "↑↓/jk navigate  Space/←→ change  S save  Esc/b close"
    if total_rows > viewport_rows:
        visible_start = scroll_offset + 1
        visible_end = min(total_rows, scroll_offset + viewport_rows)
        help_text = f"{visible_start}-{visible_end}/{total_rows}  {help_text}"
    _priv_addstr(stdscr, help_row, 1, help_text, width, attr_dim)

    curses.curs_set(0)
    stdscr.refresh()


def get_privileged_mode_page(
    stdscr: "curses._CursesWindow",
    width: int,
    project_path: str | None,
) -> bool:
    import settings as _settings

    loaded = _settings.load_settings(project_path)
    raw_models = loaded.get("models", {})
    if not isinstance(raw_models, dict):
        raw_models = {}
    models = {
        str(agent): str(model)
        for agent, model in raw_models.items()
        if str(agent) in _SETTINGS_MODEL_AGENTS
        and str(model).strip()
    }
    model_choices = {
        agent_id: _settings.available_models(agent_id, project_path)
        for agent_id in _SETTINGS_MODEL_AGENTS
    }

    pm = _settings.privileged_mode(project_path)
    privileged_enabled = bool(pm.get("enabled", False))
    privileged_agents = [
        agent for agent in list(pm.get("agents", _PRIV_AGENTS))
        if agent in _PRIV_AGENTS
    ] or list(_PRIV_AGENTS)
    audit = bool(pm.get("audit", True))
    default_agent = _settings.default_agent(project_path)
    if default_agent not in _SETTINGS_AGENT_OPTIONS:
        default_agent = "claude"
    auto_switch = _settings.auto_switch_on_create(project_path)
    refresh_value = _settings.refresh_interval(project_path)
    if refresh_value not in [value for value, _ in _SETTINGS_REFRESH_CHOICES]:
        refresh_value = 1.5
    confirm = _settings.confirm_kill(project_path)
    auto_sleep_hours = _settings.auto_sleep_after_hours(project_path)
    if auto_sleep_hours not in [value for value, _ in _SETTINGS_SLEEP_CHOICES]:
        auto_sleep_hours = None

    cursor = 0
    msg = ""
    msg_ok = True
    scroll_offset = 0

    stdscr.nodelay(False)
    try:
        while True:
            width = _panel_width(stdscr, width)
            scroll_offset = _settings_scroll_offset_for_cursor(cursor, scroll_offset, msg)
            _settings_draw(
                stdscr,
                width,
                models,
                privileged_enabled,
                privileged_agents,
                audit,
                default_agent,
                auto_switch,
                refresh_value,
                confirm,
                auto_sleep_hours,
                cursor,
                msg,
                msg_ok,
                project_path,
                scroll_offset,
                model_choices,
            )
            ch = stdscr.getch()

            if _is_resize(ch):
                _refresh_terminal_size(stdscr)
                continue
            if ch in (27, ord("b"), ord("B")):
                return False
            if ch in (curses.KEY_UP, ord("k")):
                cursor = (cursor - 1) % len(_settings_focus_items())
                msg = ""
                continue
            if ch in (curses.KEY_DOWN, ord("j")):
                cursor = (cursor + 1) % len(_settings_focus_items())
                msg = ""
                continue

            key_ppage = getattr(curses, "KEY_PPAGE", None)
            key_npage = getattr(curses, "KEY_NPAGE", None)
            if key_ppage is not None and ch == key_ppage:
                cursor = max(0, cursor - 5)
                msg = ""
                continue
            if key_npage is not None and ch == key_npage:
                cursor = min(len(_settings_focus_items()) - 1, cursor + 5)
                msg = ""
                continue

            kind, key = _settings_item_at_cursor(cursor)
            left_key = getattr(curses, "KEY_LEFT", -1000)
            right_key = getattr(curses, "KEY_RIGHT", -1001)
            delta = -1 if ch == left_key else 1
            change_key = ch in (
                ord(" "),
                ord("\n"),
                curses.KEY_ENTER,
                left_key,
                right_key,
            )
            if change_key:
                if kind == "model":
                    choices = _settings_model_choices(
                        key,
                        model_choices,
                        models.get(key, ""),
                    )
                    next_value = _settings_cycle_choice(models.get(key, ""), choices, delta)
                    if next_value:
                        models[key] = str(next_value)
                    else:
                        models.pop(key, None)
                    msg = ""
                    continue
                if kind == "radio":
                    if ch == left_key:
                        privileged_enabled = False
                    elif ch == right_key:
                        privileged_enabled = True
                    else:
                        privileged_enabled = key == "on"
                    msg = ""
                    continue
                if kind == "agent":
                    if key in privileged_agents:
                        privileged_agents.remove(key)
                    else:
                        privileged_agents.append(key)
                    msg = ""
                    continue
                if kind == "audit":
                    audit = not audit
                    msg = ""
                    continue
                if kind == "behavior":
                    if key == "default_agent":
                        default_agent = str(
                            _settings_cycle_choice(
                                default_agent,
                                [(agent_id, agent_id) for agent_id in _SETTINGS_AGENT_OPTIONS],
                                delta,
                            )
                        )
                    elif key == "auto_switch":
                        auto_switch = not auto_switch
                    elif key == "refresh":
                        refresh_value = _settings_cycle_choice(
                            refresh_value,
                            _SETTINGS_REFRESH_CHOICES,
                            delta,
                        )
                    elif key == "confirm_kill":
                        confirm = not confirm
                    elif key == "auto_sleep":
                        auto_sleep_hours = _settings_cycle_choice(
                            auto_sleep_hours,
                            _SETTINGS_SLEEP_CHOICES,
                            delta,
                        )
                    msg = ""
                    continue
                if kind == "action":
                    if ch not in (ord(" "), ord("\n"), curses.KEY_ENTER):
                        continue
                    if key == "cancel":
                        return False
                    ch = ord("s")

            if ch in (ord("s"), ord("S")):
                save_cursor = _settings_focus_index("action", "save")
                if save_cursor is not None:
                    cursor = save_cursor
                if privileged_enabled and not privileged_agents:
                    msg = "Select at least one privileged agent before saving"
                    msg_ok = False
                    continue
                ordered_privileged = [
                    agent for agent in _PRIV_AGENTS if agent in set(privileged_agents)
                ]
                _settings.save_general_settings(
                    project_path,
                    models,
                    privileged_enabled,
                    ordered_privileged,
                    audit,
                    default_agent,
                    auto_switch,
                    refresh_value,
                    confirm,
                    auto_sleep_hours,
                )
                msg = "Saved."
                msg_ok = True
                scroll_offset = _settings_scroll_offset_for_cursor(cursor, scroll_offset, msg)
                _settings_draw(
                    stdscr,
                    width,
                    models,
                    privileged_enabled,
                    ordered_privileged,
                    audit,
                    default_agent,
                    auto_switch,
                    refresh_value,
                    confirm,
                    auto_sleep_hours,
                    cursor,
                    msg,
                    msg_ok,
                    project_path,
                    scroll_offset,
                    model_choices,
                )
                stdscr.getch()
                return True
    finally:
        curses.curs_set(0)
        stdscr.nodelay(True)
        _clear_panel(stdscr)
