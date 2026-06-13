import os
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("input", None)
sys.modules.pop("renderer", None)

import input as input_module  # noqa: E402
from config import AGENTS  # noqa: E402

if not hasattr(input_module.curses, "LINES"):
    input_module.curses.LINES = 40
if not hasattr(input_module.curses, "COLS"):
    input_module.curses.COLS = 120
if not hasattr(input_module.curses, "KEY_MOUSE"):
    input_module.curses.KEY_MOUSE = 409
if not hasattr(input_module.curses, "KEY_RESIZE"):
    input_module.curses.KEY_RESIZE = 410
if not hasattr(input_module.curses, "BUTTON4_PRESSED"):
    input_module.curses.BUTTON4_PRESSED = 524288
if not hasattr(input_module.curses, "BUTTON4_RELEASED"):
    input_module.curses.BUTTON4_RELEASED = 262144
if not hasattr(input_module.curses, "BUTTON5_PRESSED"):
    input_module.curses.BUTTON5_PRESSED = 0
if not hasattr(input_module.curses, "BUTTON1_PRESSED"):
    input_module.curses.BUTTON1_PRESSED = 2


class FakeWindow:
    def __init__(self):
        self.adds = []

    def addstr(self, *args):
        self.adds.append(args)

    def move(self, *args):
        pass

    def clrtobot(self):
        pass

    def clrtoeol(self):
        pass

    def attron(self, *args):
        pass

    def attroff(self, *args):
        pass

    def refresh(self):
        pass

    def nodelay(self, *args):
        pass

    def getch(self):
        return 27


class TestResumePickerScrolling(unittest.TestCase):
    def test_scroll_offset_follows_selection_down(self):
        self.assertEqual(
            input_module._scroll_offset_for_selection(
                selected_idx=0,
                scroll_offset=0,
                record_count=20,
                max_rows=5,
            ),
            0,
        )
        self.assertEqual(
            input_module._scroll_offset_for_selection(
                selected_idx=5,
                scroll_offset=0,
                record_count=20,
                max_rows=5,
            ),
            1,
        )
        self.assertEqual(
            input_module._scroll_offset_for_selection(
                selected_idx=19,
                scroll_offset=1,
                record_count=20,
                max_rows=5,
            ),
            15,
        )

    def test_scroll_offset_follows_selection_up(self):
        self.assertEqual(
            input_module._scroll_offset_for_selection(
                selected_idx=6,
                scroll_offset=10,
                record_count=20,
                max_rows=5,
            ),
            6,
        )

    def test_scroll_offset_resets_when_all_records_fit(self):
        self.assertEqual(
            input_module._scroll_offset_for_selection(
                selected_idx=2,
                scroll_offset=10,
                record_count=4,
                max_rows=5,
            ),
            0,
        )


class TestNewSessionForm(unittest.TestCase):
    def test_new_session_form_windows_agents_on_short_panes(self):
        stdscr = FakeWindow()

        with patch.object(input_module.curses, "LINES", 12):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_form(
                        stdscr,
                        40,
                        len(AGENTS) - 1,
                        "work",
                        "name",
                        "",
                    )

        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        self.assertIn(AGENTS[-1]["name"], rendered)
        self.assertNotIn(AGENTS[0]["name"], rendered)

    def test_blank_button_row_click_is_ignored(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_MOUSE, 27])
        button_row = input_module._new_form_layout(0)["buttons"]

        with patch.object(
            input_module.curses,
            "getmouse",
            return_value=(0, 22, button_row, 0, input_module.curses.BUTTON1_PRESSED),
        ):
            with patch.object(input_module.curses, "LINES", 20):
                with patch.object(input_module.curses, "color_pair", lambda n: n):
                    with patch.object(input_module.curses, "curs_set"):
                        result = input_module.get_new_session_form(
                            stdscr,
                            90,
                            0,
                            [],
                        )

        self.assertIsNone(result)
        self.assertEqual(stdscr.getch.call_count, 2)


