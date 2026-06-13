import curses
from pathlib import Path

from config import (
    COLOR_AI_CLAUDE, COLOR_AI_CODEX, COLOR_AI_DEVIN, COLOR_AI_GEMINI,
    COLOR_AI_OPEN, COLOR_DIM, COLOR_DANGER, COLOR_HL, COLOR_PRIMARY,
    COLOR_SUCCESS, COLOR_WARNING, ICONS,
)

_AI_TYPE_COLOR = {
    "claude":   COLOR_AI_CLAUDE,
    "codex":    COLOR_AI_CODEX,
    "devin":    COLOR_AI_DEVIN,
    "gemini":   COLOR_AI_GEMINI,
    "opencode": COLOR_AI_OPEN,
    "none":     COLOR_DIM,
}

_FILTER_TEXT = "FILTER"
_FILTER_ACTIVE_TEXT = "FILTER*"
_QUIT_TEXT = "QUIT"
SESSION_LIST_START_ROW = 4
SESSION_ROW_HEIGHT = 1
SESSION_TAGS_PER_LINE = 1
SESSION_MAX_TAG_LINES = 3
SESSION_ACTION_CELL_WIDTH = 3
SESSION_ACTION_MIN_NAME_WIDTH = 4
SESSION_ACTION_DEFAULT_NAME_START = 7


def init_colors() -> None:
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(COLOR_PRIMARY,   141, -1)
    curses.init_pair(COLOR_SUCCESS,   114, -1)
    curses.init_pair(COLOR_DANGER,    196, -1)
    curses.init_pair(COLOR_DIM,       242, -1)
    curses.init_pair(COLOR_AI_CLAUDE, 208, -1)
    curses.init_pair(COLOR_AI_CODEX,   81, -1)
    curses.init_pair(COLOR_AI_OPEN,   170, -1)
    curses.init_pair(COLOR_WARNING,   226, -1)
    curses.init_pair(COLOR_AI_DEVIN,   39, -1)
    curses.init_pair(COLOR_AI_GEMINI,  45, -1)
    curses.init_pair(COLOR_HL,        255, 238)


def draw_pill(
    stdscr: "curses._CursesWindow",
    y: int,
    x: int,
    text: str,
    color_pair: int,
    bold: bool = False,
    reverse: bool = False,
) -> None:
    attr = curses.color_pair(color_pair)
    if bold:    attr |= curses.A_BOLD
    if reverse: attr |= curses.A_REVERSE
    try:
        stdscr.attron(attr)
    except curses.error:
        return
    try:
        stdscr.addstr(y, x, f" {text} ")
    except curses.error:
        pass
    finally:
        try:
            stdscr.attroff(attr)
        except curses.error:
            pass


