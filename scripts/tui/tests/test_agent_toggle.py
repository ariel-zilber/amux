"""
Automated tests for the agent-toggle feature.

Run with:  python3 scripts/tui/tests/test_agent_toggle.py
"""
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__file__)))

# ── Stub out curses and tmux_client before importing app ─────────────────────

# Minimal curses stub — only what app.py touches at import/test time
curses_stub = types.ModuleType("curses")
curses_stub.BUTTON1_PRESSED       = 2
curses_stub.BUTTON1_RELEASED      = 1
curses_stub.BUTTON1_CLICKED       = 4
curses_stub.BUTTON4_PRESSED       = 524288
curses_stub.BUTTON4_RELEASED      = 262144
curses_stub.BUTTON5_PRESSED       = 0
curses_stub.KEY_LEFT              = 260
curses_stub.KEY_RIGHT             = 261
curses_stub.KEY_MOUSE             = 409
curses_stub.KEY_UP                = 259
curses_stub.KEY_DOWN              = 258
curses_stub.KEY_NPAGE             = 338
curses_stub.KEY_PPAGE             = 339
curses_stub.KEY_HOME              = 262
curses_stub.KEY_END               = 360
curses_stub.KEY_BTAB              = 353
curses_stub.KEY_ENTER             = 343
curses_stub.KEY_BACKSPACE         = 263
curses_stub.KEY_RESIZE            = 410
curses_stub.A_BOLD                = 1
curses_stub.A_NORMAL              = 0
curses_stub.A_REVERSE             = 512
curses_stub.ALL_MOUSE_EVENTS      = 1024
curses_stub.REPORT_MOUSE_POSITION = 2048
curses_stub.color_pair            = lambda n: n
curses_stub.LINES                 = 40
curses_stub.COLS                  = 30
curses_stub.error                 = Exception
curses_stub.getmouse              = MagicMock(return_value=(0, 0, 0, 0, 0))
curses_stub.mousemask             = MagicMock()
curses_stub.curs_set              = MagicMock()
curses_stub.update_lines_cols     = MagicMock()
sys.modules["curses"] = curses_stub

# Stub tmux_client so no real tmux calls happen
tmux_stub = types.ModuleType("tmux_client")
tmux_stub.get_sessions        = MagicMock(return_value=[])
tmux_stub.get_current_session = MagicMock(return_value="test")
tmux_stub.current_project_path = MagicMock(return_value="/project")
tmux_stub.switch_session      = MagicMock(return_value=(True, ""))
tmux_stub.kill_session        = MagicMock(return_value=(True, ""))
tmux_stub.rename_session      = MagicMock(return_value=(True, ""))
tmux_stub.create_agentic_session = MagicMock(return_value=(True, ""))
tmux_stub.get_resumable_sessions = MagicMock(return_value=(True, "", []))
tmux_stub.create_resumed_session = MagicMock(return_value=(True, "", "loaded"))
tmux_stub.create_cloned_session = MagicMock(return_value=(True, "", "cloned"))
tmux_stub.supported_history_import_agents = MagicMock(return_value=("claude", "codex", "gemini"))
tmux_stub.import_session_to_agent = MagicMock(return_value=(True, "", "imported"))
tmux_stub.clone_session_history = MagicMock(return_value=(True, "", "cloned"))
tmux_stub.set_session_note = MagicMock(return_value=(True, ""))
tmux_stub.set_session_tags = MagicMock(return_value=(True, ""))
tmux_stub.toggle_session_flag = MagicMock(return_value=(True, ""))
tmux_stub.set_session_flag = MagicMock(return_value=(True, ""))
tmux_stub.toggle_session_auto_retry = MagicMock(return_value=(True, "auto retry enabled", True))
tmux_stub.cleanup_candidates = MagicMock(return_value=[])
tmux_stub.safe_cleanup_sessions = MagicMock(return_value=(True, "", 0))
tmux_stub.get_prompt_templates = MagicMock(return_value={})
tmux_stub.export_session_summary = MagicMock(return_value=(True, "", "/project/.amux/exports/work.md"))
tmux_stub.resurrect_sessions = MagicMock(return_value=(True, "", 1))
tmux_stub.open_session_path_shell = MagicMock(return_value=(True, "", "project-shell"))
tmux_stub.expand_current_pane_for_picker = MagicMock(return_value=None)
tmux_stub.restore_pane_width = MagicMock()
tmux_stub.detach_client       = MagicMock(return_value=(True, ""))
sys.modules["tmux_client"] = tmux_stub

# Stub renderer and input so curses drawing never runs
renderer_stub = types.ModuleType("renderer")
renderer_stub.init_colors     = MagicMock()
renderer_stub.draw_header     = MagicMock()
renderer_stub.draw_action_bar = MagicMock(return_value=12)
def _stub_draw_pill(stdscr, y, x, text, color_pair, bold=False, reverse=False):
    try:
        stdscr.addstr(y, x, f" {text} ")
    except Exception:
        pass

renderer_stub.draw_pill       = MagicMock(side_effect=_stub_draw_pill)
renderer_stub.draw_divider    = MagicMock()
renderer_stub.draw_sessions   = MagicMock(return_value=4)
renderer_stub.draw_error      = MagicMock()
renderer_stub.draw_inline_search = MagicMock()
renderer_stub.row_action_legend = MagicMock(return_value="↻ retry  ⇄ switch  × kill")
def _stub_render_kind(item):
    return getattr(item, "kind", item.get("kind", "session") if isinstance(item, dict) else "session")

def _stub_render_session_index(item, fallback):
    value = getattr(item, "session_index", None)
    if isinstance(item, dict):
        value = item.get("session_index", fallback)
    return fallback if value is None else value

def _stub_render_session(item):
    value = getattr(item, "session", None)
    if isinstance(item, dict) and "session" in item:
        value = item.get("session")
    return value if isinstance(value, dict) else (item if isinstance(item, dict) else {})

def _stub_visible_session_indices(sessions, scroll_offset, height):
    visible = []
    y = 4
    for render_index, item in enumerate(sessions[scroll_offset:], start=scroll_offset):
        row_height = 1 if _stub_render_kind(item) == "header" else renderer_stub.session_row_height(_stub_render_session(item))
        if y >= height - 1:
            break
        if _stub_render_kind(item) == "session":
            visible.append((_stub_render_session_index(item, render_index), y))
        y += row_height
    return visible

renderer_stub.visible_session_indices = MagicMock(side_effect=_stub_visible_session_indices)

def _stub_visible_render_items(sessions, scroll_offset, height):
    visible = []
    y = 4
    for item in sessions[scroll_offset:]:
        row_height = 1 if _stub_render_kind(item) == "header" else renderer_stub.session_row_height(_stub_render_session(item))
        if y >= height - 1:
            break
        visible.append((item, y))
        y += row_height
    return visible

renderer_stub.visible_render_items = MagicMock(side_effect=_stub_visible_render_items)
# Must match renderer.status_pill_width exactly
def _status_pill_width(session):
    from config import ICONS
    kind = (session or {}).get("type") or "none"
    return 2 + len(f"{ICONS.get(kind, ICONS['ai'])} {kind.upper()}")
renderer_stub.status_pill_width = _status_pill_width
def _action_bar_bounds(session, width, agent_filter_active=False):
    status_end = _status_pill_width(session)
    filter_text = " FILTER* " if agent_filter_active else " FILTER "
    filter_start = status_end + 1
    filter_end = filter_start + len(filter_text)
    quit_start = max(0, width - len(" QUIT "))
    return {
        "status": (0, status_end),
        "filter": (filter_start, filter_end) if filter_end < quit_start else None,
        "quit": (quit_start, quit_start + len(" QUIT ")) if status_end < quit_start else None,
    }
renderer_stub.action_bar_bounds = _action_bar_bounds
renderer_stub.session_row_action_bounds = lambda width: {
    "retry": (max(0, width - 9), max(0, width - 6)),
    "import": (max(0, width - 6), max(0, width - 3)),
    "kill": (max(0, width - 3), width),
}
renderer_stub.session_row_height = lambda session: 1 + min(
    len(session.get("tags") if isinstance(session.get("tags"), list) else []),
    3,
)
def _stub_session_index_at_row(y, count, scroll_offset=0):
    if isinstance(count, int):
        index = scroll_offset + (y - 4)
        return index if y >= 4 and index < count else None
    current_y = 4
    for render_index, item in enumerate(count[scroll_offset:], start=scroll_offset):
        row_height = 1 if _stub_render_kind(item) == "header" else renderer_stub.session_row_height(_stub_render_session(item))
        if current_y <= y < current_y + row_height:
            if _stub_render_kind(item) == "session":
                return _stub_render_session_index(item, render_index)
            return None
        current_y += row_height
    return None

