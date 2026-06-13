import curses
import re
import time

import groups as group_model
import settings as _settings
import tmux_client as tmux
from config import AGENTS, ERROR_DISPLAY_SECS, REFRESH_INTERVAL, SLEEP_INTERVAL
from input import (
    BACK, CLONE, NEW_GROUP, UNGROUPED, confirm_action, get_agent_choice_form,
    get_agent_filter_panel, get_group_picker,
    get_command_palette, get_keyboard_help, get_new_session_form,
    get_privileged_mode_page, get_resumable_session_picker,
    get_session_name, get_text_input,
)
from renderer import (
    action_bar_bounds, draw_action_bar, draw_divider, draw_error, draw_header,
    draw_inline_search, draw_sessions, init_colors, row_action_legend,
    session_index_at_row, session_row_action_bounds, session_row_height,
    session_row_is_action_line, visible_render_items, visible_session_indices,
)


class App:
    def __init__(self) -> None:
        _settings.preload_model_discovery()
        self.sessions:            list[dict] = []
        self.last_update:         float      = 0.0
        self.error_msg:           str        = ""
        self.error_time:          float      = 0.0
        self.error_severity:      str        = "error"
        self.running:             bool       = True
        self.selected_agent_idx:  int        = self._agent_index(
            _settings.default_agent()
        )
        self.project_filter_only: bool       = False
        self.agent_filters:       set[str]   = set()
        self.tag_filters:         set[str]   = set()
        self.cursor_index:        int | None = None
        self.scroll_offset:       int        = 0
        self.search_active:       bool       = False
        self.search_query:        str        = ""
        self._last_screen_size:   tuple[int, int] | None = None
        self._last_mouse_pos:     tuple[int, int] | None = None
        self._last_mouse_time:    float      = 0.0
        self.group_data:          dict       = {
            "version": group_model.GROUPS_VERSION,
            "groups": [],
            "order": [],
            "assignments": {},
            "session_order": {},
        }
        self.groups:              list[dict] = []
        self.group_order:         list[str]  = []
        self.assignments:         dict[str, str] = {}
        self.session_order:       dict[str, list[str]] = {}
        self._groups_project_path: str | None = None

    # ── State helpers ──────────────────────────────────────────────────────────

    def _agent_index(self, agent_id: str) -> int:
        return next(
            (index for index, agent in enumerate(AGENTS) if agent["id"] == agent_id),
            0,
        )

    def _refresh(self) -> None:
        cursor_name = self._cursor_session_name()
        sessions = tmux.get_sessions()
        project_path = tmux.current_project_path()
        self._auto_sleep_idle_sessions(sessions, project_path)
        self._load_groups(project_path)
        if self.project_filter_only:
            sessions = [
                session for session in sessions
                if session.get("is_current") or session.get("project_path") == project_path
            ]
        if self.agent_filters:
            sessions = [
                session for session in sessions
                if (
                    session.get("is_current")
                    or self._session_agent_kind(session) in self.agent_filters
                )
            ]
        if self.tag_filters:
            sessions = [
                session for session in sessions
                if (
                    session.get("is_current")
                    or bool(self._session_tags(session) & self.tag_filters)
                )
            ]
        self.sessions    = sessions
        self.last_update = time.time()
        self._set_cursor_by_name(cursor_name)

    def _auto_sleep_idle_sessions(self, sessions: list[dict], project_path: str) -> None:
        hours = _settings.auto_sleep_after_hours(project_path)
        if hours is None:
            return

        cutoff = time.time() - hours * 3600
        for session in sessions:
            if session.get("sleeping"):
                continue
            last_activity = session.get("last_activity_at")
            if not isinstance(last_activity, (int, float)) or last_activity > cutoff:
                continue
            name = str(session.get("name") or "")
            if not name:
                continue
            ok, _ = tmux.set_session_flag(
                name,
                "sleeping",
                True,
                str(session.get("project_path") or project_path),
            )
            if ok:
                session["sleeping"] = True

    def _replace_group_state(self, data: dict) -> None:
        normalized = group_model.normalize_data(data)
        self.group_data = normalized
        self.groups = list(normalized["groups"])
        self.group_order = list(normalized["order"])
        self.assignments = dict(normalized["assignments"])
        self.session_order = {
            group_id: list(names)
            for group_id, names in normalized["session_order"].items()
        }

    def _current_group_state(self) -> dict:
        return {
            "version": group_model.GROUPS_VERSION,
            "groups": self.groups,
            "order": self.group_order,
            "assignments": self.assignments,
            "session_order": self.session_order,
        }

    def _load_groups(self, project_path: str | None = None) -> None:
        if project_path == self._groups_project_path and self.groups:
            return
        try:
            self._replace_group_state(group_model.load_groups(project_path))
            self._groups_project_path = project_path
        except Exception:
            self._replace_group_state(group_model.default_data())
            self._groups_project_path = project_path

    def _save_groups(self) -> None:
        try:
            project_path = self._groups_project_path or tmux.current_project_path()
            group_model.save_groups(project_path, self._current_group_state())
            self._groups_project_path = project_path
        except OSError as exc:
            self._set_error(str(exc))

    def _build_render_list(self, sessions: list[dict] | None = None) -> list:
        display_sessions = sessions if sessions is not None else self._display_sessions()
        if not self.groups:
            return display_sessions
        return group_model.build_render_list(
            self.groups,
            self.group_order,
            self.assignments,
            self.session_order,
            display_sessions,
            self.search_query,
            self.sessions,
        )

    def _render_index_for_session(
        self,
        session_index: int,
        sessions: list[dict] | None = None,
    ) -> int | None:
        for render_index, item in enumerate(self._build_render_list(sessions)):
            kind = getattr(item, "kind", None)
            if isinstance(item, dict):
                kind = item.get("kind", "session")
            if kind != "session":
                continue
            item_session_index = getattr(item, "session_index", None)
            if isinstance(item, dict):
                item_session_index = item.get("session_index", render_index)
            if item_session_index == session_index:
                return render_index
        return None

    def _rendered_session_indices(
        self,
        sessions: list[dict] | None = None,
    ) -> list[int]:
        display_sessions = sessions if sessions is not None else self._display_sessions()
        indices: list[int] = []
        for render_index, item in enumerate(self._build_render_list(display_sessions)):
            kind = getattr(item, "kind", None)
            if isinstance(item, dict):
                kind = item.get("kind", "session")
            if kind != "session":
                continue
            session_index = getattr(item, "session_index", None)
            if isinstance(item, dict):
                session_index = item.get("session_index", render_index)
            if (
                isinstance(session_index, int)
                and 0 <= session_index < len(display_sessions)
            ):
                indices.append(session_index)
        return indices

    def _nearest_rendered_session_index(
        self,
        target: int | None,
        rendered_indices: list[int],
    ) -> int | None:
        if not rendered_indices:
            return None
        if target is None:
            return rendered_indices[0]
        for index in rendered_indices:
            if index >= target:
                return index
        return rendered_indices[-1]

    def _group_id_for_session_name(self, name: str | None) -> str | None:
        if not name:
            return None
        group_id = group_model.group_for_session(self.assignments, name)
        group_ids = {str(group.get("id")) for group in self.groups}
        return group_id if group_id in group_ids else None

    def _selected_session_group_id(self) -> str | None:
        session = self._selected_session()
        return self._group_id_for_session_name(str(session.get("name") or "")) if session else None

    def _assign_session_to_group(
        self,
        session_name: str,
        group_id: str | None,
    ) -> None:
        self.assignments, self.session_order = group_model.remove_session(
            self.assignments,
            self.session_order,
            session_name,
        )
        self.assignments = group_model.assign(self.assignments, session_name, group_id)
        self._save_groups()

    def _remove_session_from_groups(self, session_name: str) -> None:
        self.assignments, self.session_order = group_model.remove_session(
            self.assignments,
            self.session_order,
            session_name,
        )
        self._save_groups()

    def _rename_session_in_groups(self, old_name: str, new_name: str) -> None:
        self.assignments, self.session_order = group_model.rename_session(
            self.assignments,
            self.session_order,
            old_name,
            new_name,
        )
        self._save_groups()

    def _set_error(self, msg: str) -> None:
        self.error_msg  = msg
        self.error_time = time.time()
        self.error_severity = "error"

    def _set_info(self, msg: str) -> None:
        self.error_msg  = msg
        self.error_time = time.time()
        self.error_severity = "info"

    def _clear_error(self) -> None:
        self.error_msg = ""
        self.error_time = 0.0
        self.error_severity = "error"

    def _selected_agent(self) -> dict:
        return AGENTS[self.selected_agent_idx]

    def _current_session(self) -> dict | None:
        return next((s for s in self.sessions if s["is_current"]), None)

    def _session_agent_kind(self, session: dict) -> str:
        return str(session.get("type") or "none")

    def _session_tags(self, session: dict) -> set[str]:
        tags = session.get("tags")
        if not isinstance(tags, list):
            return set()
        return {str(tag).strip() for tag in tags if str(tag).strip()}

    def _agent_filter_active(self) -> bool:
        return bool(self.agent_filters or self.tag_filters)

    def _available_filter_tags(self) -> list[str]:
        sessions = tmux.get_sessions()
        if self.project_filter_only:
            project_path = tmux.current_project_path()
            sessions = [
                session for session in sessions
                if session.get("is_current") or session.get("project_path") == project_path
            ]
        tags = set(self.tag_filters)
        for session in sessions:
            tags.update(self._session_tags(session))
        return sorted(tags)

    def _session_search_text(self, session: dict) -> str:
        parts = [
            session.get("name"),
            session.get("type"),
            session.get("source_agent_id"),
            session.get("project_path"),
            session.get("git_branch"),
            session.get("note"),
        ]
        parts.extend(self._session_tags(session))
        return " ".join(str(part or "") for part in parts).lower()

    def _fuzzy_match(self, text: str, query: str) -> bool:
        if query in text:
            return True
        cursor = 0
        for char in query:
            cursor = text.find(char, cursor)
            if cursor < 0:
                return False
            cursor += 1
        return True

    def _session_matches_search(self, session: dict) -> bool:
        query = self.search_query.strip().lower()
        if not query:
            return True
        text = self._session_search_text(session)
        return all(
            self._fuzzy_match(text, token)
            for token in re.split(r"\s+", query)
            if token
        )

    def _display_sessions(self) -> list[dict]:
        if not self.search_query.strip():
            return list(self.sessions)
        return [
            session for session in self.sessions
            if self._session_matches_search(session)
        ]

    def _empty_state_label(self, display_sessions: list[dict]) -> str:
        if display_sessions:
            return ""
        if self.search_query.strip():
            return "No sessions match search"
        if self._agent_filter_active() or self.project_filter_only:
            return "No sessions match filters"
        return "No sessions"

    def _cursor_session_name(self) -> str | None:
        sessions = self._display_sessions()
        if self.cursor_index is None or not (0 <= self.cursor_index < len(sessions)):
            current = self._current_session()
            return str(current.get("name") or "") if current else None
        return str(sessions[self.cursor_index].get("name") or "")

    def _set_cursor_by_name(self, name: str | None) -> None:
        sessions = self._display_sessions()
        if not sessions:
            self.cursor_index = None
            self.scroll_offset = 0
            return
        rendered_indices = self._rendered_session_indices(sessions)
        if not rendered_indices:
            self.cursor_index = None
            self.scroll_offset = 0
            return
        if name:
            for index, session in enumerate(sessions):
                if str(session.get("name") or "") == name and index in rendered_indices:
                    self.cursor_index = index
                    render_index = self._render_index_for_session(index, sessions)
                    if render_index is not None:
                        self.scroll_offset = min(self.scroll_offset, render_index)
                    return
        current = next((
            index for index, session in enumerate(sessions)
            if session.get("is_current") and index in rendered_indices
        ), None)
        self.cursor_index = (
            current
            if current is not None
            else self._nearest_rendered_session_index(self.cursor_index, rendered_indices)
        )
        render_index = self._render_index_for_session(self.cursor_index, sessions)
        if render_index is not None:
            self.scroll_offset = min(self.scroll_offset, render_index)

    def _sync_cursor(self, sessions: list[dict] | None = None) -> None:
        sessions = sessions if sessions is not None else self._display_sessions()
        if not sessions:
            self.cursor_index = None
            self.scroll_offset = 0
            return
        if self.cursor_index is None or not (0 <= self.cursor_index < len(sessions)):
            self._set_cursor_by_name(None)
            return
        render_list = self._build_render_list(sessions)
        self.scroll_offset = max(0, min(self.scroll_offset, max(0, len(render_list) - 1)))
        rendered_indices = self._rendered_session_indices(sessions)
        if self.cursor_index not in rendered_indices:
            self.cursor_index = self._nearest_rendered_session_index(
                self.cursor_index,
                rendered_indices,
            )

    def _session_list_height(self, height: int) -> int:
        return max(0, height - 1) if self.search_active else height

    def _ensure_cursor_visible(self, height: int) -> None:
        sessions = self._display_sessions()
        self._sync_cursor(sessions)
        if self.cursor_index is None or not sessions:
            return
        list_height = self._session_list_height(height)
        render_list = self._build_render_list(sessions)
        cursor_render_index = self._render_index_for_session(self.cursor_index, sessions)
        if cursor_render_index is None:
            return
        if cursor_render_index < self.scroll_offset:
            self.scroll_offset = cursor_render_index

        for _ in range(len(render_list) + 1):
            visible = visible_session_indices(render_list, self.scroll_offset, list_height)
            if any(index == self.cursor_index for index, _row in visible):
                return
            if self.scroll_offset >= cursor_render_index:
                return
            self.scroll_offset += 1

    def _selected_session(self) -> dict | None:
        sessions = self._display_sessions()
        self._sync_cursor(sessions)
        if self.cursor_index is not None and 0 <= self.cursor_index < len(sessions):
            return sessions[self.cursor_index]
        return None

    def _visible_width(self, stdscr: "curses._CursesWindow", fallback: int) -> int:
        update = getattr(curses, "update_lines_cols", None)
        if update:
            try:
                update()
            except Exception:
                pass

        widths = [fallback]
        try:
            size = stdscr.getmaxyx()
            if isinstance(size, tuple) and len(size) >= 2 and isinstance(size[1], int):
                widths.append(size[1])
        except Exception:
            pass
        try:
            if isinstance(curses.COLS, int):
                widths.append(curses.COLS)
        except Exception:
            pass

        return max(width for width in widths if width > 0)

    def _screen_size(self, stdscr: "curses._CursesWindow") -> tuple[int, int]:
        update = getattr(curses, "update_lines_cols", None)
        if update:
            try:
                update()
            except Exception:
                pass
        try:
            size = stdscr.getmaxyx()
            if (
                isinstance(size, tuple)
                and len(size) >= 2
                and isinstance(size[0], int)
                and isinstance(size[1], int)
                and size[0] > 0
                and size[1] > 0
            ):
                return size[0], size[1]
        except Exception:
            pass
        return curses.LINES, curses.COLS

    def _redraw_after_resize(
        self,
        stdscr: "curses._CursesWindow",
        size: tuple[int, int],
    ) -> None:
        if self._last_screen_size == size:
            return
        self._last_screen_size = size
        for method_name in ("clear", "redrawwin"):
            method = getattr(stdscr, method_name, None)
            if method:
                try:
                    method()
                except Exception:
                    pass
        self._ensure_cursor_visible(size[0])

    # ── Action handlers ────────────────────────────────────────────────────────

    def _new_session_flow(self, stdscr: "curses._CursesWindow", width: int) -> None:
        group_id = self._selected_session_group_id()
        result = get_new_session_form(
            stdscr, width, self.selected_agent_idx, self.sessions
        )
        if not result:
            self._clear_error()
            return
        agent_id, name = result
        # Keep the next creation form preselected to the last chosen agent.
        self.selected_agent_idx = next(
            i for i, a in enumerate(AGENTS) if a["id"] == agent_id
        )
        ok, msg = tmux.create_agentic_session(name, agent_id)
        if not ok:
            self._set_error(msg)
            self._refresh()
            return
        if group_id:
            self._assign_session_to_group(name, group_id)
        project_path = self._groups_project_path or tmux.current_project_path()
        if _settings.auto_switch_on_create(project_path):
            ok, msg = tmux.switch_session(name)
            if not ok:
                self._set_error(msg)
        self._refresh()

    def _load_session_flow(self, stdscr: "curses._CursesWindow", width: int) -> None:
        self._clear_error()
        pane_state = tmux.expand_current_pane_for_picker()
        try:
            expanded_width = pane_state[2] if pane_state else width
            width = max(width, expanded_width)
            width = self._visible_width(stdscr, width)
            load_agents = [agent for agent in AGENTS if agent["id"] != "none"]
            initial_idx = next(
                (i for i, agent in enumerate(load_agents) if agent["id"] == "claude"),
                0,
            )
            while True:
                agent_id = get_agent_choice_form(
                    stdscr, width, initial_idx, " LOAD SESSION ", agents=load_agents
                )
                if not agent_id:
                    self._clear_error()
                    return

                self.selected_agent_idx = next(
                    i for i, a in enumerate(AGENTS) if a["id"] == agent_id
                )
                initial_idx = next(
                    (i for i, a in enumerate(load_agents) if a["id"] == agent_id),
                    initial_idx,
                )
                if agent_id not in ("claude", "codex"):
                    agent = self._selected_agent()
                    self._set_error(f"{agent['name']} load is not supported yet")
                    return

                ok, msg, records = tmux.get_resumable_sessions(agent_id)
                if not ok:
                    self._set_error(msg)
                    return
                if not records:
                    agent = self._selected_agent()
                    name = agent["name"].replace(" CLI", "")
                    self._set_error(f"No {name} sessions in current scope")
                    return

                record = get_resumable_session_picker(stdscr, width, agent_id, records)
                if record == BACK:
                    self._clear_error()
                    continue
                if not record:
                    self._clear_error()
                    return

                clone_requested = (
                    isinstance(record, dict)
                    and record.get("_amux_action") == CLONE
                    and isinstance(record.get("record"), dict)
                )
                if clone_requested:
                    source_record = record["record"]
                    clone_name = get_session_name(
                        stdscr, " CLONE NAME: ", width, self.sessions
                    )
                    if not clone_name:
                        continue
                    ok, msg, name = tmux.create_cloned_session(
                        agent_id, source_record, clone_name
                    )
                else:
                    ok, msg, name = tmux.create_resumed_session(agent_id, record)

                if not ok or not name:
                    self._set_error(msg)
                    self._refresh()
                    return
                ok, msg = tmux.switch_session(name)
                if not ok:
                    self._set_error(msg)
                self._refresh()
                return
        finally:
            tmux.restore_pane_width(pane_state)
            self._visible_width(stdscr, width)

    def _kill_session(
        self, stdscr: "curses._CursesWindow", width: int, session: dict
    ) -> None:
        project_path = self._groups_project_path or tmux.current_project_path()
        if _settings.confirm_kill(project_path):
            if not confirm_action(stdscr, f"KILL {session['name']}?", width):
                self._clear_error()
                return
        was_current = bool(session.get("is_current"))
        ok, msg = tmux.kill_session(session["name"])
        if not ok:
            self._set_error(msg)
            self._refresh()
            return
        self._remove_session_from_groups(str(session.get("name") or ""))
        if was_current:
            self.running = False
            return
        self._refresh()

    def _rename_session(
        self, stdscr: "curses._CursesWindow", width: int, old_name: str
    ) -> None:
        new_name = get_session_name(
            stdscr, " RENAME: ", width, self.sessions
        )
        if not new_name:
            return
        ok, msg = tmux.rename_session(old_name, new_name)
        if not ok:
            self._set_error(msg)
        else:
            self._rename_session_in_groups(old_name, new_name)
        self._refresh()

    def _command_actions(self) -> list[dict]:
        return [
            {
                "id": "new",
                "label": "New session",
                "shortcut": "n",
                "description": "create an agent or shell session",
            },
            {
                "id": "load",
                "label": "Load session",
                "shortcut": "l",
                "description": "resume an existing agent session",
            },
            {
                "id": "template",
                "label": "New from template",
                "shortcut": "m",
                "description": "create a session with a configured prompt",
            },
            {
                "id": "rename",
                "label": "Rename selected session",
                "shortcut": "r",
                "description": "rename the highlighted session",
            },
            {
                "id": "delete",
                "label": "Delete selected session",
                "shortcut": "d",
                "description": "kill the highlighted session",
            },
            {
                "id": "next",
                "label": "Next session",
                "shortcut": "Tab",
                "description": "switch to the next tmux session",
            },
            {
                "id": "refresh",
                "label": "Refresh sessions",
                "shortcut": "Ctrl-R",
                "description": "reload session state now",
            },
            {
                "id": "auto-retry",
                "label": "Toggle auto retry",
                "shortcut": "R",
                "description": "retry selected Claude, Codex, Devin, or Gemini session",
            },
            {
                "id": "privileged-mode",
                "label": "Settings",
                "shortcut": "P",
                "description": "configure models, behavior, and privileged mode",
            },
            {
                "id": "note",
                "label": "Edit session note",
                "shortcut": "e",
                "description": "save a note on the highlighted session",
            },
            {
                "id": "tags",
                "label": "Edit session tags",
                "shortcut": "t",
                "description": "save comma-separated tags",
            },
            {
                "id": "tag-session",
                "label": "Attach tags to session",
                "shortcut": "#",
                "description": "choose any visible session and edit its tags",
            },
            {
                "id": "favorite",
                "label": "Toggle favorite",
                "shortcut": "*",
                "description": "pin current session above normal sessions",
            },
            {
                "id": "sleep",
                "label": "Toggle sleeping",
                "shortcut": "z",
                "description": "dim and move current session lower",
            },
            {
                "id": "cleanup",
                "label": "Safe cleanup",
                "shortcut": "x",
                "description": "preview and kill low-priority sessions",
            },
            {
                "id": "filter",
                "label": "Toggle project filter",
                "shortcut": "f",
                "description": "show only sessions from this project",
            },
            {
                "id": "agent-filter",
                "label": "Filter sessions",
                "shortcut": "a",
                "description": "show current sessions by CLI kind or tag",
            },
            {
                "id": "assign-group",
                "label": "Assign selected to group",
                "shortcut": "G",
                "description": "move highlighted session into a named group",
            },
            {
                "id": "group-menu",
                "label": "Manage current group",
                "shortcut": "Ctrl-G",
                "description": "rename, reorder, collapse, or delete the group",
            },
            {
                "id": "import",
                "label": "Switch agent / clone",
                "shortcut": "i",
                "description": "convert or clone highlighted history",
            },
            {
                "id": "export",
                "label": "Export session summary",
                "shortcut": "E",
                "description": "write current session summary markdown",
            },
            {
                "id": "resurrect",
                "label": "Resurrect sessions",
                "shortcut": "u",
                "description": "restore AMUX-managed sessions from metadata",
            },
            {
                "id": "open-path",
                "label": "Open path shell",
                "shortcut": "o",
                "description": "open a shell at the highlighted path",
            },
            {
                "id": "help",
                "label": "Keyboard help",
                "shortcut": "?",
                "description": "show shortcut reference",
            },
            {
                "id": "quit",
                "label": "Quit sidebar",
                "shortcut": "q",
                "description": "detach from the sidebar client",
            },
        ]

    def _run_command_action(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        action_id: str | None,
    ) -> None:
        if action_id == "new":
            self._new_session_flow(stdscr, width)
        elif action_id == "load":
            self._load_session_flow(stdscr, width)
        elif action_id == "template":
            self._new_from_template_flow(stdscr, width)
        elif action_id == "rename":
            session = self._selected_session()
            if session:
                self._rename_session(stdscr, width, session["name"])
            else:
                self._set_error("No session selected")
        elif action_id in ("delete", "kill-current"):
            self._kill_current_session(stdscr, width)
        elif action_id == "next":
            self._switch_next_session()
        elif action_id == "refresh":
            self._refresh()
        elif action_id == "auto-retry":
            self._toggle_auto_retry_flow()
        elif action_id == "privileged-mode":
            self._privileged_mode_flow(stdscr, width)
        elif action_id == "note":
            self._edit_current_note_flow(stdscr, width)
        elif action_id == "tags":
            self._edit_current_tags_flow(stdscr, width)
        elif action_id == "tag-session":
            self._edit_any_session_tags_flow(stdscr, width)
        elif action_id == "favorite":
            self._toggle_current_flag("favorite")
        elif action_id == "sleep":
            self._toggle_current_flag("sleeping")
        elif action_id == "cleanup":
            self._safe_cleanup_flow(stdscr, width)
        elif action_id == "filter":
            self._toggle_project_filter()
        elif action_id == "agent-filter":
            self._agent_filter_flow(stdscr, width)
        elif action_id == "assign-group":
            self._group_picker_flow(stdscr, width)
        elif action_id == "group-menu":
            self._group_management_flow(stdscr, width)
        elif action_id == "import":
            self._import_session_flow(stdscr, width)
        elif action_id == "export":
            self._export_current_session()
        elif action_id == "resurrect":
            self._resurrect_sessions()
        elif action_id == "open-path":
            self._open_current_path_shell()
        elif action_id == "help":
            self._clear_error()
            get_keyboard_help(stdscr, width, self._command_actions())
        elif action_id == "quit":
            self.running = False
            tmux.detach_client()

    def _edit_current_note_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        current = self._selected_session()
        if not current:
            self._set_error("No session selected")
            return

        note = get_text_input(
            stdscr,
            " NOTE: ",
            width,
            initial=str(current.get("note") or ""),
            max_len=160,
            allow_empty=True,
        )
        if note is None:
            self._clear_error()
            return

        ok, msg = tmux.set_session_note(current["name"], note)
        if not ok:
            self._set_error(msg)
        self._refresh()

    def _edit_current_tags_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        current = self._selected_session()
        if not current:
            self._set_error("No session selected")
            return

        self._edit_session_tags_flow(stdscr, width, current)

    def _edit_any_session_tags_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        if not self.sessions:
            self._set_error("No sessions")
            return

        actions = []
        for index, session in enumerate(self.sessions):
            tags = session.get("tags") if isinstance(session.get("tags"), list) else []
            tag_text = " ".join(f"#{tag}" for tag in tags)
            kind = str(session.get("type") or "shell")
            suffix = f"{kind} {tag_text}".strip()
            actions.append({
                "id": str(session.get("name") or ""),
                "label": str(session.get("name") or ""),
                "shortcut": str(index + 1) if index < 9 else "",
                "description": suffix,
            })

        selected = get_command_palette(
            stdscr,
            width,
            actions,
            title=" TAG SESSION ",
            prompt="Session > ",
            placeholder="type to search sessions",
        )
        if not selected:
            self._clear_error()
            return

        session = next(
            (item for item in self.sessions if str(item.get("name") or "") == selected),
            None,
        )
        if not session:
            self._set_error("Session not found")
            return
        self._edit_session_tags_flow(stdscr, width, session)

    def _edit_session_tags_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        session: dict,
    ) -> None:
        existing = session.get("tags") if isinstance(session.get("tags"), list) else []
        name = str(session.get("name") or "")
        raw = get_text_input(
            stdscr,
            f" TAGS {name}: ",
            width,
            initial=", ".join(str(tag) for tag in existing),
            max_len=160,
            allow_empty=True,
        )
        if raw is None:
            self._clear_error()
            return

        tags = [tag for tag in re.split(r"[,\s]+", raw) if tag.strip()]
        project_path = str(session.get("project_path") or "").strip()
        if project_path:
            ok, msg = tmux.set_session_tags(name, tags, project_path)
        else:
            ok, msg = tmux.set_session_tags(name, tags)
        if not ok:
            self._set_error(msg)
        self._refresh()

    def _toggle_current_flag(self, flag: str) -> None:
        current = self._selected_session()
        if not current:
            self._set_error("No session selected")
            return

        ok, msg = tmux.toggle_session_flag(current["name"], flag)
        if not ok:
            self._set_error(msg)
        self._refresh()

    def _toggle_auto_retry_flow(self) -> None:
        session = self._selected_session()
        if not session:
            self._set_error("No session selected")
            return
        agent_id = str(
            session.get("source_agent_id") or session.get("type") or ""
        )
        if agent_id not in ("claude", "codex", "devin", "gemini"):
            self._set_error("Auto retry supports Claude, Codex, Devin, and Gemini only")
            return
        ok, msg, enabled = tmux.toggle_session_auto_retry(
            str(session.get("name") or ""),
            str(session.get("project_path") or "") or None,
            agent_id,
        )
        if not ok:
            self._set_error(msg)
            return
        if msg:
            self._set_info(msg)
        else:
            self._set_info("Auto retry enabled" if enabled else "Auto retry disabled")
        self._refresh()

    def _kill_current_session(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        current = self._selected_session()
        if not current:
            self._set_error("No session selected")
            return
        self._kill_session(stdscr, width, current)

    def _new_from_template_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        templates = tmux.get_prompt_templates()
        if not templates:
            self._set_error("No prompt templates configured")
            return

        actions = [
            {
                "id": key,
                "label": key,
                "shortcut": "",
                "description": value.splitlines()[0][:80],
            }
            for key, value in sorted(templates.items())
        ]
        template_id = get_command_palette(stdscr, width, actions)
        if not template_id or template_id not in templates:
            self._clear_error()
            return

        group_id = self._selected_session_group_id()
        result = get_new_session_form(
            stdscr, width, self.selected_agent_idx, self.sessions
        )
        if not result:
            self._clear_error()
            return

        agent_id, name = result
        self.selected_agent_idx = next(
            i for i, a in enumerate(AGENTS) if a["id"] == agent_id
        )
        ok, msg = tmux.create_agentic_session(name, agent_id, templates[template_id])
        if not ok:
            self._set_error(msg)
            self._refresh()
            return
        if group_id:
            self._assign_session_to_group(name, group_id)
        ok, msg = tmux.switch_session(name)
        if not ok:
            self._set_error(msg)
        self._refresh()

    def _toggle_project_filter(self) -> None:
        self.project_filter_only = not self.project_filter_only
        self._set_info(
            "Project filter on" if self.project_filter_only else "Project filter off"
        )
        self._refresh()

    def _agent_filter_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        selected = get_agent_filter_panel(
            stdscr,
            width,
            set(self.agent_filters),
            self._available_filter_tags(),
            set(self.tag_filters),
        )
        if selected is None:
            self._clear_error()
            return

        if isinstance(selected, dict):
            self.agent_filters = set(selected.get("agents", set()))
            self.tag_filters = set(selected.get("tags", set()))
        else:
            self.agent_filters = set(selected)
            self.tag_filters = set()

        messages = []
        if self.agent_filters:
            names = [
                agent["name"].replace(" CLI", "")
                for agent in AGENTS
                if agent["id"] in self.agent_filters
            ]
            messages.append(f"agents {', '.join(names)}")
        if self.tag_filters:
            messages.append("tags " + ", ".join(f"#{tag}" for tag in sorted(self.tag_filters)))
        self._set_info(f"Filter: {'; '.join(messages)}" if messages else "Filter: all")
        self._refresh()

    def _group_counts(self) -> dict:
        return group_model.group_counts(self.groups, self.assignments, self.sessions)

    def _group_picker_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        session: dict | None = None,
    ) -> None:
        target = session or self._selected_session()
        if not target:
            self._set_error("No session selected")
            return
        session_name = str(target.get("name") or "")
        current_group_id = self._group_id_for_session_name(session_name)
        selected = get_group_picker(
            stdscr,
            width,
            session_name,
            self.groups,
            current_group_id,
            self._group_counts(),
        )
        if selected is None:
            self._clear_error()
            return
        if selected == UNGROUPED:
            self._assign_session_to_group(session_name, None)
            self._set_info(f"Moved {session_name} to UNGROUPED")
            self._ensure_cursor_visible(curses.LINES)
            return
        if selected == NEW_GROUP:
            name = get_text_input(
                stdscr,
                " GROUP NAME: ",
                width,
                max_len=20,
                allow_empty=False,
            )
            if not name:
                self._clear_error()
                return
            self.groups, self.group_order, selected = group_model.add_group(
                self.groups,
                self.group_order,
                name,
            )
        self._assign_session_to_group(session_name, selected)
        group = next((item for item in self.groups if item.get("id") == selected), None)
        label = str((group or {}).get("name") or selected)
        self._set_info(f"Moved {session_name} to {label}")
        self._ensure_cursor_visible(curses.LINES)

    def _toggle_group_collapsed(self, group_id: str | None) -> None:
        if not group_id:
            self._set_error("Selected session is ungrouped")
            return
        self.groups = group_model.toggle_collapsed(self.groups, group_id)
        self._save_groups()
        group = next((item for item in self.groups if item.get("id") == group_id), None)
        label = str((group or {}).get("name") or group_id)
        state = "collapsed" if (group or {}).get("collapsed") else "expanded"
        self._set_info(f"{label} {state}")
        self._ensure_cursor_visible(curses.LINES)

    def _toggle_current_group_collapsed(self) -> None:
        self._toggle_group_collapsed(self._selected_session_group_id())

    def _move_session_within_group(self, delta: int) -> None:
        session = self._selected_session()
        if not session:
            self._set_error("No session selected")
            return
        name = str(session.get("name") or "")
        group_id = self._group_id_for_session_name(name)
        self.session_order = group_model.move_session_in_group(
            self.session_order,
            group_id,
            name,
            delta,
            self.sessions,
            self.assignments,
            self.groups,
        )
        self._save_groups()
        self._set_info("Session order updated")
        self._ensure_cursor_visible(curses.LINES)

    def _sessions_for_group(self, group_id: str) -> list[dict]:
        return group_model.ordered_sessions_in_group(
            self.assignments,
            self.session_order,
            self.sessions,
            group_id,
            self.groups,
        )

    def _new_session_in_group_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        group_id: str,
    ) -> None:
        result = get_new_session_form(
            stdscr, width, self.selected_agent_idx, self.sessions
        )
        if not result:
            self._clear_error()
            return
        agent_id, name = result
        self.selected_agent_idx = next(
            i for i, a in enumerate(AGENTS) if a["id"] == agent_id
        )
        ok, msg = tmux.create_agentic_session(name, agent_id)
        if not ok:
            self._set_error(msg)
            self._refresh()
            return
        self._assign_session_to_group(name, group_id)
        ok, msg = tmux.switch_session(name)
        if not ok:
            self._set_error(msg)
        self._refresh()

    def _set_group_sleep_state(self, group_id: str, sleeping: bool) -> None:
        changed = 0
        for session in self._sessions_for_group(group_id):
            if bool(session.get("sleeping")) == sleeping:
                continue
            ok, msg = tmux.toggle_session_flag(str(session.get("name") or ""), "sleeping")
            if not ok:
                self._set_error(msg)
                self._refresh()
                return
            changed += 1
        self._set_info(f"{'Slept' if sleeping else 'Woke'} {changed} sessions")
        self._refresh()

    def _kill_group_sessions(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        group_id: str,
    ) -> None:
        sessions = self._sessions_for_group(group_id)
        if not sessions:
            self._set_error("Group has no sessions")
            return
        if not confirm_action(stdscr, f"KILL {len(sessions)} GROUP SESSIONS?", width):
            self._clear_error()
            return
        killed = 0
        for session in list(sessions):
            name = str(session.get("name") or "")
            ok, msg = tmux.kill_session(name)
            if not ok:
                self._set_error(msg)
                self._refresh()
                return
            self._remove_session_from_groups(name)
            killed += 1
            if session.get("is_current"):
                self.running = False
        self._set_info(f"Killed {killed} sessions")
        self._refresh()

    def _group_management_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        group_id = self._selected_session_group_id()
        if not group_id:
            self._set_error("Selected session is ungrouped")
            return
        group = next((item for item in self.groups if item.get("id") == group_id), None)
        if not group:
            self._set_error("Group not found")
            return
        session_count = len(self._sessions_for_group(group_id))
        actions = [
            {"id": "rename", "label": "Rename group", "shortcut": "r", "description": str(group.get("name") or group_id)},
            {"id": "up", "label": "Move group up", "shortcut": "u", "description": "reorder section"},
            {"id": "down", "label": "Move group down", "shortcut": "j", "description": "reorder section"},
            {"id": "toggle", "label": "Collapse / expand", "shortcut": "Space", "description": "toggle visibility"},
            {"id": "new", "label": "New session here", "shortcut": "n", "description": "auto-assign to this group"},
            {"id": "sleep", "label": "Sleep all", "shortcut": "z", "description": f"{session_count} sessions"},
            {"id": "wake", "label": "Wake all", "shortcut": "w", "description": f"{session_count} sessions"},
            {"id": "kill", "label": "Kill all", "shortcut": "k", "description": f"{session_count} sessions"},
            {"id": "delete", "label": "Delete group", "shortcut": "x", "description": "move sessions to UNGROUPED"},
        ]
        action = get_command_palette(
            stdscr,
            width,
            actions,
            title=" GROUP MENU ",
            prompt="Group action > ",
            placeholder=str(group.get("name") or group_id),
        )
        if not action:
            self._clear_error()
            return
        if action == "rename":
            name = get_text_input(
                stdscr,
                " GROUP NAME: ",
                width,
                initial=str(group.get("name") or ""),
                max_len=20,
                allow_empty=False,
            )
            if name:
                self.groups = group_model.rename_group(self.groups, group_id, name)
                self._save_groups()
                self._set_info("Group renamed")
        elif action == "up":
            self.group_order = group_model.reorder_groups(self.group_order, group_id, -1)
            self._save_groups()
        elif action == "down":
            self.group_order = group_model.reorder_groups(self.group_order, group_id, 1)
            self._save_groups()
        elif action == "toggle":
            self._toggle_current_group_collapsed()
            return
        elif action == "new":
            self._new_session_in_group_flow(stdscr, width, group_id)
            return
        elif action == "sleep":
            self._set_group_sleep_state(group_id, True)
            return
        elif action == "wake":
            self._set_group_sleep_state(group_id, False)
            return
        elif action == "kill":
            self._kill_group_sessions(stdscr, width, group_id)
            return
        elif action == "delete":
            if not confirm_action(stdscr, f"DELETE GROUP {group.get('name')}?", width):
                self._clear_error()
                return
            self.groups, self.group_order, self.assignments = group_model.delete_group(
                self.groups,
                self.group_order,
                self.assignments,
                group_id,
            )
            self.session_order.pop(group_id, None)
            self._save_groups()
            self._set_info("Group deleted")
        self._ensure_cursor_visible(curses.LINES)

    def _export_current_session(self) -> None:
        current = self._selected_session()
        if not current:
            self._set_error("No session selected")
            return
        ok, msg, path = tmux.export_session_summary(current)
        if not ok:
            self._set_error(msg)
            return
        self._set_info(f"Exported {path}")

    def _resurrect_sessions(self) -> None:
        ok, msg, restored = tmux.resurrect_sessions()
        if not ok:
            self._set_error(msg)
        else:
            self._set_info(f"Restored {restored} sessions")
        self._refresh()

    def _open_current_path_shell(self) -> None:
        current = self._selected_session()
        if not current:
            self._set_error("No session selected")
            return
        ok, msg, name = tmux.open_session_path_shell(current)
        if not ok or not name:
            self._set_error(msg)
            return
        ok, msg = tmux.switch_session(name)
        if not ok:
            self._set_error(msg)
        self._refresh()

    def _import_session_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        session: dict | None = None,
    ) -> None:
        source = session or self._selected_session()
        if not source:
            self._set_error("No session selected")
            return

        source_agent_id = str(
            source.get("source_agent_id") or source.get("type") or ""
        )
        supported = set(tmux.supported_history_import_agents())
        if source_agent_id not in supported:
            self._set_error("Import needs Claude, Codex, or Gemini history")
            return

        pane_state = tmux.expand_current_pane_for_picker(max_width=120, right_margin=8)
        try:
            expanded_width = pane_state[2] if pane_state else width
            width = max(width, expanded_width)
            width = self._visible_width(stdscr, width)
            dest_agents = [
                agent for agent in AGENTS
                if agent["id"] in supported and agent["id"] != source_agent_id
            ]
            source_agent = next(
                (agent for agent in AGENTS if agent["id"] == source_agent_id),
                None,
            )
            source_agent_name = source_agent["name"] if source_agent else source_agent_id
            actions = []
            for index, agent in enumerate(dest_agents):
                actions.append({
                    "id": f"import:{agent['id']}",
                    "label": f"Import to {agent['name']}",
                    "shortcut": str(index + 1) if index < 9 else "",
                    "description": f"convert this session to {agent['name']}",
                })
            actions.append({
                "id": "clone",
                "label": f"Clone in {source_agent_name}",
                "shortcut": "c",
                "description": "copy this session history to a new session",
            })

            action = get_command_palette(
                stdscr,
                width,
                actions,
                title=" IMPORT / CLONE ",
                prompt="Action > ",
                placeholder="choose destination or clone",
            )
            if not action:
                self._clear_error()
                return

            if action == "clone":
                clone_name = get_session_name(
                    stdscr, " CLONE NAME: ", width, self.sessions
                )
                if not clone_name:
                    self._clear_error()
                    return
                ok, msg, name = tmux.clone_session_history(source, clone_name)
                if not ok or not name:
                    self._set_error(msg)
                    self._refresh()
                    return
                ok, msg = tmux.switch_session(name)
                if not ok:
                    self._set_error(msg)
                self._refresh()
                return

            if not action.startswith("import:"):
                return
            dest_agent_id = action.split(":", 1)[1]

            ok, msg, name = tmux.import_session_to_agent(source, dest_agent_id)
            if not ok or not name:
                self._set_error(msg)
                self._refresh()
                return
            ok, msg = tmux.switch_session(name)
            if not ok:
                self._set_error(msg)
            self._refresh()
        finally:
            tmux.restore_pane_width(pane_state)
            self._visible_width(stdscr, width)

    def _safe_cleanup_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        candidates = tmux.cleanup_candidates(self.sessions)
        if not candidates:
            self._set_error("No cleanup candidates")
            return

        names = ", ".join(str(session.get("name")) for session in candidates[:3])
        if len(candidates) > 3:
            names = f"{names}, ..."
        if not confirm_action(
            stdscr,
            f"CLEAN {len(candidates)} SESSIONS: {names}?",
            width,
        ):
            self._clear_error()
            return

        ok, msg, killed = tmux.safe_cleanup_sessions(self.sessions)
        if not ok:
            self._set_error(msg)
        else:
            for session in candidates:
                self._remove_session_from_groups(str(session.get("name") or ""))
            self._set_info(f"Cleaned {killed} sessions")
        self._refresh()

    def _privileged_mode_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        self._clear_error()
        project_path = self._groups_project_path or tmux.current_project_path()
        pane_state = tmux.expand_current_pane_for_picker(max_width=1000, right_margin=0)
        try:
            expanded_width = pane_state[2] if pane_state else width
            width = max(width, expanded_width)
            width = self._visible_width(stdscr, width)
            saved = get_privileged_mode_page(stdscr, width, project_path)
            if saved:
                self.selected_agent_idx = self._agent_index(
                    _settings.default_agent(project_path)
                )
        finally:
            tmux.restore_pane_width(pane_state)
            self._visible_width(stdscr, width)

    def _command_palette_flow(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
    ) -> None:
        self._clear_error()
        pane_state = tmux.expand_current_pane_for_picker(max_width=120, right_margin=8)
        cancelled = False
        try:
            expanded_width = pane_state[2] if pane_state else width
            width = max(width, expanded_width)
            width = self._visible_width(stdscr, width)
            action_id = get_command_palette(stdscr, width, self._command_actions())
            if action_id is None:
                cancelled = True
                return
            self._run_command_action(stdscr, width, action_id)
        finally:
            tmux.restore_pane_width(pane_state)
            self._visible_width(stdscr, width)
            if cancelled:
                self._clear_error()

    def _switch_next_session(self) -> None:
        sessions = self._display_sessions()
        rendered_indices = self._rendered_session_indices(sessions)
        if len(rendered_indices) < 2:
            return

        current_idx = next(
            (
                i for i, session in enumerate(sessions)
                if session["is_current"] and i in rendered_indices
            ),
            self.cursor_index if self.cursor_index in rendered_indices else rendered_indices[0],
        )
        current_pos = rendered_indices.index(current_idx)
        next_session = sessions[rendered_indices[(current_pos + 1) % len(rendered_indices)]]
        ok, msg = tmux.switch_session(next_session["name"])
        if not ok:
            self._set_error(msg)
        self._refresh()
        self._set_cursor_by_name(next_session["name"])

    def _switch_previous_session(self) -> None:
        sessions = self._display_sessions()
        rendered_indices = self._rendered_session_indices(sessions)
        if len(rendered_indices) < 2:
            return

        current_idx = next(
            (
                i for i, session in enumerate(sessions)
                if session["is_current"] and i in rendered_indices
            ),
            self.cursor_index if self.cursor_index in rendered_indices else rendered_indices[0],
        )
        current_pos = rendered_indices.index(current_idx)
        previous_session = sessions[rendered_indices[(current_pos - 1) % len(rendered_indices)]]
        ok, msg = tmux.switch_session(previous_session["name"])
        if not ok:
            self._set_error(msg)
        self._refresh()
        self._set_cursor_by_name(previous_session["name"])

    def _switch_session_at_index(self, index: int) -> None:
        sessions = self._display_sessions()
        if not (0 <= index < len(sessions)):
            return
        session = sessions[index]
        self.cursor_index = index
        ok, msg = tmux.switch_session(session["name"])
        if not ok:
            self._set_error(msg)
        self._refresh()
        self._set_cursor_by_name(session["name"])

    def _switch_visible_session_at_index(self, index: int, height: int) -> None:
        sessions = self._display_sessions()
        render_list = self._build_render_list(sessions)
        visible = visible_session_indices(
            render_list,
            self.scroll_offset,
            self._session_list_height(height),
        )
        if not (0 <= index < len(visible)):
            return
        session_index, _row = visible[index]
        self._switch_session_at_index(session_index)

    def _switch_rendered_session_at_position(self, position: int) -> None:
        sessions = self._display_sessions()
        rendered_indices = self._rendered_session_indices(sessions)
        if not (0 <= position < len(rendered_indices)):
            return
        self._switch_session_at_index(rendered_indices[position])

    def _switch_selected_session(self) -> None:
        session = self._selected_session()
        if not session:
            return
        ok, msg = tmux.switch_session(session["name"])
        if not ok:
            self._set_error(msg)
        self._refresh()
        self._set_cursor_by_name(session["name"])

    def _move_cursor(self, delta: int, height: int) -> None:
        sessions = self._display_sessions()
        self._sync_cursor(sessions)
        rendered_indices = self._rendered_session_indices(sessions)
        if self.cursor_index is None or not rendered_indices:
            return
        if self.cursor_index not in rendered_indices:
            self.cursor_index = self._nearest_rendered_session_index(
                self.cursor_index,
                rendered_indices,
            )
        if self.cursor_index is None:
            return
        pos = rendered_indices.index(self.cursor_index)
        self.cursor_index = rendered_indices[max(
            0,
            min(len(rendered_indices) - 1, pos + delta),
        )]
        self._ensure_cursor_visible(height)

    def _visible_page_size(self, height: int) -> int:
        sessions = self._display_sessions()
        list_height = self._session_list_height(height)
        visible = visible_session_indices(
            self._build_render_list(sessions),
            self.scroll_offset,
            list_height,
        )
        return max(1, len(visible))

    def _move_cursor_page(self, direction: int, height: int) -> None:
        step = max(1, self._visible_page_size(height) - 1)
        self._move_cursor(direction * step, height)

    def _jump_cursor(self, index: int, height: int) -> None:
        sessions = self._display_sessions()
        self._sync_cursor(sessions)
        if not sessions:
            return
        rendered_indices = self._rendered_session_indices(sessions)
        if not rendered_indices:
            self.cursor_index = None
            return
        if index <= 0:
            self.cursor_index = rendered_indices[0]
        elif index >= len(sessions) - 1:
            self.cursor_index = rendered_indices[-1]
        else:
            self.cursor_index = self._nearest_rendered_session_index(
                index,
                rendered_indices,
            )
        self._ensure_cursor_visible(height)

    def _reset_inline_search(self) -> None:
        self.search_query = ""
        self.search_active = False
        self._set_cursor_by_name(None)
        self.scroll_offset = 0

    def _update_inline_search(self, query: str) -> None:
        self.search_query = query
        self.scroll_offset = 0
        self.cursor_index = None
        self._sync_cursor(self._display_sessions())

    def _accept_mouse_event(self, mx: int, my: int, bstate: int) -> bool:
        primary = (
            curses.BUTTON1_PRESSED |
            curses.BUTTON1_RELEASED |
            curses.BUTTON1_CLICKED
        )
        if not (bstate & primary):
            return False

        now = time.monotonic()
        pos = (mx, my)
        if pos == self._last_mouse_pos and now - self._last_mouse_time < 0.15:
            return False

        self._last_mouse_pos = pos
        self._last_mouse_time = now
        return True

    def _mouse_scroll_delta(self, bstate: int) -> int:
        if bstate & getattr(curses, "BUTTON4_PRESSED", 0):
            return -3
        button5 = getattr(curses, "BUTTON5_PRESSED", 0)
        if button5 and bstate & button5:
            return 3
        if not button5 and bstate & getattr(curses, "BUTTON4_RELEASED", 0):
            return 3
        return 0

    # ── Mouse routing ──────────────────────────────────────────────────────────

    def _handle_mouse(
        self, stdscr: "curses._CursesWindow", width: int, height: int
    ) -> None:
        try:
            _, mx, my, _, bstate = curses.getmouse()
        except curses.error:
            return

        scroll_delta = self._mouse_scroll_delta(bstate)
        if scroll_delta:
            self._move_cursor(scroll_delta, height)
            return

        if not self._accept_mouse_event(mx, my, bstate):
            return

        if my == 2:
            bounds = action_bar_bounds(
                self._selected_session(), width, self._agent_filter_active()
            )
            filter_bounds = bounds["filter"]
            quit_bounds = bounds["quit"]

            if filter_bounds and filter_bounds[0] <= mx < filter_bounds[1]:
                self._agent_filter_flow(stdscr, width)
            elif quit_bounds and quit_bounds[0] <= mx < quit_bounds[1]:
                self.running = False
                tmux.detach_client()

        else:
            display_sessions = self._display_sessions()
            render_list = self._build_render_list(display_sessions)
            list_height = self._session_list_height(height)
            for item, row in visible_render_items(
                render_list,
                self.scroll_offset,
                list_height,
            ):
                if row != my or getattr(item, "kind", None) != "header":
                    continue
                group = getattr(item, "group", None)
                if group:
                    self._toggle_group_collapsed(str(group.get("id") or ""))
                return
            session_index = session_index_at_row(
                my,
                render_list,
                self.scroll_offset,
            )
            visible_indices = {
                index
                for index, _row in visible_session_indices(
                    render_list,
                    self.scroll_offset,
                    list_height,
                )
            }
            visible_spans = {
                index: (
                    row,
                    min(row + session_row_height(display_sessions[index]), list_height - 1),
                )
                for index, row in visible_session_indices(
                    render_list,
                    self.scroll_offset,
                    list_height,
                )
            }
            span = visible_spans.get(session_index) if session_index is not None else None
            if (
                session_index is None
                or session_index not in visible_indices
                or span is None
                or not (span[0] <= my < span[1])
            ):
                return
            session = display_sessions[session_index]
            self.cursor_index = session_index
            row_bounds = session_row_action_bounds(width)
            retry_bounds = row_bounds.get("retry")
            import_bounds = row_bounds.get("import")
            kill_bounds = row_bounds.get("kill")
            is_action_line = session_row_is_action_line(
                my,
                render_list,
                self.scroll_offset,
            )
            if not is_action_line:
                self._ensure_cursor_visible(height)
                return
            retry_capable = (
                str(session.get("source_agent_id") or session.get("type") or "")
                in ("claude", "codex", "devin", "gemini")
            )
            retry_visible = retry_capable
            if (
                is_action_line
                and retry_bounds
                and retry_visible
                and retry_bounds[0] <= mx < retry_bounds[1]
            ):
                self._toggle_auto_retry_flow()
            elif (
                is_action_line
                and import_bounds
                and import_bounds[0] <= mx < import_bounds[1]
            ):
                self._import_session_flow(stdscr, width, session)
            elif (
                is_action_line
                and kill_bounds
                and kill_bounds[0] <= mx < kill_bounds[1]
            ):
                self._kill_session(stdscr, width, session)
            else:
                ok, msg = tmux.switch_session(session["name"])
                if not ok:
                    self._set_error(msg)
                self._refresh()

    # ── Keyboard routing ───────────────────────────────────────────────────────

    def _is_enter(self, ch: int) -> bool:
        return ch in (10, 13, getattr(curses, "KEY_ENTER", -9999))

    def _is_backspace(self, ch: int) -> bool:
        return ch in (8, 127, getattr(curses, "KEY_BACKSPACE", -9999))

    def _handle_inline_search_key(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        height: int,
        ch: int,
    ) -> None:
        if ch == 27:
            self._reset_inline_search()
            self._clear_error()
            return
        if self._is_enter(ch):
            if not self._display_sessions():
                return
            self._switch_selected_session()
            return
        if ch == curses.KEY_UP:
            self._move_cursor(-1, height)
            return
        if ch == curses.KEY_DOWN:
            self._move_cursor(1, height)
            return
        key_ppage = getattr(curses, "KEY_PPAGE", None)
        if key_ppage is not None and ch == key_ppage:
            self._move_cursor_page(-1, height)
            return
        key_npage = getattr(curses, "KEY_NPAGE", None)
        if key_npage is not None and ch == key_npage:
            self._move_cursor_page(1, height)
            return
        key_home = getattr(curses, "KEY_HOME", None)
        if key_home is not None and ch == key_home:
            self._jump_cursor(0, height)
            return
        key_end = getattr(curses, "KEY_END", None)
        if key_end is not None and ch == key_end:
            self._jump_cursor(len(self._display_sessions()) - 1, height)
            return
        if self._is_backspace(ch):
            self._update_inline_search(self.search_query[:-1])
            self._ensure_cursor_visible(height)
            return
        if ch == 21:
            self._update_inline_search("")
            self._ensure_cursor_visible(height)
            return
        if 32 <= ch <= 126:
            self._update_inline_search(f"{self.search_query}{chr(ch)}")
            self._ensure_cursor_visible(height)
            return
        if ch == curses.KEY_MOUSE:
            self._handle_mouse(stdscr, width, height)

    def _handle_key(
        self,
        stdscr: "curses._CursesWindow",
        width: int,
        ch: int,
        height: int | None = None,
    ) -> None:
        height = height or curses.LINES
        if ch == getattr(curses, "KEY_RESIZE", -9999):
            update = getattr(curses, "update_lines_cols", None)
            if update:
                try:
                    update()
                except Exception:
                    pass
            self._last_screen_size = None
            self._redraw_after_resize(stdscr, self._screen_size(stdscr))
            self._ensure_cursor_visible(height)
            return
        if self.search_active and ch != curses.KEY_MOUSE:
            self._handle_inline_search_key(stdscr, width, height, ch)
            return

        if ch == ord("q"):
            self.running = False
            tmux.detach_client()
        elif ch == curses.KEY_MOUSE:
            self._handle_mouse(stdscr, width, height)
        elif ch == curses.KEY_UP:
            self._move_cursor(-1, height)
        elif ch == curses.KEY_DOWN:
            self._move_cursor(1, height)
        elif getattr(curses, "KEY_PPAGE", None) is not None and ch == curses.KEY_PPAGE:
            self._move_cursor_page(-1, height)
        elif getattr(curses, "KEY_NPAGE", None) is not None and ch == curses.KEY_NPAGE:
            self._move_cursor_page(1, height)
        elif getattr(curses, "KEY_HOME", None) is not None and ch == curses.KEY_HOME:
            self._jump_cursor(0, height)
        elif getattr(curses, "KEY_END", None) is not None and ch == curses.KEY_END:
            self._jump_cursor(len(self._display_sessions()) - 1, height)
        elif self._is_enter(ch):
            self._switch_selected_session()
        elif ch == ord("\t"):
            self._switch_next_session()
        elif getattr(curses, "KEY_BTAB", None) is not None and ch == curses.KEY_BTAB:
            self._switch_previous_session()
        elif ch == ord("g"):
            self._switch_rendered_session_at_position(0)
        elif ch == ord("G"):
            self._group_picker_flow(stdscr, width)
        elif ch == ord(" "):
            self._toggle_current_group_collapsed()
        elif ch == 7:
            self._group_management_flow(stdscr, width)
        elif ch == ord("<"):
            self._move_session_within_group(-1)
        elif ch == ord(">"):
            self._move_session_within_group(1)
        elif ord("1") <= ch <= ord("9"):
            self._switch_visible_session_at_index(ch - ord("1"), height)
        elif ch == ord("/"):
            self.search_active = True
            self.search_query = ""
            self.scroll_offset = 0
            self._sync_cursor(self._display_sessions())
        elif ch == ord("n"):
            self._new_session_flow(stdscr, width)
        elif ch == ord("l"):
            self._load_session_flow(stdscr, width)
        elif ch == ord("a"):
            self._agent_filter_flow(stdscr, width)
        elif ch == ord("p"):
            self._command_palette_flow(stdscr, width)
        elif ch == ord("?"):
            self._clear_error()
            get_keyboard_help(stdscr, width, self._command_actions())
        elif ch == ord("f"):
            self._toggle_project_filter()
        elif ch == ord("r"):
            session = self._selected_session()
            if session:
                self._rename_session(stdscr, width, session["name"])
        elif ch == ord("d"):
            self._kill_current_session(stdscr, width)
        elif ch == ord("m"):
            self._new_from_template_flow(stdscr, width)
        elif ch == 18:
            self._refresh()
        elif ch == ord("R"):
            self._toggle_auto_retry_flow()
        elif ch == ord("e"):
            self._edit_current_note_flow(stdscr, width)
        elif ch == ord("t"):
            self._edit_current_tags_flow(stdscr, width)
        elif ch == ord("#"):
            self._edit_any_session_tags_flow(stdscr, width)
        elif ch == ord("*"):
            self._toggle_current_flag("favorite")
        elif ch == ord("z"):
            self._toggle_current_flag("sleeping")
        elif ch == ord("x"):
            self._safe_cleanup_flow(stdscr, width)
        elif ch == ord("i"):
            self._import_session_flow(stdscr, width)
        elif ch == ord("E"):
            self._export_current_session()
        elif ch == ord("u"):
            self._resurrect_sessions()
        elif ch == ord("o"):
            self._open_current_path_shell()
        elif ch == ord("P"):
            self._privileged_mode_flow(stdscr, width)

    # ── Main loop ──────────────────────────────────────────────────────────────

    def run(self, stdscr: "curses._CursesWindow") -> None:
        init_colors()
        curses.curs_set(0)
        curses.mousemask(curses.ALL_MOUSE_EVENTS | curses.REPORT_MOUSE_POSITION)
        stdscr.nodelay(True)
        stdscr.keypad(True)

        while self.running:
            height, width = self._screen_size(stdscr)
            self._redraw_after_resize(stdscr, (height, width))
            now    = time.time()

            project_path = self._groups_project_path or tmux.current_project_path()
            refresh_interval = _settings.refresh_interval(project_path)
            if self.last_update == 0 or (
                refresh_interval is not None
                and now - self.last_update > refresh_interval
            ):
                self._refresh()

            if self.error_msg and now - self.error_time > ERROR_DISPLAY_SECS:
                self.error_msg = ""
                self.error_severity = "error"

            display_sessions = self._display_sessions()
            self._sync_cursor(display_sessions)
            self._ensure_cursor_visible(height)
            list_height = self._session_list_height(height)
            render_list = self._build_render_list(display_sessions)

            stdscr.erase()
            draw_header(
                stdscr, width,
                privileged=bool(_settings.privileged_agents(project_path)),
                project_path=project_path,
            )
            draw_action_bar(
                stdscr, width, self._selected_session(), self._agent_filter_active()
            )
            draw_divider(stdscr, 3, width, row_action_legend())
            draw_sessions(
                stdscr,
                render_list,
                width,
                list_height,
                self.scroll_offset,
                self.cursor_index,
                self._empty_state_label(display_sessions),
                self.search_active,
            )
            if self.search_active:
                draw_inline_search(
                    stdscr,
                    self.search_query,
                    height,
                    width,
                    len(display_sessions),
                    len(self.sessions),
                )
            draw_error(stdscr, self.error_msg, height, width, self.error_severity)
            stdscr.refresh()

            try:
                ch = stdscr.getch()
            except KeyboardInterrupt:
                self.running = False
                continue

            if ch == -1:
                time.sleep(SLEEP_INTERVAL)
                continue

            self._handle_key(stdscr, width, ch, height)
            time.sleep(SLEEP_INTERVAL)