def draw_header(
    stdscr: "curses._CursesWindow",
    width: int,
    privileged: bool = False,
    project_path: str | None = None,
) -> None:
    attr = curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD
    project_name = _project_header_name(project_path)
    marker = "⚡" if privileged else "SESSIONS"
    title = f" AMUX {marker} "
    if project_name:
        title = f" AMUX {marker}: {project_name} "
    display_title = _truncate_header_title(title, width)
    try:
        stdscr.attron(attr)
        stdscr.addstr(0, 0, " " * width)
        stdscr.addstr(0, max(0, (width - len(display_title)) // 2), display_title)
        stdscr.attroff(attr)
    except curses.error:
        try:
            stdscr.attroff(attr)
        except curses.error:
            pass


def _project_header_name(project_path: str | None) -> str:
    path = str(project_path or "").strip()
    if not path:
        return ""
    name = Path(path).name
    return name or path


def _truncate_header_title(title: str, width: int) -> str:
    if width <= 0:
        return ""
    if len(title) <= width:
        return title
    if width == 1:
        return "…"
    return title[:width - 1] + "…"


def _session_type(session: dict | None) -> str:
    if not session:
        return "none"
    return session.get("type") or "none"


def status_pill_width(session: dict | None) -> int:
    """Number of columns the read-only selected-session status occupies."""
    kind = _session_type(session)
    return 2 + len(f"{ICONS.get(kind, ICONS['ai'])} {kind.upper()}")


def _pill_width(text: str) -> int:
    return 2 + len(text)


def action_bar_bounds(
    current_session: dict | None,
    width: int,
    agent_filter_active: bool = False,
) -> dict:
    status_end = status_pill_width(current_session)
    filter_text = _FILTER_ACTIVE_TEXT if agent_filter_active else _FILTER_TEXT
    filter_start = status_end + 1
    filter_end = filter_start + _pill_width(filter_text)
    quit_start = max(0, width - _pill_width(_QUIT_TEXT))

    bounds = {
        "status": (0, status_end),
        "filter": None,
        "quit": None,
    }
    if filter_end < quit_start:
        bounds["filter"] = (filter_start, filter_end)
    if status_end < quit_start:
        bounds["quit"] = (quit_start, quit_start + _pill_width(_QUIT_TEXT))
    return bounds


def draw_action_bar(
    stdscr: "curses._CursesWindow",
    width: int,
    current_session: dict | None,
    agent_filter_active: bool = False,
) -> None:
    """Draw the action bar: selected-session type, FILTER, and QUIT."""
    kind = _session_type(current_session)
    status_text = f"{ICONS.get(kind, ICONS['ai'])} {kind.upper()}"
    bounds = action_bar_bounds(current_session, width, agent_filter_active)
    try:
        stdscr.addstr(2, 0, " " * max(0, width))
    except curses.error:
        pass
    draw_pill(stdscr, 2, 0, status_text, _AI_TYPE_COLOR.get(kind, COLOR_DIM), bold=True)

    if bounds["filter"]:
        filter_text = _FILTER_ACTIVE_TEXT if agent_filter_active else _FILTER_TEXT
        filter_color = COLOR_SUCCESS if agent_filter_active else COLOR_PRIMARY
        draw_pill(
            stdscr, 2, bounds["filter"][0], filter_text, filter_color,
            bold=True, reverse=True,
        )
    if bounds["quit"]:
        draw_pill(stdscr, 2, bounds["quit"][0], _QUIT_TEXT, COLOR_DANGER, bold=True, reverse=True)


def row_action_legend() -> str:
    return f"{ICONS['auto_retry']} retry  {ICONS['import']} switch  {ICONS['kill']} kill"


def draw_divider(
    stdscr: "curses._CursesWindow",
    y: int,
    width: int,
    label: str | None = None,
) -> None:
    attr = curses.color_pair(COLOR_DIM)
    try:
        stdscr.attron(attr)
        stdscr.addstr(y, 0, "─" * width)
        if label and width >= len(label) + 4:
            stdscr.addstr(y, 1, f" {label} "[:max(0, width - 2)])
        stdscr.attroff(attr)
    except curses.error:
        try:
            stdscr.attroff(attr)
        except curses.error:
            pass


def draw_sessions(
    stdscr: "curses._CursesWindow",
    sessions: list,
    width: int,
    height: int,
    scroll_offset: int = 0,
    cursor_index: int | None = None,
    empty_label: str = "No sessions",
    search_active: bool = False,
) -> int:
    """Draw session rows with dynamic tag detail lines. Returns the next unused y."""
    y = SESSION_LIST_START_ROW
    if not sessions:
        try:
            stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
            stdscr.addstr(y, 1, empty_label[:max(0, width - 2)])
            stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
        except curses.error:
            pass
        return y + 1

    visible = visible_session_indices(sessions, scroll_offset, height)
    for render_index, (item, y) in enumerate(
        visible_render_items(sessions, scroll_offset, height),
        start=scroll_offset,
    ):
        if _render_item_kind(item) == "header":
            draw_group_header(
                stdscr,
                y,
                _render_item_group(item),
                _render_item_count(item),
                _render_item_visible(item),
                width,
                search_active,
            )
            continue
        session = _render_item_session(item)
        index = _render_item_session_index(item, render_index)
        if session is None or index is None:
            continue
        _draw_session_row(
            stdscr,
            y,
            session,
            width,
            highlight=index == cursor_index,
            max_y=height - 1,
        )
    draw_scroll_indicator(stdscr, width, sessions, visible)
    if visible:
        last_item, last_y = visible_render_items(sessions, scroll_offset, height)[-1]
        return last_y + _render_item_height(last_item)
    return y


def _render_item_kind(item: object) -> str:
    if hasattr(item, "kind"):
        return str(getattr(item, "kind"))
    if isinstance(item, dict) and item.get("kind") in ("header", "session"):
        return str(item.get("kind"))
    return "session"


def _render_item_group(item: object) -> dict | None:
    if hasattr(item, "group"):
        return getattr(item, "group")
    if isinstance(item, dict) and _render_item_kind(item) == "header":
        group = item.get("group")
        return group if isinstance(group, dict) else None
    return None


def _render_item_count(item: object) -> int:
    if hasattr(item, "count"):
        return int(getattr(item, "count") or 0)
    if isinstance(item, dict):
        try:
            return int(item.get("count") or 0)
        except (TypeError, ValueError):
            return 0
    return 0


def _render_item_visible(item: object) -> int:
    if hasattr(item, "visible"):
        return int(getattr(item, "visible") or 0)
    if isinstance(item, dict):
        try:
            return int(item.get("visible") or 0)
        except (TypeError, ValueError):
            return 0
    return 0


def _render_item_session(item: object) -> dict | None:
    if _render_item_kind(item) != "session":
        return None
    if hasattr(item, "session"):
        session = getattr(item, "session")
        return session if isinstance(session, dict) else None
    if isinstance(item, dict) and "session" in item:
        session = item.get("session")
        return session if isinstance(session, dict) else None
    return item if isinstance(item, dict) else None


def _render_item_session_index(item: object, fallback: int | None = None) -> int | None:
    if _render_item_kind(item) != "session":
        return None
    if hasattr(item, "session_index"):
        value = getattr(item, "session_index")
        return int(value) if value is not None else fallback
    if isinstance(item, dict) and "session_index" in item:
        value = item.get("session_index")
        return int(value) if value is not None else fallback
    return fallback


def _render_item_height(item: object) -> int:
    if _render_item_kind(item) == "header":
        return 1
    session = _render_item_session(item)
    return session_row_height(session or {})


def _session_count(items: list) -> int:
    return sum(1 for item in items if _render_item_kind(item) == "session")


def _session_ordinals(items: list) -> dict[int, int]:
    ordinals = {}
    ordinal = 0
    for fallback, item in enumerate(items):
        if _render_item_kind(item) != "session":
            continue
        index = _render_item_session_index(item, fallback)
        if index is not None:
            ordinals[index] = ordinal
        ordinal += 1
    return ordinals


def draw_group_header(
    stdscr: "curses._CursesWindow",
    y: int,
    group: dict | None,
    count: int,
    visible: int,
    width: int,
    search_active: bool,
) -> None:
    name = str((group or {}).get("name") or "UNGROUPED")[:20]
    color = int((group or {}).get("color") or COLOR_DIM)
    collapsed = bool((group or {}).get("collapsed", False))
    max_value = (group or {}).get("max")
    over_limit = bool(max_value is not None and count > int(max_value))
    if search_active and visible != count:
        count_label = f"{visible}/{count}"
    elif over_limit:
        count_label = f"{count}/{max_value}"
    else:
        count_label = str(count)
    arrow = ""
    if group is not None:
        arrow = "▸" if collapsed and not search_active else "▾"
    suffix = f" {count_label} {arrow}".rstrip()
    warning = " !" if over_limit else ""
    prefix = f"── {name} "
    fill = max(1, width - len(prefix) - len(suffix) - len(warning))
    line = f"{prefix}{'─' * fill}{suffix}"
    try:
        stdscr.attron(curses.color_pair(color))
        stdscr.addstr(y, 0, line[:width])
        stdscr.attroff(curses.color_pair(color))
        if warning and width > 1:
            stdscr.attron(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
            stdscr.addstr(y, max(0, width - len(warning)), warning[:width])
            stdscr.attroff(curses.color_pair(COLOR_DANGER) | curses.A_BOLD)
    except curses.error:
        pass


def visible_render_items(
    sessions: list,
    scroll_offset: int,
    height: int,
) -> list[tuple[object, int]]:
    y = SESSION_LIST_START_ROW
    visible: list[tuple[object, int]] = []
    if not sessions:
        return visible
    start = max(0, min(scroll_offset, len(sessions) - 1))
    for item in sessions[start:]:
        row_height = _render_item_height(item)
        if y >= height - 1:
            break
        visible.append((item, y))
        y += row_height
    return visible


def visible_session_indices(
    sessions: list,
    scroll_offset: int,
    height: int,
) -> list[tuple[int, int]]:
    """Return visible `(session_index, row_y)` pairs for the current viewport."""
    visible: list[tuple[int, int]] = []
    for fallback, (item, y) in enumerate(visible_render_items(sessions, scroll_offset, height)):
        if _render_item_kind(item) != "session":
            continue
        index = _render_item_session_index(item, scroll_offset + fallback)
        if index is not None:
            visible.append((index, y))
    return visible


def draw_scroll_indicator(
    stdscr: "curses._CursesWindow",
    width: int,
    sessions: list,
    visible: list[tuple[int, int]],
) -> None:
    if not sessions or not visible:
        return
    ordinals = _session_ordinals(sessions)
    total = _session_count(sessions)
    first = ordinals.get(visible[0][0], visible[0][0])
    last = ordinals.get(visible[-1][0], visible[-1][0])
    if first == 0 and last == total - 1:
        return
    label = f"{first + 1}-{last + 1}/{total}"
    x = max(0, width - len(label) - 1)
    if x <= 0:
        return
    try:
        stdscr.attron(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
        stdscr.addstr(SESSION_LIST_START_ROW - 1, x, label)
        stdscr.attroff(curses.color_pair(COLOR_DIM) | curses.A_BOLD)
    except curses.error:
        pass


def _session_tags(session: dict) -> list[str]:
    tags = session.get("tags")
    if not isinstance(tags, list):
        return []
    return [str(tag).strip() for tag in tags if str(tag).strip()]


def _tag_lines(tags: list[str]) -> list[str]:
    lines = []
    visible = tags[:SESSION_TAGS_PER_LINE * SESSION_MAX_TAG_LINES]
    for start in range(0, len(visible), SESSION_TAGS_PER_LINE):
        lines.append(" ".join(f"#{tag}" for tag in visible[start:start + SESSION_TAGS_PER_LINE]))
    remaining = len(tags) - len(visible)
    if remaining > 0 and lines:
        lines[-1] = f"{lines[-1]} +{remaining}"
    return lines


def _normalized_text(value: object) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _session_metadata(session: dict) -> list[str]:
    meta = []
    session_name = _normalized_text(session.get("name"))
    if session.get("favorite"):
        meta.append("*")
    if session.get("sleeping"):
        meta.append("sleep")
    elif session.get("activity_state") == "stale":
        meta.append("stale")
    git_branch = str(session.get("git_branch") or "").strip()
    if git_branch and _normalized_text(git_branch) != session_name:
        dirty = "*" if session.get("git_dirty") else ""
        meta.append(f"{git_branch}{dirty}")
    note = str(session.get("note") or "").strip()
    if note and _normalized_text(note) != session_name:
        meta.append(note)
    return meta


def _session_detail_lines(session: dict) -> list[str]:
    session_name = _normalized_text(session.get("name"))
    tags = [
        tag for tag in _session_tags(session)
        if _normalized_text(tag) != session_name
    ]
    tag_lines = _tag_lines(tags)
    if tag_lines:
        lines = [tag_lines[0]]
        lines.extend(tag_lines[1:])
    else:
        lines = []

    meta = _session_metadata(session)
    if meta:
        meta_label = "  ".join(meta)
        if lines:
            lines[-1] = f"{lines[-1]}  {meta_label}"
        else:
            lines = [meta_label]
    return lines


def session_row_height(session: dict) -> int:
    return 1 + len(_session_detail_lines(session))


def session_index_at_row(
    y: int,
    sessions: int | list,
    scroll_offset: int = 0,
) -> int | None:
    if y < SESSION_LIST_START_ROW:
        return None
    if isinstance(sessions, int):
        index = scroll_offset + (y - SESSION_LIST_START_ROW) // SESSION_ROW_HEIGHT
        return index if 0 <= index < sessions else None

    current_y = SESSION_LIST_START_ROW
    start = max(0, min(scroll_offset, len(sessions)))
    for fallback, item in enumerate(sessions[start:], start=start):
        next_y = current_y + _render_item_height(item)
        if current_y <= y < next_y:
            return _render_item_session_index(item, fallback)
        current_y = next_y
    return None


def session_row_is_action_line(
    y: int,
    sessions: list | None = None,
    scroll_offset: int = 0,
) -> bool:
    if sessions is None:
        return (y - SESSION_LIST_START_ROW) % SESSION_ROW_HEIGHT == 0
    if y < SESSION_LIST_START_ROW:
        return False
    current_y = SESSION_LIST_START_ROW
    start = max(0, min(scroll_offset, len(sessions)))
    for item in sessions[start:]:
        row_height = _render_item_height(item)
        if current_y <= y < current_y + row_height:
            return _render_item_kind(item) == "session" and y == current_y
        current_y += row_height
    return False


def session_row_action_bounds(width: int) -> dict[str, tuple[int, int] | None]:
    min_action_start = (
        SESSION_ACTION_DEFAULT_NAME_START
        + SESSION_ACTION_MIN_NAME_WIDTH
    )
    retry_start = max(0, width - (SESSION_ACTION_CELL_WIDTH * 3))
    import_start = max(0, width - (SESSION_ACTION_CELL_WIDTH * 2))
    kill_start = max(0, width - SESSION_ACTION_CELL_WIDTH)
    retry_bounds = None
    import_bounds = None
    kill_bounds = None
    if kill_start > min_action_start:
        kill_bounds = (kill_start, width)
    if import_start > min_action_start:
        import_bounds = (import_start, kill_start)
    if retry_start > min_action_start:
        retry_bounds = (retry_start, import_start)
    return {
        "retry": retry_bounds,
        "import": import_bounds,
        "kill": kill_bounds,
    }


def draw_error(
    stdscr: "curses._CursesWindow",
    msg: str,
    height: int,
    width: int,
    severity: str = "error",
) -> None:
    if not msg:
        return
    color = COLOR_DANGER if severity == "error" else COLOR_SUCCESS
    attr = curses.color_pair(color) | curses.A_BOLD
    try:
        stdscr.attron(attr)
        stdscr.addstr(height - 1, 1, f"! {msg}"[:width - 2])
        stdscr.attroff(attr)
    except curses.error:
        try:
            stdscr.attroff(attr)
        except curses.error:
            pass


def draw_inline_search(
    stdscr: "curses._CursesWindow",
    query: str,
    height: int,
    width: int,
    visible_count: int,
    total_count: int,
) -> None:
    y = max(0, height - 2)
    status = f"{visible_count}/{total_count}" if total_count else "0/0"
    status_x = max(0, width - len(status) - 1)
    text_width = max(0, status_x - 2)
    query_width = max(0, text_width - 2)
    visible_query = query[-query_width:] if query_width else ""
    label = f"/ {visible_query}"
    try:
        stdscr.attron(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
        stdscr.addstr(y, 0, " " * width)
        stdscr.addstr(y, 1, label[:text_width])
        stdscr.attroff(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
        stdscr.attron(curses.color_pair(COLOR_DIM))
        stdscr.addstr(y, status_x, status[:max(0, width - status_x)])
        stdscr.attroff(curses.color_pair(COLOR_DIM))
    except curses.error:
        pass


def _draw_session_row(
    stdscr: "curses._CursesWindow",
    y: int,
    session: dict,
    width: int,
    highlight: bool = False,
    max_y: int | None = None,
) -> None:
    if max_y is not None and y >= max_y:
        return

    is_curr = bool(session.get("is_current"))

    sleeping = bool(session.get("sleeping"))
    highlight_current = highlight

    if highlight_current:
        stdscr.attron(curses.color_pair(COLOR_HL))
        for offset in range(session_row_height(session)):
            if max_y is not None and y + offset >= max_y:
                break
            try:
                stdscr.addstr(y + offset, 0, " " * width)
            except curses.error:
                pass

    stale = session.get("activity_state") == "stale" and not sleeping
    retry_capable = (
        str(session.get("source_agent_id") or session.get("type") or "")
        in ("claude", "codex", "devin", "gemini")
    )

    # Status dot
    if stale:
        dot_icon = ICONS["ai"]
        dot_color = COLOR_DANGER
    else:
        dot_icon = ICONS["active"] if session.get("attached") else ICONS["idle"]
        dot_color = COLOR_DIM if sleeping else (COLOR_SUCCESS if is_curr else COLOR_DIM)
    dot_attr = curses.color_pair(dot_color)
    try:
        stdscr.attron(dot_attr)
        stdscr.addstr(y, 1, dot_icon)
    except curses.error:
        pass
    finally:
        try:
            stdscr.attroff(dot_attr)
        except curses.error:
            pass

    # AI badge pill
    x = 3
    kind = str(session.get("type") or "")
    if kind:
        color = _AI_TYPE_COLOR.get(kind, COLOR_AI_OPEN)
        draw_pill(stdscr, y, x, ICONS.get(kind, ICONS["ai"]), color, bold=not sleeping)
        x += 4

    label = str(session["name"])

    # Row action icons.
    bounds = session_row_action_bounds(width)
    action_starts = [
        bound[0] for bound in bounds.values()
        if bound is not None
    ]
    label_end = (min(action_starts) - 1) if action_starts else width
    label_width = max(0, label_end - x)

    name_attr = curses.A_BOLD if session.get("attached") else curses.A_NORMAL
    if sleeping:
        name_attr = curses.color_pair(COLOR_DIM)
    try:
        if label_width > 0:
            stdscr.addstr(y, x, label[:label_width], name_attr)
    except curses.error:
        pass

    for offset, meta_label in enumerate(_session_detail_lines(session), start=1):
        if max_y is not None and y + offset >= max_y:
            break
        try:
            stdscr.addstr(
                y + offset,
                3,
                meta_label[:max(0, width - 4)],
                curses.color_pair(COLOR_DIM),
            )
        except curses.error:
            pass

    if bounds["import"]:
        stdscr.attron(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)
        try:
            stdscr.addstr(y, bounds["import"][0], ICONS["import"])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(COLOR_PRIMARY) | curses.A_BOLD)

    if bounds.get("retry") and retry_capable:
        retry_attr = curses.color_pair(COLOR_WARNING)
        if session.get("auto_retry"):
            retry_attr |= curses.A_BOLD
        stdscr.attron(retry_attr)
        try:
            stdscr.addstr(y, bounds["retry"][0], ICONS["auto_retry"])
        except curses.error:
            pass
        stdscr.attroff(retry_attr)

    if bounds["kill"]:
        stdscr.attron(curses.color_pair(COLOR_DANGER))
        try:
            stdscr.addstr(y, bounds["kill"][0], ICONS["kill"])
        except curses.error:
            pass
        stdscr.attroff(curses.color_pair(COLOR_DANGER))

    if highlight_current:
        stdscr.attroff(curses.color_pair(COLOR_HL))