class TestAgentChoiceForm(unittest.TestCase):
    def test_blank_button_row_click_is_ignored(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_MOUSE, 27])

        with patch.object(
            input_module.curses,
            "getmouse",
            return_value=(0, 22, input_module._R_BUTTONS, 0, input_module.curses.BUTTON1_PRESSED),
        ):
            with patch.object(input_module.curses, "LINES", 20):
                with patch.object(input_module.curses, "color_pair", lambda n: n):
                    with patch.object(input_module.curses, "curs_set"):
                        result = input_module.get_agent_choice_form(
                            stdscr,
                            90,
                            0,
                            " LOAD SESSION ",
                        )

        self.assertIsNone(result)
        self.assertEqual(stdscr.getch.call_count, 2)

    def test_agent_choice_windows_agents_and_buttons_on_short_panes(self):
        stdscr = FakeWindow()
        agents = [agent for agent in AGENTS if agent["id"] != "none"]

        with patch.object(input_module.curses, "LINES", 10):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_agent_choice_form(
                        stdscr,
                        40,
                        " LOAD SESSION ",
                        len(agents) - 1,
                        "confirm",
                        agents,
                    )

        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        rows = [
            call[0]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[0], int)
        ]
        self.assertIn(agents[-1]["name"], rendered)
        self.assertIn("CONFIRM", rendered)
        self.assertIn("CANCEL", rendered)
        self.assertTrue(all(row < 10 for row in rows))