def _stub_session_row_is_action_line(y, sessions=None, scroll_offset=0):
    if sessions is None:
        return y >= 4
    current_y = 4
    for item in sessions[scroll_offset:]:
        row_height = 1 if _stub_render_kind(item) == "header" else renderer_stub.session_row_height(_stub_render_session(item))
        if current_y <= y < current_y + row_height:
            return _stub_render_kind(item) == "session" and y == current_y
        current_y += row_height
    return False

renderer_stub.session_index_at_row = _stub_session_index_at_row
renderer_stub.session_row_is_action_line = _stub_session_row_is_action_line
sys.modules["renderer"] = renderer_stub

input_stub = types.ModuleType("input")
input_stub.BACK = "__amux_back__"
input_stub.CLONE = "__amux_clone__"
input_stub.NEW_GROUP = "__amux_new_group__"
input_stub.UNGROUPED = "__amux_ungrouped__"
input_stub.get_new_session_form = MagicMock(return_value=None)
input_stub.get_agent_choice_form = MagicMock(return_value=None)
input_stub.get_agent_filter_panel = MagicMock(return_value=None)
input_stub.get_group_picker = MagicMock(return_value=None)
input_stub.get_command_palette = MagicMock(return_value=None)
input_stub.get_keyboard_help = MagicMock(return_value=None)
input_stub.get_privileged_mode_page = MagicMock(return_value=False)
input_stub.get_resumable_session_picker = MagicMock(return_value=None)
input_stub.get_session_name     = MagicMock(return_value=None)
input_stub.get_text_input      = MagicMock(return_value=None)
input_stub.confirm_action      = MagicMock(return_value=False)
sys.modules["input"] = input_stub

sys.modules.pop("app", None)
from app import App          # noqa: E402 — must come after stubs
from config import AGENTS, ICONS   # noqa: E402
import groups as group_model  # noqa: E402

app_module = sys.modules["app"]
app_module._settings = types.SimpleNamespace(
    preload_model_discovery=MagicMock(),
    default_agent=MagicMock(return_value="claude"),
    auto_sleep_after_hours=MagicMock(return_value=None),
    auto_switch_on_create=MagicMock(return_value=True),
    confirm_kill=MagicMock(return_value=True),
    refresh_interval=MagicMock(return_value=1.5),
    privileged_agents=MagicMock(return_value=[]),
)


# ─────────────────────────────────────────────────────────────────────────────

class TestAgentState(unittest.TestCase):

    def setUp(self):
        self.app = App()

    def test_initial_agent_is_first(self):
        self.assertEqual(self.app.selected_agent_idx, 0)
        self.assertEqual(self.app._selected_agent()["id"], AGENTS[0]["id"])

    def test_startup_preloads_model_discovery(self):
        preload = app_module._settings.preload_model_discovery
        preload.reset_mock()
        App()
        preload.assert_called_once_with()


class TestStatusPillBoundary(unittest.TestCase):
    """Status-pill end in _handle_mouse must match what draw_action_bar draws."""

    def _pill_end(self, kind):
        # Must stay in sync with renderer.status_pill_width
        text = f"{ICONS.get(kind, ICONS['ai'])} {kind.upper()}"
        return 2 + len(text)

    def test_pill_end_all_session_types(self):
        for kind in ["claude", "codex", "devin", "gemini", "opencode", "none"]:
            end = self._pill_end(kind)
            self.assertGreater(end, 4, f"{kind}: pill_end too small")
            self.assertLess(end, 20, f"{kind}: pill_end implausibly large")

    def test_click_inside_status_pill_is_display_only(self):
        app = App()
        for kind in ["claude", "codex", "devin", "gemini", "opencode", "none"]:
            app.sessions = [{
                "name": "work",
                "attached": True,
                "is_current": True,
                "type": None if kind == "none" else kind,
            }]
            pill_end = self._pill_end(kind)
            before = app.selected_agent_idx
            # Simulate BUTTON1_PRESSED at x=pill_end-1, y=2 (action bar)
            curses_stub.getmouse = MagicMock(
                return_value=(0, pill_end - 1, 2, 0, curses_stub.BUTTON1_PRESSED)
            )
            app._handle_mouse(MagicMock(), 30, 40)
            self.assertEqual(
                app.selected_agent_idx, before,
                f"Click inside {kind} status pill should be display-only"
            )

    def test_click_filter_zone_opens_agent_filter_panel(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
        }]
        bounds = renderer_stub.action_bar_bounds(app.sessions[0], 60)
        filter_start, _ = bounds["filter"]
        curses_stub.getmouse = MagicMock(
            return_value=(0, filter_start + 1, 2, 0, curses_stub.BUTTON1_PRESSED)
        )
        app._agent_filter_flow = MagicMock()
        app._handle_mouse(MagicMock(), 60, 40)
        app._agent_filter_flow.assert_called_once()

    def test_released_mouse_event_switches_session(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": False,
            "is_current": False,
            "type": None,
        }]
        tmux_stub.switch_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 1, 4, 0, curses_stub.BUTTON1_RELEASED)
        )
        app._handle_mouse(MagicMock(), 30, 40)
        tmux_stub.switch_session.assert_called_once_with("work")

    def test_click_current_session_kill_icon_kills_after_confirm(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
        }]
        tmux_stub.kill_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 38, 4, 0, curses_stub.BUTTON1_PRESSED)
        )

        with patch("app.confirm_action", return_value=True):
            app._handle_mouse(MagicMock(), 40, 40)

        tmux_stub.kill_session.assert_called_once_with("work")