class TestPrivilegedModePage(unittest.TestCase):
    def _draw_page(self, width=80):
        stdscr = FakeWindow()
        with patch.object(input_module.curses, "LINES", 32):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._priv_draw(
                        stdscr,
                        width,
                        enabled=True,
                        agents=["claude"],
                        audit=True,
                        cursor=1,
                        msg="",
                        msg_ok=True,
                        project_path="/repo",
                    )
        return stdscr

    def test_privileged_mode_page_draws_sectioned_layout(self):
        stdscr = self._draw_page()
        rendered = " ".join(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )

        self.assertIn("PRIVILEGED MODE", rendered)
        self.assertIn("ACTIVE", rendered)
        self.assertIn("Status", rendered)
        self.assertIn("Agents", rendered)
        self.assertIn("Claude CLI", rendered)
        self.assertIn("--dangerously-skip-permissions", rendered)
        self.assertIn("Codex CLI", rendered)
        self.assertIn("--yolo", rendered)
        self.assertIn("Gemini CLI", rendered)
        self.assertIn("(no privileged flag available)", rendered)
        self.assertIn("Audit log", rendered)
        self.assertIn(".amux/audit.log", rendered)
        self.assertIn("Config", rendered)
        self.assertIn(".amux/config.json", rendered)
        self.assertIn("SAVE", rendered)
        self.assertIn("CANCEL", rendered)

    def test_privileged_mode_page_truncates_to_panel_width(self):
        width = 36
        stdscr = self._draw_page(width=width)

        for call in stdscr.adds:
            if len(call) < 3 or not isinstance(call[2], str):
                continue
            x = call[1]
            text = call[2]
            self.assertLessEqual(len(text), max(0, width - x))

    def test_privileged_mode_focus_items_match_navigation(self):
        self.assertEqual(input_module._priv_focusable_count(), 7)
        self.assertEqual(input_module._priv_item_at_cursor(0), ("radio", "off"))
        self.assertEqual(input_module._priv_item_at_cursor(2), ("agent", "claude"))
        self.assertEqual(input_module._priv_item_at_cursor(4), ("audit", "audit"))
        self.assertEqual(input_module._priv_item_at_cursor(6), ("action", "cancel"))

    def test_privileged_mode_short_terminal_keeps_content_above_help(self):
        stdscr = FakeWindow()
        cursor = input_module._priv_focus_index("action", "save")
        self.assertIsNotNone(cursor)
        cursor = int(cursor)

        with patch.object(input_module.curses, "LINES", 18):
            scroll_offset = input_module._priv_scroll_offset_for_cursor(cursor, 0, "Saved.")
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._priv_draw(
                        stdscr,
                        80,
                        enabled=True,
                        agents=["claude"],
                        audit=True,
                        cursor=cursor,
                        msg="Saved.",
                        msg_ok=True,
                        project_path="/repo",
                        scroll_offset=scroll_offset,
                    )

        help_row = 17
        help_texts = [
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == help_row and isinstance(call[2], str)
        ]
        self.assertTrue(any("navigate" in text for text in help_texts))
        self.assertFalse(any("SAVE" in text or "Saved." in text for text in help_texts))
        self.assertTrue(any(
            len(call) >= 3 and call[0] < help_row and call[2] == " SAVE "
            for call in stdscr.adds
        ))
        self.assertTrue(any(
            len(call) >= 3 and call[0] < help_row and call[2] == "Saved."
            for call in stdscr.adds
        ))

    def test_privileged_mode_scrolls_focused_action_into_view(self):
        cursor = input_module._priv_focus_index("action", "save")
        self.assertIsNotNone(cursor)
        cursor = int(cursor)

        with patch.object(input_module.curses, "LINES", 18):
            scroll_offset = input_module._priv_scroll_offset_for_cursor(cursor, 0, "")

        self.assertGreater(scroll_offset, 0)

    def test_general_settings_page_draws_all_sections(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=27)

        with tempfile.TemporaryDirectory() as project:
            with patch.object(input_module.curses, "LINES", 40):
                with patch.object(input_module.curses, "color_pair", lambda n: n):
                    with patch.object(input_module.curses, "curs_set"):
                        with patch("settings.available_models", return_value=[]):
                            result = input_module.get_privileged_mode_page(
                                stdscr,
                                100,
                                project,
                            )

        rendered = " ".join(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        self.assertFalse(result)
        self.assertIn("SETTINGS", rendered)
        self.assertIn("MODEL SELECTION", rendered)
        self.assertIn("PRIVILEGED MODE", rendered)
        self.assertIn("BEHAVIOR", rendered)
        self.assertIn("claude", rendered)
        self.assertIn("default agent", rendered)
        self.assertIn(".amux/config.json", rendered)
        self.assertIn("SAVE", rendered)

    def test_general_settings_page_saves_model_selection(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord(" "), ord("S"), 27])

        with tempfile.TemporaryDirectory() as project:
            with patch.object(input_module.curses, "LINES", 40):
                with patch.object(input_module.curses, "color_pair", lambda n: n):
                    with patch.object(input_module.curses, "curs_set"):
                        with patch(
                            "settings.available_models",
                            side_effect=lambda agent_id, _project: (
                                ["claude-opus-4-8", "claude-sonnet-4-6"]
                                if agent_id == "claude"
                                else []
                            ),
                        ):
                            result = input_module.get_privileged_mode_page(
                                stdscr,
                                100,
                                project,
                            )
            config = Path(project) / ".amux" / "config.json"
            saved = json.loads(config.read_text(encoding="utf-8"))

        self.assertTrue(result)
        self.assertEqual(saved["models"]["claude"], "claude-opus-4-8")


class TestResumePickerRows(unittest.TestCase):
    def test_row_shows_only_name_when_name_exists(self):
        stdscr = FakeWindow()
        records = [{
            "name": "example_c1",
            "title": "example_c1",
            "description": "first prompt summary",
            "created_label": "2026-06-10 09:30",
            "updated_label": "2026-06-12 14:00",
        }]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_resume_picker(
                        stdscr, 90, AGENTS[0], records, "", 0, 0, 0
                    )

        row_text = next(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._SESSION_LIST_ROW and call[1] == 3
        )
        self.assertEqual(row_text, "example_c1")
        self.assertNotIn("first prompt summary", row_text)
        self.assertNotIn("2026-06-12", row_text)

    def test_row_shows_date_on_its_own_line(self):
        stdscr = FakeWindow()
        records = [{
            "name": "example_c1",
            "title": "example_c1",
            "description": "first prompt summary",
            "created_label": "2026-06-10 09:30",
            "updated_label": "2026-06-12 14:00",
        }]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_resume_picker(
                        stdscr, 90, AGENTS[0], records, "", 0, 0, 0
                    )

        date_text = next(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._SESSION_LIST_ROW + 1 and call[1] == 5
        )
        self.assertEqual(
            date_text,
            "Created 2026-06-10 09:30  Updated 2026-06-12 14:00",
        )

    def test_row_uses_summary_without_duplicate_when_name_is_missing(self):
        stdscr = FakeWindow()
        records = [{
            "name": "",
            "title": "first prompt summary",
            "description": "",
            "updated_label": "2026-06-12 14:00",
        }]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_resume_picker(
                        stdscr, 90, AGENTS[0], records, "", 0, 0, 0
                    )

        row_text = next(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._SESSION_LIST_ROW and call[1] == 3
        )
        self.assertEqual(row_text.count("first prompt summary"), 1)

    def test_row_shows_preview_line(self):
        stdscr = FakeWindow()
        records = [{
            "name": "example_c1",
            "title": "example_c1",
            "description": "first prompt summary",
            "search_text": "extra searchable context",
            "updated_label": "2026-06-12 14:00",
        }]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_resume_picker(
                        stdscr, 90, AGENTS[0], records, "", 0, 0, 0
                    )

        preview = next(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._SESSION_LIST_ROW + 2 and call[1] == 5
        )
        self.assertEqual(preview, "first prompt summary")

    def test_search_query_scrolls_horizontally_with_cursor(self):
        stdscr = FakeWindow()
        record = {"name": "work", "title": "work"}

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_resume_picker(
                        stdscr,
                        24,
                        AGENTS[0],
                        [record],
                        "abcdefghijklmnopqrstuvwxyz",
                        0,
                        0,
                        26,
                    )

        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._R_ALABEL
        )
        self.assertIn("opqrstuvwxyz", rendered)
        self.assertNotIn("abcdef", rendered)