class TestKeyboardToggle(unittest.TestCase):

    def setUp(self):
        curses_stub.LINES = 40
        curses_stub.COLS = 30
        tmux_stub.switch_session.side_effect = None
        tmux_stub.switch_session.return_value = (True, "")
        tmux_stub.get_sessions.side_effect = None
        tmux_stub.get_sessions.return_value = []
        renderer_stub.visible_session_indices.side_effect = _stub_visible_session_indices
        renderer_stub.visible_render_items.side_effect = _stub_visible_render_items
        renderer_stub.session_row_height = lambda session: 1 + min(
            len(session.get("tags") if isinstance(session.get("tags"), list) else []),
            3,
        )

    def _key(self, app, ch):
        app._handle_key(MagicMock(), 30, ch)

    def test_tab_switches_to_next_session(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": True, "is_current": True, "type": "claude"},
            {"name": "two", "attached": False, "is_current": False, "type": "codex"},
        ]
        before = app.selected_agent_idx
        tmux_stub.switch_session.reset_mock()
        self._key(app, ord("\t"))
        self.assertEqual(app.selected_agent_idx, before)
        tmux_stub.switch_session.assert_called_once_with("two")

    def test_tab_wraps_to_first_session(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": False, "is_current": False, "type": "claude"},
            {"name": "two", "attached": True, "is_current": True, "type": "codex"},
        ]
        tmux_stub.switch_session.reset_mock()
        self._key(app, ord("\t"))
        tmux_stub.switch_session.assert_called_once_with("one")

    def test_shift_tab_switches_to_previous_session(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": False, "is_current": False, "type": "claude"},
            {"name": "two", "attached": True, "is_current": True, "type": "codex"},
        ]
        tmux_stub.switch_session.reset_mock()
        self._key(app, curses_stub.KEY_BTAB)
        tmux_stub.switch_session.assert_called_once_with("one")

    def test_g_and_number_jump_sessions(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": False, "is_current": False, "type": "claude"},
            {"name": "two", "attached": True, "is_current": True, "type": "codex"},
            {"name": "three", "attached": False, "is_current": False, "type": "gemini"},
        ]
        app._refresh = MagicMock()
        tmux_stub.switch_session.reset_mock()
        self._key(app, ord("g"))
        self._key(app, ord("2"))
        self.assertEqual(
            [call.args[0] for call in tmux_stub.switch_session.call_args_list],
            ["one", "two"],
        )

    def test_number_jump_uses_visible_scrolled_session(self):
        app = App()
        app.sessions = [
            {
                "name": f"session-{index}",
                "attached": index == 0,
                "is_current": index == 0,
                "type": "claude",
            }
            for index in range(8)
        ]
        app.scroll_offset = 2
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 40, ord("1"), 8)

        tmux_stub.switch_session.assert_called_once_with("session-2")

    def test_group_picker_assigns_selected_session(self):
        app = App()
        app._replace_group_state(group_model.default_data())
        app.sessions = [
            {"name": "work", "attached": True, "is_current": True, "type": "claude"},
        ]
        app._save_groups = MagicMock()

        with patch("app.get_group_picker", return_value="focus") as picker:
            app._handle_key(MagicMock(), 60, ord("G"), 20)

        picker.assert_called_once()
        self.assertEqual(app.assignments["work"], "focus")
        app._save_groups.assert_called_once()

    def test_space_toggles_current_group_collapsed(self):
        app = App()
        app._replace_group_state(group_model.default_data())
        app.sessions = [
            {"name": "work", "attached": True, "is_current": True, "type": "claude"},
        ]
        app.assignments = {"work": "focus"}
        app.cursor_index = 0
        app._save_groups = MagicMock()

        app._handle_key(MagicMock(), 60, ord(" "), 20)

        focus = next(group for group in app.groups if group["id"] == "focus")
        self.assertTrue(focus["collapsed"])
        app._save_groups.assert_called_once()

    def test_mouse_click_group_header_toggles_collapsed(self):
        app = App()
        app._replace_group_state(group_model.default_data())
        app.sessions = [
            {"name": "work", "attached": True, "is_current": True, "type": "claude"},
        ]
        app.assignments = {"work": "focus"}
        app.cursor_index = 0
        app._save_groups = MagicMock()
        tmux_stub.switch_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 2, 4, 0, curses_stub.BUTTON1_PRESSED)
        )

        app._handle_mouse(MagicMock(), 60, 20)

        focus = next(group for group in app.groups if group["id"] == "focus")
        self.assertTrue(focus["collapsed"])
        app._save_groups.assert_called_once()
        tmux_stub.switch_session.assert_not_called()

    def test_grouped_cursor_moves_in_visual_order(self):
        app = App()
        app._replace_group_state(group_model.default_data())
        app.sessions = [
            {"name": "one", "attached": False, "is_current": False, "type": "claude"},
            {"name": "two", "attached": True, "is_current": True, "type": "codex"},
        ]
        app.assignments = {"one": "in-progress", "two": "focus"}
        app.cursor_index = 1
        app._refresh = MagicMock()
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 60, curses_stub.KEY_DOWN, 20)
        app._handle_key(MagicMock(), 60, curses_stub.KEY_ENTER, 20)

        self.assertEqual(app.cursor_index, 0)
        tmux_stub.switch_session.assert_called_once_with("one")

    def test_collapsing_selected_group_moves_selection_to_visible_session(self):
        app = App()
        app._replace_group_state(group_model.default_data())
        app.sessions = [
            {"name": "work", "attached": True, "is_current": True, "type": "claude"},
            {"name": "next", "attached": False, "is_current": False, "type": "codex"},
        ]
        app.assignments = {"work": "focus", "next": "in-progress"}
        app.cursor_index = 0
        app._save_groups = MagicMock()

        app._handle_key(MagicMock(), 60, ord(" "), 20)

        focus = next(group for group in app.groups if group["id"] == "focus")
        self.assertTrue(focus["collapsed"])
        self.assertEqual(app.cursor_index, 1)
        self.assertEqual(app._selected_session()["name"], "next")

    def test_move_session_within_group_persists_manual_order(self):
        app = App()
        app._replace_group_state(group_model.default_data())
        app.sessions = [
            {"name": "one", "attached": True, "is_current": True, "type": "claude"},
            {"name": "two", "attached": False, "is_current": False, "type": "claude"},
        ]
        app.assignments = {"one": "focus", "two": "focus"}
        app.cursor_index = 1
        app._save_groups = MagicMock()

        app._handle_key(MagicMock(), 60, ord("<"), 20)

        self.assertEqual(app.session_order["focus"], ["two", "one"])
        app._save_groups.assert_called_once()

    def test_end_moves_highlight_to_last_filtered_session(self):
        app = App()
        app.sessions = [
            {"name": "api", "attached": True, "is_current": True, "type": "claude"},
            {"name": "docs", "attached": False, "is_current": False, "type": "codex"},
            {"name": "api-tests", "attached": False, "is_current": False, "type": "gemini"},
        ]
        app.search_query = "api"
        app._refresh = MagicMock()
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_END, 20)

        self.assertEqual(app.cursor_index, 1)
        tmux_stub.switch_session.assert_not_called()

    def test_tab_with_one_session_does_nothing(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": True, "is_current": True, "type": "claude"},
        ]
        tmux_stub.switch_session.reset_mock()
        self._key(app, ord("\t"))
        tmux_stub.switch_session.assert_not_called()

    def test_left_arrow_is_not_an_agent_toggle(self):
        app = App()
        before = app.selected_agent_idx
        self._key(app, curses_stub.KEY_LEFT)
        self.assertEqual(app.selected_agent_idx, before)

    def test_right_arrow_is_not_an_agent_toggle(self):
        app = App()
        before = app.selected_agent_idx
        self._key(app, curses_stub.KEY_RIGHT)
        self.assertEqual(app.selected_agent_idx, before)

    def test_up_down_arrows_are_not_agent_toggles(self):
        app = App()
        before = app.selected_agent_idx
        self._key(app, curses_stub.KEY_UP)
        self.assertEqual(app.selected_agent_idx, before)
        self._key(app, curses_stub.KEY_DOWN)
        self.assertEqual(app.selected_agent_idx, before)

    def test_down_and_enter_switch_highlighted_session(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": True, "is_current": True, "type": "claude"},
            {"name": "two", "attached": False, "is_current": False, "type": "codex"},
        ]
        app._refresh = MagicMock()
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_DOWN, 20)
        app._handle_key(MagicMock(), 40, curses_stub.KEY_ENTER, 20)

        tmux_stub.switch_session.assert_called_once_with("two")

    def test_page_keys_scroll_highlight_without_switching(self):
        app = App()
        app.sessions = [
            {
                "name": f"session-{index}",
                "attached": index == 0,
                "is_current": index == 0,
                "type": "claude",
            }
            for index in range(8)
        ]
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_NPAGE, 8)

        self.assertEqual(app.cursor_index, 2)
        self.assertEqual(app.scroll_offset, 0)
        tmux_stub.switch_session.assert_not_called()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_NPAGE, 8)

        self.assertEqual(app.cursor_index, 4)
        self.assertEqual(app.scroll_offset, 2)
        tmux_stub.switch_session.assert_not_called()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_PPAGE, 8)

        self.assertEqual(app.cursor_index, 2)
        tmux_stub.switch_session.assert_not_called()

    def test_home_end_keys_move_highlight_to_list_bounds(self):
        app = App()
        app.sessions = [
            {
                "name": f"session-{index}",
                "attached": index == 1,
                "is_current": index == 1,
                "type": "claude",
            }
            for index in range(5)
        ]
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_END, 8)
        self.assertEqual(app.cursor_index, 4)

        app._handle_key(MagicMock(), 40, curses_stub.KEY_HOME, 8)
        self.assertEqual(app.cursor_index, 0)
        tmux_stub.switch_session.assert_not_called()

    def test_mouse_wheel_scrolls_without_switching_session(self):
        app = App()
        app.sessions = [
            {
                "name": f"session-{index}",
                "attached": index == 0,
                "is_current": index == 0,
                "type": "claude",
            }
            for index in range(8)
        ]
        tmux_stub.switch_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 1, 5, 0, curses_stub.BUTTON4_RELEASED)
        )

        app._handle_mouse(MagicMock(), 40, 8)

        self.assertEqual(app.cursor_index, 3)
        self.assertEqual(app.scroll_offset, 1)
        tmux_stub.switch_session.assert_not_called()

    def test_clicking_session_detail_line_only_moves_highlight(self):
        app = App()
        app.sessions = [
            {
                "name": "work",
                "attached": True,
                "is_current": True,
                "type": "claude",
                "tags": ["api"],
            },
        ]
        tmux_stub.switch_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 1, 5, 0, curses_stub.BUTTON1_PRESSED)
        )

        with patch("app.session_index_at_row", return_value=0):
            with patch("app.session_row_is_action_line", return_value=False):
                app._handle_mouse(MagicMock(), 40, 20)

        self.assertEqual(app.cursor_index, 0)
        tmux_stub.switch_session.assert_not_called()

        curses_stub.getmouse = MagicMock(
            return_value=(0, 1, 5, 0, curses_stub.BUTTON4_PRESSED)
        )

        app._handle_mouse(MagicMock(), 40, 8)

        self.assertEqual(app.cursor_index, 0)
        self.assertEqual(app.scroll_offset, 0)
        tmux_stub.switch_session.assert_not_called()

    def test_clicking_error_row_does_not_switch_hidden_session(self):
        app = App()
        app.sessions = [
            {
                "name": f"session-{index}",
                "attached": index == 0,
                "is_current": index == 0,
                "type": "claude",
            }
            for index in range(6)
        ]
        tmux_stub.switch_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 1, 7, 0, curses_stub.BUTTON1_PRESSED)
        )

        app._handle_mouse(MagicMock(), 40, 8)

        self.assertIsNone(app.cursor_index)
        tmux_stub.switch_session.assert_not_called()

    def test_clicking_inline_search_row_does_not_switch_hidden_session(self):
        app = App()
        app.search_active = True
        app.sessions = [
            {
                "name": f"session-{index}",
                "attached": index == 0,
                "is_current": index == 0,
                "type": "claude",
            }
            for index in range(6)
        ]
        tmux_stub.switch_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 1, 7, 0, curses_stub.BUTTON1_PRESSED)
        )

        app._handle_mouse(MagicMock(), 40, 9)

        self.assertIsNone(app.cursor_index)
        tmux_stub.switch_session.assert_not_called()

    def test_inline_search_page_keys_scroll_matches(self):
        app = App()
        app.sessions = [
            {
                "name": f"api-{index}",
                "attached": index == 0,
                "is_current": index == 0,
                "type": "claude",
            }
            for index in range(8)
        ]
        app._handle_key(MagicMock(), 40, ord("/"), 9)
        app._handle_key(MagicMock(), 40, ord("a"), 9)

        app._handle_key(MagicMock(), 40, curses_stub.KEY_NPAGE, 9)

        self.assertEqual(app.cursor_index, 2)
        self.assertEqual(app.search_query, "a")

    def test_cursor_actions_operate_on_highlighted_session(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": True, "is_current": True, "type": "claude"},
            {"name": "two", "attached": False, "is_current": False, "type": "codex"},
        ]
        tmux_stub.kill_session.reset_mock()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_DOWN, 20)
        with patch("app.confirm_action", return_value=True):
            app._handle_key(MagicMock(), 40, ord("d"), 20)

        tmux_stub.kill_session.assert_called_once_with("two")

    def test_tag_shortcut_operates_on_highlighted_session(self):
        app = App()
        app.sessions = [
            {"name": "one", "attached": True, "is_current": True, "type": "claude"},
            {
                "name": "two",
                "attached": False,
                "is_current": False,
                "type": "codex",
                "tags": [],
            },
        ]
        tmux_stub.set_session_tags.reset_mock()

        app._handle_key(MagicMock(), 40, curses_stub.KEY_DOWN, 20)
        with patch("app.get_text_input", return_value="api"):
            app._handle_key(MagicMock(), 40, ord("t"), 20)

        tmux_stub.set_session_tags.assert_called_once_with("two", ["api"])

    def test_inline_search_filters_and_enter_switches_match(self):
        app = App()
        app.sessions = [
            {"name": "api", "attached": True, "is_current": True, "type": "claude"},
            {
                "name": "docs",
                "attached": False,
                "is_current": False,
                "type": "codex",
                "note": "write readme",
            },
        ]
        app._refresh = MagicMock()
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 40, ord("/"), 20)
        for ch in "read":
            app._handle_key(MagicMock(), 40, ord(ch), 20)
        app._handle_key(MagicMock(), 40, curses_stub.KEY_ENTER, 20)

        self.assertTrue(app.search_active)
        self.assertEqual(app.search_query, "read")
        tmux_stub.switch_session.assert_called_once_with("docs")

    def test_inline_search_enter_with_no_matches_does_not_switch(self):
        app = App()
        app.sessions = [
            {"name": "api", "attached": True, "is_current": True, "type": "claude"},
        ]
        tmux_stub.switch_session.reset_mock()

        app._handle_key(MagicMock(), 40, ord("/"), 20)
        app._handle_key(MagicMock(), 40, ord("z"), 20)
        app._handle_key(MagicMock(), 40, curses_stub.KEY_ENTER, 20)

        self.assertTrue(app.search_active)
        self.assertEqual(app.search_query, "z")
        tmux_stub.switch_session.assert_not_called()

    def test_escape_clears_inline_search(self):
        app = App()
        app.sessions = [
            {"name": "api", "attached": True, "is_current": True, "type": "claude"},
        ]

        app._handle_key(MagicMock(), 40, ord("/"), 20)
        app._handle_key(MagicMock(), 40, ord("a"), 20)
        app._handle_key(MagicMock(), 40, 27, 20)

        self.assertFalse(app.search_active)
        self.assertEqual(app.search_query, "")

    def test_screen_size_uses_window_dimensions_for_resize_redraw(self):
        app = App()
        stdscr = MagicMock()
        stdscr.getmaxyx.return_value = (24, 96)

        self.assertEqual(app._screen_size(stdscr), (24, 96))

    def test_resize_key_forces_window_redraw(self):
        app = App()
        stdscr = MagicMock()
        stdscr.getmaxyx.return_value = (24, 96)
        app._last_screen_size = (20, 40)

        app._handle_key(stdscr, 40, curses_stub.KEY_RESIZE, 20)

        stdscr.clear.assert_called()
        stdscr.redrawwin.assert_called()
        self.assertEqual(app._last_screen_size, (24, 96))

    def test_new_session_opens_picker_at_selected_agent(self):
        """n opens the picker pre-highlighted at selected_agent_idx."""
        app = App()
        app.selected_agent_idx = 2   # devin
        with patch("app.get_new_session_form", return_value=None) as mock_picker:
            app._new_session_flow(MagicMock(), 30)
            mock_picker.assert_called_once()
            _, _, initial_idx, _ = mock_picker.call_args[0]
            self.assertEqual(initial_idx, 2)

    def test_new_app_uses_configured_default_agent(self):
        with patch("app._settings.default_agent", return_value="gemini"):
            app = App()

        self.assertEqual(app._selected_agent()["id"], "gemini")

    def test_new_session_updates_displayed_agent_after_form_choice(self):
        app = App()
        tmux_stub.create_agentic_session.reset_mock()
        tmux_stub.switch_session.reset_mock()
        with patch("app.get_new_session_form", return_value=("gemini", "work")):
            app._new_session_flow(MagicMock(), 30)

        self.assertEqual(app._selected_agent()["id"], "gemini")
        tmux_stub.create_agentic_session.assert_called_once_with("work", "gemini")
        tmux_stub.switch_session.assert_called_once_with("work")

    def test_new_session_respects_auto_switch_setting(self):
        app = App()
        tmux_stub.create_agentic_session.reset_mock()
        tmux_stub.switch_session.reset_mock()
        with patch("app.get_new_session_form", return_value=("claude", "work")):
            with patch("app._settings.auto_switch_on_create", return_value=False):
                app._new_session_flow(MagicMock(), 30)

        tmux_stub.create_agentic_session.assert_called_once_with("work", "claude")
        tmux_stub.switch_session.assert_not_called()

    def test_command_palette_key_runs_selected_action(self):
        app = App()
        stdscr = MagicMock()
        app._new_session_flow = MagicMock()

        with patch("app.get_command_palette", return_value="new") as palette:
            app._handle_key(stdscr, 40, ord("p"))

        palette.assert_called_once()
        app._new_session_flow.assert_called_once_with(stdscr, 40)

    def test_every_command_palette_action_has_a_shortcut_and_quit(self):
        app = App()
        actions = app._command_actions()
        shortcuts = [str(action.get("shortcut") or "").strip() for action in actions]
        by_id = {action["id"]: action for action in actions}
        self.assertTrue(all(shortcuts))
        self.assertEqual(len(shortcuts), len(set(shortcuts)))
        self.assertEqual(by_id["tags"]["shortcut"], "t")
        self.assertEqual(by_id["tag-session"]["shortcut"], "#")
        self.assertEqual(by_id["template"]["shortcut"], "m")
        self.assertEqual(by_id["delete"]["shortcut"], "d")
        self.assertEqual(by_id["auto-retry"]["shortcut"], "R")
        self.assertEqual(by_id["auto-retry"]["label"], "Toggle auto retry")
        self.assertEqual(by_id["privileged-mode"]["shortcut"], "P")
        self.assertEqual(by_id["delete"]["label"], "Delete selected session")
        self.assertEqual(by_id["import"]["label"], "Switch agent / clone")
        self.assertEqual(by_id["help"]["shortcut"], "?")
        self.assertIn("quit", {action["id"] for action in actions})

    def test_question_mark_opens_keyboard_help_without_error(self):
        app = App()
        stdscr = MagicMock()
        app._set_error("old error")
        input_stub.get_keyboard_help.reset_mock()

        app._handle_key(stdscr, 40, ord("?"))

        input_stub.get_keyboard_help.assert_called_once()
        self.assertIs(input_stub.get_keyboard_help.call_args.args[0], stdscr)
        self.assertEqual(input_stub.get_keyboard_help.call_args.args[1], 40)
        self.assertIn("help", {
            action["id"] for action in input_stub.get_keyboard_help.call_args.args[2]
        })
        self.assertEqual(app.error_msg, "")

    def test_command_palette_expands_and_restores_sidebar_width(self):
        app = App()
        stdscr = MagicMock()
        stdscr.getmaxyx.return_value = (40, 120)
        tmux_stub.expand_current_pane_for_picker.reset_mock()
        tmux_stub.restore_pane_width.reset_mock()
        tmux_stub.expand_current_pane_for_picker.return_value = ("%1", 30, 120)

        with patch("app.get_command_palette", return_value=None) as palette:
            app._command_palette_flow(stdscr, 40)

        tmux_stub.expand_current_pane_for_picker.assert_called_once_with(
            max_width=120,
            right_margin=8,
        )
        self.assertEqual(palette.call_args.args[1], 120)
        tmux_stub.restore_pane_width.assert_called_once_with(("%1", 30, 120))
        tmux_stub.expand_current_pane_for_picker.return_value = None

    def test_privileged_mode_page_expands_to_full_available_width(self):
        app = App()
        stdscr = MagicMock()
        stdscr.getmaxyx.return_value = (40, 180)
        input_stub.get_privileged_mode_page.reset_mock()
        tmux_stub.expand_current_pane_for_picker.reset_mock()
        tmux_stub.restore_pane_width.reset_mock()
        tmux_stub.expand_current_pane_for_picker.return_value = ("%1", 30, 180)

        app._privileged_mode_flow(stdscr, 40)

        tmux_stub.expand_current_pane_for_picker.assert_called_once_with(
            max_width=1000,
            right_margin=0,
        )
        self.assertEqual(input_stub.get_privileged_mode_page.call_args.args[1], 180)
        tmux_stub.restore_pane_width.assert_called_once_with(("%1", 30, 180))
        tmux_stub.expand_current_pane_for_picker.return_value = None

    def test_command_palette_back_clears_stale_error(self):
        app = App()
        app._set_error("old error")

        with patch("app.get_command_palette", return_value=None):
            app._command_palette_flow(MagicMock(), 40)

        self.assertEqual(app.error_msg, "")

    def test_agent_filter_back_clears_stale_error(self):
        app = App()
        app._set_error("old error")

        with patch("app.get_agent_filter_panel", return_value=None):
            app._handle_key(MagicMock(), 40, ord("a"))

        self.assertEqual(app.error_msg, "")

    def test_command_palette_quit_detaches_sidebar(self):
        app = App()
        tmux_stub.detach_client.reset_mock()

        with patch("app.get_command_palette", return_value="quit"):
            app._handle_key(MagicMock(), 40, ord("p"))

        self.assertFalse(app.running)
        tmux_stub.detach_client.assert_called_once()

    def test_command_palette_new_from_template_creates_prompted_session(self):
        app = App()
        tmux_stub.get_prompt_templates.reset_mock()
        tmux_stub.create_agentic_session.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.get_prompt_templates.return_value = {"bugfix": "Fix the failing tests"}

        with patch("app.get_command_palette", side_effect=["template", "bugfix"]):
            with patch("app.get_new_session_form", return_value=("claude", "bug-work")):
                app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.create_agentic_session.assert_called_once_with(
            "bug-work", "claude", "Fix the failing tests"
        )
        tmux_stub.switch_session.assert_called_once_with("bug-work")
        tmux_stub.get_prompt_templates.return_value = {}
        tmux_stub.create_agentic_session.return_value = (True, "")

    def test_command_palette_edits_current_note(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "note": "",
        }]
        tmux_stub.set_session_note.reset_mock()

        with patch("app.get_command_palette", return_value="note"):
            with patch("app.get_text_input", return_value="review bug"):
                app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.set_session_note.assert_called_once_with("work", "review bug")

    def test_command_palette_edits_current_tags(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "tags": [],
        }]
        tmux_stub.set_session_tags.reset_mock()

        with patch("app.get_command_palette", return_value="tags"):
            with patch("app.get_text_input", return_value="bug, backend urgent"):
                app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.set_session_tags.assert_called_once_with(
            "work", ["bug", "backend", "urgent"]
        )

    def test_t_edits_current_tags(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "tags": [],
        }]
        tmux_stub.set_session_tags.reset_mock()

        with patch("app.get_text_input", return_value="ui urgent"):
            app._handle_key(MagicMock(), 40, ord("t"))

        tmux_stub.set_session_tags.assert_called_once_with("work", ["ui", "urgent"])

    def test_hash_attaches_tags_to_chosen_session(self):
        app = App()
        app.sessions = [
            {
                "name": "current",
                "attached": True,
                "is_current": True,
                "type": "claude",
                "tags": [],
            },
            {
                "name": "other",
                "attached": False,
                "is_current": False,
                "type": "codex",
                "tags": ["old"],
                "project_path": "/other-project",
            },
        ]
        tmux_stub.set_session_tags.reset_mock()

        with patch("app.get_command_palette", return_value="other") as picker:
            with patch("app.get_text_input", return_value="api urgent"):
                app._handle_key(MagicMock(), 80, ord("#"))

        picker.assert_called_once()
        self.assertEqual(picker.call_args.kwargs["title"], " TAG SESSION ")
        tmux_stub.set_session_tags.assert_called_once_with(
            "other",
            ["api", "urgent"],
            "/other-project",
        )

    def test_command_palette_can_attach_tags_to_session(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "tags": [],
        }]
        tmux_stub.set_session_tags.reset_mock()

        with patch("app.get_command_palette", side_effect=["tag-session", "work"]):
            with patch("app.get_text_input", return_value="backend"):
                app._handle_key(MagicMock(), 80, ord("p"))

        tmux_stub.set_session_tags.assert_called_once_with("work", ["backend"])

    def test_tag_session_back_clears_stale_error(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "tags": [],
        }]
        app._set_error("old error")

        with patch("app.get_command_palette", return_value=None):
            app._handle_key(MagicMock(), 80, ord("#"))

        self.assertEqual(app.error_msg, "")

    def test_edit_tags_back_clears_stale_error(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "tags": [],
        }]
        app._set_error("old error")

        with patch("app.get_text_input", return_value=None):
            app._handle_key(MagicMock(), 80, ord("t"))

        self.assertEqual(app.error_msg, "")

    def test_command_palette_toggles_favorite(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
        }]
        tmux_stub.toggle_session_flag.reset_mock()

        with patch("app.get_command_palette", return_value="favorite"):
            app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.toggle_session_flag.assert_called_once_with("work", "favorite")

    def test_auto_retry_shortcut_toggles_selected_claude_session(self):
        app = App()
        app.sessions = [
            {"name": "work", "attached": True, "is_current": True, "type": "claude"},
        ]
        tmux_stub.toggle_session_auto_retry.reset_mock()
        tmux_stub.toggle_session_auto_retry.return_value = (
            True,
            "auto retry enabled",
            True,
        )

        app._handle_key(MagicMock(), 40, ord("R"))

        tmux_stub.toggle_session_auto_retry.assert_called_once_with("work", None, "claude")
        self.assertEqual(app.error_msg, "auto retry enabled")
        self.assertEqual(app.error_severity, "info")

    def test_auto_retry_shortcut_toggles_selected_shell_retry_agents(self):
        for agent_id, label in (
            ("codex", "Codex"),
            ("devin", "Devin"),
            ("gemini", "Gemini"),
        ):
            with self.subTest(agent_id=agent_id):
                app = App()
                app.sessions = [
                    {"name": "work", "attached": True, "is_current": True, "type": agent_id},
                ]
                tmux_stub.toggle_session_auto_retry.reset_mock()
                tmux_stub.toggle_session_auto_retry.return_value = (
                    True,
                    f"{label} auto retry saved; restart or resurrect this session to activate",
                    True,
                )

                app._handle_key(MagicMock(), 40, ord("R"))

                tmux_stub.toggle_session_auto_retry.assert_called_once_with("work", None, agent_id)
                self.assertEqual(
                    app.error_msg,
                    f"{label} auto retry saved; restart or resurrect this session to activate",
                )
                self.assertEqual(app.error_severity, "info")

    def test_auto_retry_rejects_unsupported_session(self):
        app = App()
        app.sessions = [
            {"name": "work", "attached": True, "is_current": True, "type": "opencode"},
        ]
        tmux_stub.toggle_session_auto_retry.reset_mock()

        app._handle_key(MagicMock(), 40, ord("R"))

        tmux_stub.toggle_session_auto_retry.assert_not_called()
        self.assertEqual(app.error_msg, "Auto retry supports Claude, Codex, Devin, and Gemini only")

    def test_auto_retry_mouse_button_toggles_row(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
        }]
        tmux_stub.toggle_session_auto_retry.reset_mock()
        app.cursor_index = 0
        curses_stub.getmouse = MagicMock(
            return_value=(0, 32, 4, 0, curses_stub.BUTTON1_PRESSED)
        )

        app._handle_mouse(MagicMock(), 40, 40)

        tmux_stub.toggle_session_auto_retry.assert_called_once_with("work", None, "claude")

    def test_visible_auto_retry_mouse_zone_toggles_unhighlighted_claude_row(self):
        app = App()
        app.sessions = [
            {
                "name": "current",
                "attached": True,
                "is_current": True,
                "type": "claude",
            },
            {
                "name": "target",
                "attached": False,
                "is_current": False,
                "type": "claude",
                "auto_retry": False,
            },
        ]
        app.cursor_index = 0
        tmux_stub.toggle_session_auto_retry.reset_mock()
        tmux_stub.switch_session.reset_mock()
        curses_stub.getmouse = MagicMock(
            return_value=(0, 32, 5, 0, curses_stub.BUTTON1_PRESSED)
        )

        app._handle_mouse(MagicMock(), 40, 40)

        tmux_stub.toggle_session_auto_retry.assert_called_once_with("target", None, "claude")
        tmux_stub.switch_session.assert_not_called()

    def test_command_palette_safe_cleanup_confirms_and_kills_candidates(self):
        app = App()
        app.sessions = [
            {"name": "work", "attached": True, "is_current": True, "type": "claude"},
            {"name": "old", "attached": False, "is_current": False, "type": None},
        ]
        sessions = app.sessions
        candidate = sessions[1]
        tmux_stub.cleanup_candidates.reset_mock()
        tmux_stub.safe_cleanup_sessions.reset_mock()
        tmux_stub.cleanup_candidates.return_value = [candidate]
        tmux_stub.safe_cleanup_sessions.return_value = (True, "", 1)

        with patch("app.get_command_palette", return_value="cleanup"):
            with patch("app.confirm_action", return_value=True):
                app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.cleanup_candidates.assert_called_once_with(sessions)
        tmux_stub.safe_cleanup_sessions.assert_called_once_with(sessions)
        self.assertEqual(app.error_msg, "Cleaned 1 sessions")
        self.assertEqual(app.error_severity, "info")
        tmux_stub.cleanup_candidates.return_value = []
        tmux_stub.safe_cleanup_sessions.return_value = (True, "", 0)

    def test_agent_filter_key_keeps_current_and_selected_agent_sessions(self):
        app = App()
        tmux_stub.get_sessions.return_value = [
            {"name": "current", "attached": True, "is_current": True, "type": "codex"},
            {"name": "claude", "attached": False, "is_current": False, "type": "claude"},
            {"name": "gemini", "attached": False, "is_current": False, "type": "gemini"},
            {"name": "shell", "attached": False, "is_current": False, "type": None},
        ]

        with patch("app.get_agent_filter_panel", return_value={"claude"}) as panel:
            stdscr = MagicMock()
            app._handle_key(stdscr, 60, ord("a"))

        panel.assert_called_once_with(stdscr, 60, set(), [], set())
        self.assertEqual(app.agent_filters, {"claude"})
        self.assertEqual([session["name"] for session in app.sessions], ["current", "claude"])
        tmux_stub.get_sessions.return_value = []

    def test_agent_filter_empty_selection_clears_filter(self):
        app = App()
        app.agent_filters = {"claude"}
        tmux_stub.get_sessions.return_value = [
            {"name": "claude", "attached": False, "is_current": False, "type": "claude"},
            {"name": "gemini", "attached": False, "is_current": False, "type": "gemini"},
        ]

        with patch("app.get_agent_filter_panel", return_value=set()):
            app._handle_key(MagicMock(), 60, ord("a"))

        self.assertEqual(app.agent_filters, set())
        self.assertEqual([session["name"] for session in app.sessions], ["claude", "gemini"])
        tmux_stub.get_sessions.return_value = []

    def test_tag_filter_keeps_current_and_matching_tagged_sessions(self):
        app = App()
        tmux_stub.get_sessions.return_value = [
            {
                "name": "current",
                "attached": True,
                "is_current": True,
                "type": "codex",
                "tags": ["ui"],
            },
            {
                "name": "api",
                "attached": False,
                "is_current": False,
                "type": "claude",
                "tags": ["backend"],
            },
            {
                "name": "docs",
                "attached": False,
                "is_current": False,
                "type": "claude",
                "tags": ["docs"],
            },
        ]

        with patch(
            "app.get_agent_filter_panel",
            return_value={"agents": set(), "tags": {"backend"}},
        ) as panel:
            stdscr = MagicMock()
            app._handle_key(stdscr, 60, ord("a"))

        panel.assert_called_once_with(stdscr, 60, set(), ["backend", "docs", "ui"], set())
        self.assertEqual(app.agent_filters, set())
        self.assertEqual(app.tag_filters, {"backend"})
        self.assertEqual([session["name"] for session in app.sessions], ["current", "api"])
        tmux_stub.get_sessions.return_value = []

    def test_command_palette_opens_agent_filter(self):
        app = App()

        with patch("app.get_command_palette", return_value="agent-filter"):
            with patch("app.get_agent_filter_panel", return_value={"codex"}) as panel:
                app._handle_key(MagicMock(), 60, ord("p"))

        panel.assert_called_once()
        self.assertEqual(app.agent_filters, {"codex"})

    def test_project_filter_keeps_current_and_project_sessions(self):
        app = App()
        tmux_stub.current_project_path.return_value = "/project"
        tmux_stub.get_sessions.return_value = [
            {"name": "current", "is_current": True, "project_path": "/other"},
            {"name": "same", "is_current": False, "project_path": "/project"},
            {"name": "other", "is_current": False, "project_path": "/other"},
        ]

        app._toggle_project_filter()

        self.assertTrue(app.project_filter_only)
        self.assertEqual([session["name"] for session in app.sessions], ["current", "same"])
        tmux_stub.get_sessions.return_value = []

    def test_command_palette_exports_current_session(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
        }]
        tmux_stub.export_session_summary.reset_mock()

        with patch("app.get_command_palette", return_value="export"):
            app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.export_session_summary.assert_called_once_with(app.sessions[0])
        self.assertIn("Exported", app.error_msg)
        self.assertEqual(app.error_severity, "info")

    def test_command_palette_resurrects_sessions(self):
        app = App()
        tmux_stub.resurrect_sessions.reset_mock()

        with patch("app.get_command_palette", return_value="resurrect"):
            app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.resurrect_sessions.assert_called_once()
        self.assertEqual(app.error_msg, "Restored 1 sessions")
        self.assertEqual(app.error_severity, "info")

    def test_command_palette_opens_current_path_shell(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "project_path": "/project",
        }]
        current = app.sessions[0]
        tmux_stub.open_session_path_shell.reset_mock()
        tmux_stub.switch_session.reset_mock()

        with patch("app.get_command_palette", return_value="open-path"):
            app._handle_key(MagicMock(), 40, ord("p"))

        tmux_stub.open_session_path_shell.assert_called_once_with(current)
        tmux_stub.switch_session.assert_called_once_with("project-shell")

    def test_load_session_rejects_non_claude_agents(self):
        app = App()
        tmux_stub.get_resumable_sessions.reset_mock()
        tmux_stub.restore_pane_width.reset_mock()
        with patch("app.get_agent_choice_form", return_value="gemini"):
            app._load_session_flow(MagicMock(), 40)

        self.assertEqual(app._selected_agent()["id"], "gemini")
        self.assertEqual(app.error_msg, "Gemini CLI load is not supported yet")
        tmux_stub.get_resumable_sessions.assert_not_called()
        tmux_stub.restore_pane_width.assert_called_once()

    def test_load_agent_picker_excludes_empty_shell(self):
        app = App()

        with patch("app.get_agent_choice_form", return_value=None) as agent_form:
            app._load_session_flow(MagicMock(), 40)

        load_agents = agent_form.call_args.kwargs["agents"]
        self.assertNotIn("none", {agent["id"] for agent in load_agents})

    def test_load_cancel_clears_stale_error(self):
        app = App()
        app._set_error("old error")

        with patch("app.get_agent_choice_form", return_value=None):
            app._load_session_flow(MagicMock(), 40)

        self.assertEqual(app.error_msg, "")

    def test_load_claude_session_creates_resumed_tmux_session(self):
        app = App()
        record = {"id": "abc-123", "title": "old work"}

        tmux_stub.get_resumable_sessions.reset_mock()
        tmux_stub.create_resumed_session.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.expand_current_pane_for_picker.reset_mock()
        tmux_stub.restore_pane_width.reset_mock()
        tmux_stub.expand_current_pane_for_picker.return_value = ("%1", 30, 90)

        with patch("app.get_agent_choice_form", return_value="claude"):
            with patch("app.get_resumable_session_picker", return_value=record) as picker:
                tmux_stub.get_resumable_sessions.return_value = (True, "", [record])
                tmux_stub.create_resumed_session.return_value = (True, "", "old_work")
                app._load_session_flow(MagicMock(), 40)

        tmux_stub.get_resumable_sessions.assert_called_once_with("claude")
        self.assertEqual(picker.call_args[0][1], 90)
        tmux_stub.create_resumed_session.assert_called_once_with("claude", record)
        tmux_stub.switch_session.assert_called_once_with("old_work")
        tmux_stub.restore_pane_width.assert_called_once_with(("%1", 30, 90))
        tmux_stub.expand_current_pane_for_picker.return_value = None
        tmux_stub.get_resumable_sessions.return_value = (True, "", [])
        tmux_stub.create_resumed_session.return_value = (True, "", "loaded")

    def test_load_codex_session_creates_resumed_tmux_session(self):
        app = App()
        record = {
            "id": "019ebb9c-139a-74d0-b355-8db334d570e1",
            "title": "Codex load work",
        }

        tmux_stub.get_resumable_sessions.reset_mock()
        tmux_stub.create_resumed_session.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.get_resumable_sessions.return_value = (True, "", [record])
        tmux_stub.create_resumed_session.return_value = (True, "", "Codex_load_work")

        with patch("app.get_agent_choice_form", return_value="codex"):
            with patch("app.get_resumable_session_picker", return_value=record):
                app._load_session_flow(MagicMock(), 40)

        tmux_stub.get_resumable_sessions.assert_called_once_with("codex")
        tmux_stub.create_resumed_session.assert_called_once_with("codex", record)
        tmux_stub.switch_session.assert_called_once_with("Codex_load_work")
        tmux_stub.get_resumable_sessions.return_value = (True, "", [])
        tmux_stub.create_resumed_session.return_value = (True, "", "loaded")

    def test_load_session_clone_creates_cloned_tmux_session(self):
        app = App()
        record = {"id": "abc-123", "title": "old work"}
        clone_request = {"_amux_action": input_stub.CLONE, "record": record}

        tmux_stub.get_resumable_sessions.reset_mock()
        tmux_stub.create_resumed_session.reset_mock()
        tmux_stub.create_cloned_session.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.restore_pane_width.reset_mock()
        tmux_stub.get_resumable_sessions.return_value = (True, "", [record])
        tmux_stub.create_cloned_session.return_value = (True, "", "clone_work")

        with patch("app.get_agent_choice_form", return_value="claude"):
            with patch("app.get_resumable_session_picker", return_value=clone_request):
                with patch("app.get_session_name", return_value="clone work"):
                    app._load_session_flow(MagicMock(), 40)

        tmux_stub.create_resumed_session.assert_not_called()
        tmux_stub.create_cloned_session.assert_called_once_with(
            "claude", record, "clone work"
        )
        tmux_stub.switch_session.assert_called_once_with("clone_work")
        tmux_stub.restore_pane_width.assert_called_once()

        tmux_stub.get_resumable_sessions.return_value = (True, "", [])
        tmux_stub.create_cloned_session.return_value = (True, "", "cloned")

    def test_load_session_back_returns_to_agent_picker(self):
        app = App()
        record = {"id": "abc-123", "title": "old work"}
        app._set_error("old error")

        tmux_stub.get_resumable_sessions.reset_mock()
        tmux_stub.create_resumed_session.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.restore_pane_width.reset_mock()
        tmux_stub.get_resumable_sessions.return_value = (True, "", [record])
        tmux_stub.create_resumed_session.return_value = (True, "", "old_work")

        with patch("app.get_agent_choice_form", side_effect=["claude", "claude"]) as agent_form:
            with patch("app.get_resumable_session_picker", side_effect=[input_stub.BACK, record]):
                app._load_session_flow(MagicMock(), 40)

        self.assertEqual(agent_form.call_count, 2)
        self.assertEqual(app.error_msg, "")
        tmux_stub.create_resumed_session.assert_called_once_with("claude", record)
        tmux_stub.switch_session.assert_called_once_with("old_work")
        tmux_stub.restore_pane_width.assert_called_once()

        tmux_stub.get_resumable_sessions.return_value = (True, "", [])
        tmux_stub.create_resumed_session.return_value = (True, "", "loaded")

    def test_tui_create_claude_session_then_exit_session_exists(self):
        session_name = "claude-work"
        sessions = [{"name": "main", "attached": True, "is_current": True, "type": None}]

        def get_sessions():
            return [session.copy() for session in sessions]

        def create_session(name, agent_id):
            sessions.append({
                "name": name,
                "attached": False,
                "is_current": False,
                "type": agent_id,
            })
            return True, ""

        def switch_session(name):
            for session in sessions:
                session["is_current"] = session["name"] == name
            return True, ""

        app = App()
        stdscr = MagicMock()
        stdscr.getch.side_effect = [ord("n"), ord("q")]

        tmux_stub.get_sessions.side_effect = get_sessions
        tmux_stub.create_agentic_session.side_effect = create_session
        tmux_stub.switch_session.side_effect = switch_session

        with patch("app.get_new_session_form", return_value=("claude", session_name)):
            app.run(stdscr)

        self.assertIn(session_name, {session["name"] for session in sessions})
        self.assertTrue(
            next(session for session in sessions if session["name"] == session_name)["is_current"]
        )

        tmux_stub.get_sessions.side_effect = None
        tmux_stub.get_sessions.return_value = []
        tmux_stub.create_agentic_session.side_effect = None
        tmux_stub.create_agentic_session.return_value = (True, "")
        tmux_stub.switch_session.side_effect = None
        tmux_stub.switch_session.return_value = (True, "")

    def test_other_keys_do_not_cycle(self):
        app = App()
        before = app.selected_agent_idx
        for ch in (ord("x"), ord("z"), ord("1"), 27):
            self._key(app, ch)
        self.assertEqual(app.selected_agent_idx, before)

    def test_d_kills_current_session_after_confirm(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "codex",
        }]
        tmux_stub.kill_session.reset_mock()

        with patch("app.confirm_action", return_value=True):
            app._handle_key(MagicMock(), 40, ord("d"))

        tmux_stub.kill_session.assert_called_once_with("work")

    def test_d_can_kill_without_confirmation_when_configured(self):
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": False,
            "is_current": False,
            "type": "codex",
        }]
        tmux_stub.kill_session.reset_mock()

        with patch("app._settings.confirm_kill", return_value=False):
            with patch("app.confirm_action") as confirm:
                app._handle_key(MagicMock(), 40, ord("d"))

        confirm.assert_not_called()
        tmux_stub.kill_session.assert_called_once_with("work")

    def test_refresh_auto_sleeps_idle_sessions_when_configured(self):
        app = App()
        now = 10000.0
        session = {
            "name": "old",
            "attached": False,
            "is_current": False,
            "type": "claude",
            "project_path": "/project",
            "last_activity_at": now - 3 * 3600,
            "sleeping": False,
        }
        tmux_stub.get_sessions.return_value = [session]
        tmux_stub.current_project_path.return_value = "/project"
        tmux_stub.set_session_flag.reset_mock()

        with patch("app._settings.auto_sleep_after_hours", return_value=2):
            with patch("app.time.time", return_value=now):
                app._refresh()

        tmux_stub.set_session_flag.assert_called_once_with(
            "old",
            "sleeping",
            True,
            "/project",
        )
        self.assertTrue(app.sessions[0]["sleeping"])
        tmux_stub.get_sessions.return_value = []
        tmux_stub.current_project_path.return_value = "/project"

    def test_click_import_icon_imports_selected_session(self):
        app = App()
        session = {
            "name": "work",
            "attached": False,
            "is_current": False,
            "type": "claude",
            "source_session_id": "abc-123",
        }
        app.sessions = [session]
        tmux_stub.import_session_to_agent.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.get_sessions.return_value = [session]
        curses_stub.getmouse = MagicMock(
            return_value=(0, 34, 4, 0, curses_stub.BUTTON1_PRESSED)
        )

        with patch("app.get_command_palette", return_value="import:codex") as palette:
            with patch("app.get_agent_choice_form") as agent_form:
                app._handle_mouse(MagicMock(), 40, 40)

        tmux_stub.import_session_to_agent.assert_called_once_with(session, "codex")
        tmux_stub.switch_session.assert_called_once_with("imported")
        agent_form.assert_not_called()
        actions = palette.call_args.args[2]
        self.assertIn("import:codex", [action["id"] for action in actions])
        self.assertIn("clone", [action["id"] for action in actions])
        tmux_stub.get_sessions.return_value = []

    def test_i_imports_current_session(self):
        app = App()
        session = {
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "source_session_id": "abc-123",
        }
        app.sessions = [session]
        tmux_stub.import_session_to_agent.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.get_sessions.return_value = [session]

        with patch("app.get_command_palette", return_value="import:codex") as palette:
            with patch("app.get_agent_choice_form") as agent_form:
                app._handle_key(MagicMock(), 40, ord("i"))

        tmux_stub.import_session_to_agent.assert_called_once_with(session, "codex")
        tmux_stub.switch_session.assert_called_once_with("imported")
        agent_form.assert_not_called()
        actions = palette.call_args.args[2]
        self.assertIn("import:codex", [action["id"] for action in actions])
        self.assertIn("clone", [action["id"] for action in actions])
        tmux_stub.get_sessions.return_value = []

    def test_i_imports_gemini_session_to_supported_agents(self):
        app = App()
        session = {
            "name": "gemini-work",
            "attached": True,
            "is_current": True,
            "type": "gemini",
        }
        app.sessions = [session]
        tmux_stub.import_session_to_agent.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.get_sessions.return_value = [session]

        with patch("app.get_command_palette", return_value="import:claude") as palette:
            with patch("app.get_agent_choice_form") as agent_form:
                app._handle_key(MagicMock(), 40, ord("i"))

        tmux_stub.import_session_to_agent.assert_called_once_with(session, "claude")
        tmux_stub.switch_session.assert_called_once_with("imported")
        agent_form.assert_not_called()
        actions = palette.call_args.args[2]
        action_ids = [action["id"] for action in actions]
        self.assertIn("import:claude", action_ids)
        self.assertIn("import:codex", action_ids)
        self.assertNotIn("import:gemini", action_ids)
        self.assertIn("clone", action_ids)
        tmux_stub.get_sessions.return_value = []

    def test_import_flow_expands_and_restores_sidebar_width(self):
        app = App()
        stdscr = MagicMock()
        stdscr.getmaxyx.return_value = (40, 120)
        session = {
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "source_session_id": "abc-123",
        }
        app.sessions = [session]
        tmux_stub.expand_current_pane_for_picker.reset_mock()
        tmux_stub.restore_pane_width.reset_mock()
        tmux_stub.expand_current_pane_for_picker.return_value = ("%1", 30, 120)
        tmux_stub.import_session_to_agent.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.get_sessions.return_value = [session]

        with patch("app.get_command_palette", return_value="import:codex") as palette:
            app._import_session_flow(stdscr, 40)

        tmux_stub.expand_current_pane_for_picker.assert_called_once_with(
            max_width=120,
            right_margin=8,
        )
        self.assertEqual(palette.call_args.args[1], 120)
        tmux_stub.restore_pane_width.assert_called_once_with(("%1", 30, 120))
        tmux_stub.expand_current_pane_for_picker.return_value = None
        tmux_stub.get_sessions.return_value = []

    def test_i_can_clone_current_session(self):
        app = App()
        session = {
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
            "source_session_id": "abc-123",
        }
        app.sessions = [session]
        tmux_stub.clone_session_history.reset_mock()
        tmux_stub.import_session_to_agent.reset_mock()
        tmux_stub.switch_session.reset_mock()
        tmux_stub.get_sessions.return_value = [session]

        with patch("app.get_command_palette", return_value="clone"):
            with patch("app.get_session_name", return_value="work-copy"):
                app._handle_key(MagicMock(), 40, ord("i"))

        tmux_stub.import_session_to_agent.assert_not_called()
        tmux_stub.clone_session_history.assert_called_once_with(session, "work-copy")
        tmux_stub.switch_session.assert_called_once_with("cloned")
        tmux_stub.get_sessions.return_value = []

    def test_button_clicked_on_agent_indicator_is_display_only(self):
        """BUTTON1_CLICKED on the status indicator must not toggle agents."""
        app = App()
        app.sessions = [{
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "codex",
        }]
        before = app.selected_agent_idx
        pill_end = 2 + len(f"{ICONS['codex']} CODEX")
        curses_stub.getmouse = MagicMock(
            return_value=(0, pill_end - 1, 2, 0, curses_stub.BUTTON1_CLICKED)
        )
        self._key(app, curses_stub.KEY_MOUSE)
        self.assertEqual(app.selected_agent_idx, before,
                         "BUTTON1_CLICKED on the status indicator should be display-only")

    def test_action_bar_receives_current_session_status(self):
        app = App()
        sessions = [
            {"name": "old", "attached": False, "is_current": False, "type": "claude"},
            {"name": "work", "attached": True, "is_current": True, "type": "devin"},
        ]
        app.sessions = sessions
        tmux_stub.get_sessions.return_value = sessions

        renderer_stub.draw_action_bar.reset_mock()
        stdscr = MagicMock()
        stdscr.getmaxyx.return_value = (40, 30)
        stdscr.getch.return_value = ord("q")
        app.run(stdscr)

        renderer_stub.draw_action_bar.assert_called_with(stdscr, 30, sessions[1], False)
        renderer_stub.draw_header.assert_called_with(
            stdscr,
            30,
            privileged=False,
            project_path="/project",
        )
        tmux_stub.get_sessions.return_value = []

    def test_action_bar_updates_after_tab_switches_agent_type(self):
        app = App()
        sessions = [
            {"name": "claude-one", "attached": True, "is_current": True, "type": "claude"},
            {"name": "codex-two", "attached": False, "is_current": False, "type": "codex"},
        ]

        def get_sessions():
            return [session.copy() for session in sessions]

        def switch_session(name):
            for session in sessions:
                session["is_current"] = session["name"] == name
            return True, ""

        tmux_stub.get_sessions.side_effect = get_sessions
        tmux_stub.switch_session.side_effect = switch_session
        renderer_stub.draw_action_bar.reset_mock()
        stdscr = MagicMock()
        stdscr.getmaxyx.return_value = (40, 30)
        stdscr.getch.side_effect = [ord("\t"), ord("q")]

        app.run(stdscr)

        rendered_statuses = [
            call.args[2] for call in renderer_stub.draw_action_bar.call_args_list
        ]
        self.assertEqual(rendered_statuses[-1]["name"], "codex-two")
        self.assertEqual(rendered_statuses[-1]["type"], "codex")

        tmux_stub.get_sessions.side_effect = None
        tmux_stub.get_sessions.return_value = []
        tmux_stub.switch_session.side_effect = None
        tmux_stub.switch_session.return_value = (True, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