class TestResumePickerSearch(unittest.TestCase):
    def test_search_matches_name_content_and_fuzzy_terms(self):
        records = [{
            "name": "example_c1",
            "title": "Example Planning",
            "description": "tmux sidebar",
            "id": "abc-123",
            "updated_label": "2026-06-12 14:00",
            "updated_date": "2026-06-12",
            "search_text": "Investigate resizing the session sidebar picker",
        }]

        self.assertEqual(input_module._filtered_records(records, "example"), records)
        self.assertEqual(input_module._filtered_records(records, "resizing"), records)
        self.assertEqual(input_module._filtered_records(records, "rszng"), records)

    def test_search_supports_date_filters(self):
        records = [
            {
                "title": "old",
                "updated_label": "2026-06-01 10:00",
                "updated_date": "2026-06-01",
            },
            {
                "title": "new",
                "updated_label": "2026-06-12 10:00",
                "updated_date": "2026-06-12",
            },
        ]

        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "date:2026-06-12")],
            ["new"],
        )
        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "after:2026-06-10")],
            ["new"],
        )
        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "before:2026-06-10")],
            ["old"],
        )

    def test_search_supports_manual_day_windows(self):
        today = input_module._dt.date.today()
        records = [
            {
                "title": "older auth work",
                "updated_date": (today - input_module._dt.timedelta(days=10)).isoformat(),
            },
            {
                "title": "recent auth work",
                "updated_date": (today - input_module._dt.timedelta(days=2)).isoformat(),
            },
            {
                "title": "recent billing work",
                "updated_date": today.isoformat(),
            },
        ]

        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "days:3")],
            ["recent auth work", "recent billing work"],
        )
        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "last:3d auth")],
            ["recent auth work"],
        )
        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "within:11 auth")],
            ["older auth work", "recent auth work"],
        )

    def test_explicit_date_filter_limits_records(self):
        today = input_module._dt.date.today()
        old_day = today - input_module._dt.timedelta(days=14)
        records = [
            {"title": "old", "updated_date": old_day.isoformat()},
            {"title": "today", "updated_date": today.isoformat()},
        ]

        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "", "today")],
            ["today"],
        )
        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "", "7d")],
            ["today"],
        )
        self.assertEqual(
            [record["title"] for record in input_module._filtered_records(records, "", "30d")],
            ["old", "today"],
        )

    def test_search_uses_rapidfuzz_score_when_available(self):
        calls = []

        class FakeRapidFuzz:
            @staticmethod
            def WRatio(term, haystack, processor=None):
                calls.append(("WRatio", term, haystack, processor))
                return 92 if "tmux" in haystack else 20

            @staticmethod
            def partial_ratio(term, haystack, processor=None):
                calls.append(("partial_ratio", term, haystack, processor))
                return 30

        records = [
            {"title": "unrelated"},
            {"title": "tmux sidebar session"},
        ]

        with patch.object(input_module, "_rapidfuzz", FakeRapidFuzz):
            result = input_module._filtered_records(records, "sidebaar")

        self.assertEqual(result, [records[1]])
        self.assertTrue(any(call[0] == "WRatio" for call in calls))

    def test_text_search_orders_by_fuzzy_score(self):
        class FakeRapidFuzz:
            @staticmethod
            def WRatio(term, haystack, processor=None):
                if "best" in haystack:
                    return 95
                if "okay" in haystack:
                    return 75
                return 10

            @staticmethod
            def partial_ratio(term, haystack, processor=None):
                return 0

        records = [
            {"title": "okay match"},
            {"title": "best match"},
        ]

        with patch.object(input_module, "_rapidfuzz", FakeRapidFuzz):
            result = input_module._filtered_records(records, "matchx")

        self.assertEqual(result, [records[1], records[0]])

    def test_uppercase_c_returns_clone_action_when_query_is_empty(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=ord("C"))
        record = {"id": "abc-123", "title": "old work"}

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", [record]
                    )

        self.assertEqual(result["_amux_action"], input_module.CLONE)
        self.assertEqual(result["record"], record)

    def test_ctrl_d_filters_picker_by_date(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[4, 10])
        today = input_module._dt.date.today()
        records = [
            {"id": "old", "title": "old work", "updated_date": "2026-01-01"},
            {"id": "today", "title": "today work", "updated_date": today.isoformat()},
        ]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", records
                    )

        self.assertEqual(result["id"], "today")

    def test_escape_goes_back_even_after_date_filter_changes(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[4, 27, 27])
        record = {
            "id": "today",
            "title": "today work",
            "updated_date": input_module._dt.date.today().isoformat(),
        }

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", [record]
                    )

        self.assertEqual(result, input_module.BACK)

    def test_ctrl_f_returns_clone_action_when_query_is_not_empty(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("o"), 6])
        record = {"id": "abc-123", "title": "old work"}

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", [record]
                    )

        self.assertEqual(result["_amux_action"], input_module.CLONE)
        self.assertEqual(result["record"], record)

    def test_escape_clears_search_before_backing_out(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("x"), 27, 27])
        record = {"id": "abc-123", "title": "old work"}

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", [record]
                    )

        self.assertEqual(result, input_module.BACK)
        search_prompts = [
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._R_ALABEL
        ]
        self.assertTrue(any("days:N" in prompt for prompt in search_prompts))

    def test_search_cursor_editing_and_delete_word(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[
            ord("o"), ord("l"), ord("d"), ord(" "),
            ord("w"), ord("r"), ord("k"),
            input_module.curses.KEY_LEFT,
            ord("o"),
            23,
            18,
        ])
        record = {"id": "abc-123", "title": "old work"}

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", [record]
                    )

        self.assertEqual(result, record)

    def test_plain_b_filters_records_instead_of_going_back(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("b"), 10])
        records = [
            {"id": "bug", "title": "bug fix"},
            {"id": "auth", "title": "auth work"},
        ]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", records
                    )

        self.assertEqual(result["id"], "bug")

    def test_enter_on_no_match_resume_picker_stays_open(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("z"), 10, 27, 27])
        record = {"id": "abc-123", "title": "old work"}

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr, 90, "claude", [record]
                    )

        self.assertEqual(result, input_module.BACK)
        self.assertEqual(stdscr.getch.call_count, 4)

    def test_resume_picker_redraws_after_resize(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_RESIZE, 27])
        stdscr.getmaxyx = MagicMock(return_value=(20, 60))
        stdscr.clear = MagicMock()
        stdscr.redrawwin = MagicMock()
        record = {"id": "abc-123", "title": "old work"}

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_resumable_session_picker(
                        stdscr,
                        90,
                        "claude",
                        [record],
                    )

        self.assertEqual(result, input_module.BACK)
        stdscr.clear.assert_called()
        stdscr.redrawwin.assert_called()


class TestCommandPalette(unittest.TestCase):
    def test_command_palette_filters_and_returns_selected_action(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("r"), ord("e"), 10])
        actions = [
            {"id": "new", "label": "New session", "shortcut": "n"},
            {"id": "rename", "label": "Rename current session", "shortcut": "r"},
        ]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(stdscr, 90, actions)

        self.assertEqual(result, "rename")

    def test_command_palette_digit_shortcut_runs_action(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=ord("1"))
        actions = [
            {"id": "import:claude", "label": "Import to Claude CLI", "shortcut": "1"},
            {"id": "clone", "label": "Clone in Gemini CLI", "shortcut": "c"},
        ]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(stdscr, 90, actions)

        self.assertEqual(result, "import:claude")

    def test_command_palette_escape_returns_none(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=27)

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(
                        stdscr,
                        90,
                        [{"id": "new", "label": "New session", "shortcut": "n"}],
                    )

        self.assertIsNone(result)

    def test_command_palette_escape_clears_panel(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=27)
        stdscr.clrtobot = MagicMock()

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(
                        stdscr,
                        90,
                        [{"id": "new", "label": "New session", "shortcut": "n"}],
                    )

        self.assertIsNone(result)
        stdscr.clrtobot.assert_called()

    def test_command_palette_redraws_after_resize(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_RESIZE, 27])
        stdscr.getmaxyx = MagicMock(return_value=(20, 60))
        stdscr.clear = MagicMock()
        stdscr.redrawwin = MagicMock()

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(
                        stdscr,
                        90,
                        [{"id": "new", "label": "New session", "shortcut": "n"}],
                    )

        self.assertIsNone(result)
        stdscr.clear.assert_called()
        stdscr.redrawwin.assert_called()

    def test_command_palette_scrolls_to_lower_commands(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[
            input_module.curses.KEY_DOWN,
            input_module.curses.KEY_DOWN,
            input_module.curses.KEY_DOWN,
            input_module.curses.KEY_DOWN,
            10,
        ])
        actions = [
            {"id": f"cmd-{index}", "label": f"Command {index}", "shortcut": str(index)}
            for index in range(5)
        ]

        with patch.object(input_module.curses, "LINES", 12):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(stdscr, 90, actions)

        self.assertEqual(result, "cmd-4")

    def test_command_palette_mouse_wheel_scrolls_to_lower_commands(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_MOUSE, 10])
        actions = [
            {"id": f"cmd-{index}", "label": f"Command {index}", "shortcut": str(index)}
            for index in range(8)
        ]

        with patch.object(
            input_module.curses,
            "getmouse",
            return_value=(0, 1, input_module._SESSION_LIST_ROW, 0, input_module.curses.BUTTON4_RELEASED),
        ):
            with patch.object(input_module.curses, "LINES", 12):
                with patch.object(input_module.curses, "color_pair", lambda n: n):
                    with patch.object(input_module.curses, "curs_set"):
                        result = input_module.get_command_palette(stdscr, 90, actions)

        self.assertEqual(result, "cmd-3")

    def test_command_palette_draws_scrolled_window(self):
        stdscr = FakeWindow()
        actions = [
            {"id": f"cmd-{index}", "label": f"Command {index}", "shortcut": str(index)}
            for index in range(5)
        ]

        with patch.object(input_module.curses, "LINES", 12):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_command_palette(
                        stdscr, 90, actions, "", 4, 0, scroll_offset=2
                    )

        rendered_rows = [
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] >= input_module._SESSION_LIST_ROW
        ]
        self.assertTrue(any("Command 4" in row for row in rendered_rows))
        self.assertFalse(any("Command 0" in row for row in rendered_rows))

    def test_command_palette_wide_rows_keep_description_visible(self):
        stdscr = FakeWindow()
        actions = [{
            "id": "open-path",
            "label": "Open path shell",
            "shortcut": "",
            "description": "open a shell at the current session path",
        }]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_command_palette(
                        stdscr, 120, actions, "", 0, 0
                    )

        row_text = next(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._SESSION_LIST_ROW and call[1] == 1
        )
        self.assertIn("Open path shell", row_text)
        self.assertIn("open a shell at the current session path", row_text)

    def test_command_palette_query_scrolls_horizontally_with_cursor(self):
        stdscr = FakeWindow()
        actions = [{"id": "new", "label": "New session", "shortcut": "n"}]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_command_palette(
                        stdscr,
                        24,
                        actions,
                        "abcdefghijklmnopqrstuvwxyz",
                        0,
                        26,
                    )

        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and call[0] == input_module._R_ALABEL
        )
        self.assertIn("pqrstuvwxyz", rendered)
        self.assertNotIn("abcdef", rendered)

    def test_plain_b_filters_actions_instead_of_closing(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("b"), 10])
        actions = [
            {"id": "build", "label": "Build project", "shortcut": ""},
            {"id": "rename", "label": "Rename current session", "shortcut": "r"},
        ]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(stdscr, 90, actions)

        self.assertEqual(result, "build")

    def test_enter_on_no_match_command_palette_stays_open(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("z"), 10, 27])
        actions = [{"id": "build", "label": "Build project", "shortcut": ""}]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_command_palette(stdscr, 90, actions)

        self.assertIsNone(result)
        self.assertEqual(stdscr.getch.call_count, 3)


class TestKeyboardHelp(unittest.TestCase):
    def test_keyboard_help_draws_compact_rows_at_narrow_width(self):
        stdscr = FakeWindow()
        actions = [
            {"id": "new", "label": "New session", "shortcut": "n"},
            {"id": "refresh", "label": "Refresh sessions", "shortcut": "Ctrl-R"},
        ]

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module._draw_keyboard_help(stdscr, 24, actions)

        rows = [
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] >= input_module._R_AGENTS + 1 and call[1] == 1
        ]
        self.assertIn("n New session", rows)
        self.assertTrue(any(row.startswith("Ctrl-R Refresh") for row in rows))
        self.assertTrue(all(len(row) <= 21 for row in rows))

    def test_keyboard_help_closes_on_any_key_and_clears_panel(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=ord("x"))
        stdscr.nodelay = MagicMock()
        stdscr.clrtobot = MagicMock()

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    input_module.get_keyboard_help(
                        stdscr,
                        40,
                        [{"id": "new", "label": "New session", "shortcut": "n"}],
                    )

        stdscr.getch.assert_called_once()
        self.assertEqual(stdscr.nodelay.call_args_list[0].args, (False,))
        self.assertEqual(stdscr.nodelay.call_args_list[-1].args, (True,))
        stdscr.clrtobot.assert_called()


class TestAgentFilterPanel(unittest.TestCase):
    def test_agent_filter_panel_toggles_selected_agent(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_DOWN, ord(" "), 10])

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_agent_filter_panel(
                        stdscr,
                        90,
                        {"claude", "codex"},
                    )

        self.assertEqual(result, {"claude"})

    def test_agent_filter_panel_clear_returns_all_marker(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("c"), 10])

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_agent_filter_panel(
                        stdscr,
                        90,
                        {"claude"},
                    )

        self.assertEqual(result, set())

    def test_agent_filter_panel_back_cancels(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=ord("b"))

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_agent_filter_panel(stdscr, 90, {"claude"})

        self.assertIsNone(result)

    def test_agent_filter_panel_can_select_tags(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(
            side_effect=[
                *([input_module.curses.KEY_DOWN] * len(AGENTS)),
                ord(" "),
                10,
            ]
        )

        with patch.object(input_module.curses, "LINES", 24):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_agent_filter_panel(
                        stdscr,
                        90,
                        set(),
                        ["backend", "ui"],
                        set(),
                    )

        self.assertEqual(result, {"agents": set(), "tags": {"backend"}})

    def test_agent_filter_panel_scrolls_many_tags_to_focused_tag(self):
        stdscr = FakeWindow()
        tags = [f"tag-{index:02d}" for index in range(12)]
        stdscr.getch = MagicMock(
            side_effect=[
                *([input_module.curses.KEY_DOWN] * (len(AGENTS) + 8)),
                ord(" "),
                10,
            ]
        )

        with patch.object(input_module.curses, "LINES", 18):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_agent_filter_panel(
                        stdscr,
                        90,
                        set(),
                        tags,
                        set(),
                    )

        self.assertEqual(result, {"agents": set(), "tags": {"tag-08"}})

    def test_blank_button_row_click_does_not_clear_filters(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_MOUSE, 10])
        button_row = input_module._filter_button_row(AGENTS, [])

        with patch.object(
            input_module.curses,
            "getmouse",
            return_value=(0, 30, button_row, 0, input_module.curses.BUTTON1_PRESSED),
        ):
            with patch.object(input_module.curses, "LINES", 20):
                with patch.object(input_module.curses, "color_pair", lambda n: n):
                    with patch.object(input_module.curses, "curs_set"):
                        result = input_module.get_agent_filter_panel(
                            stdscr,
                            90,
                            {"claude"},
                        )

        self.assertEqual(result, {"claude"})


class TestTextInput(unittest.TestCase):
    def test_text_input_accepts_edits_and_enter(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[ord("x"), ord("y"), input_module.curses.KEY_LEFT, ord("z"), 10])

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_text_input(stdscr, " NOTE: ", 90)

        self.assertEqual(result, "xzy")

    def test_text_input_escape_returns_none(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(return_value=27)

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_text_input(stdscr, " NOTE: ", 90)

        self.assertIsNone(result)

    def test_text_input_scrolls_horizontally_with_cursor(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[10])

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_text_input(
                        stdscr,
                        " NOTE: ",
                        16,
                        initial="abcdefghijklmnopqrstuvwxyz",
                    )

        self.assertEqual(result, "abcdefghijklmnopqrstuvwxyz")
        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        self.assertIn("stuvwxyz", rendered)
        self.assertNotIn("abcdefghi", rendered)

    def test_session_name_reprompts_after_duplicate(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[
            ord("w"), ord("o"), ord("r"), ord("k"), 10,
            ord("c"), ord("o"), ord("p"), ord("y"), 10,
        ])

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                with patch.object(input_module.curses, "curs_set"):
                    result = input_module.get_session_name(
                        stdscr,
                        " RENAME: ",
                        40,
                        [{"name": "work"}],
                    )

        self.assertEqual(result, "copy")
        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        self.assertIn("ALREADY EXISTS", rendered)


class TestConfirmAction(unittest.TestCase):
    def test_confirm_action_redraws_after_resize(self):
        stdscr = FakeWindow()
        stdscr.getch = MagicMock(side_effect=[input_module.curses.KEY_RESIZE, ord("n")])
        stdscr.getmaxyx = MagicMock(return_value=(20, 50))
        stdscr.clear = MagicMock()
        stdscr.redrawwin = MagicMock()
        stdscr.refresh = MagicMock()

        with patch.object(input_module.curses, "LINES", 20):
            with patch.object(input_module.curses, "color_pair", lambda n: n):
                result = input_module.confirm_action(stdscr, "KILL work?", 90)

        self.assertFalse(result)
        self.assertGreaterEqual(stdscr.refresh.call_count, 2)
        stdscr.clear.assert_called()
        stdscr.redrawwin.assert_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
