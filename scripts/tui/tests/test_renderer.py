import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("renderer", None)

import renderer  # noqa: E402
import groups as group_model  # noqa: E402


class FakeWindow:
    def __init__(self):
        self.adds = []
        self.events = []
        self.raise_on_addstr = False

    def addstr(self, *args):
        if self.raise_on_addstr:
            raise renderer.curses.error("boom")
        self.adds.append(args)
        self.events.append(("addstr", args))

    def attron(self, *args):
        self.events.append(("attron", args))

    def attroff(self, *args):
        self.events.append(("attroff", args))


class TestSessionRows(unittest.TestCase):
    def _session(self, **overrides):
        session = {
            "name": "work",
            "attached": False,
            "is_current": False,
            "type": "claude",
        }
        session.update(overrides)
        return session

    def _line_text(self, stdscr, y):
        return " ".join(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and call[0] == y and isinstance(call[2], str)
        )

    def test_action_bar_omits_new_and_load_buttons(self):
        stdscr = FakeWindow()
        session = {
            "name": "work",
            "attached": True,
            "is_current": True,
            "type": "claude",
        }

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_action_bar(stdscr, 80, session)

        rendered = " ".join(
            call[2] for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        self.assertNotIn("+ NEW", rendered)
        self.assertNotIn("LOAD", rendered)
        self.assertIn("FILTER", rendered)

    def test_action_bar_clears_row_before_shorter_status(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_action_bar(
                stdscr,
                40,
                {"name": "one", "attached": True, "is_current": True, "type": "claude"},
            )
            renderer.draw_action_bar(
                stdscr,
                40,
                {"name": "two", "attached": True, "is_current": True, "type": "codex"},
            )

        row_clears = [
            call for call in stdscr.adds
            if len(call) >= 3 and call[0] == 2 and call[1] == 0 and call[2] == " " * 40
        ]
        self.assertEqual(len(row_clears), 2)
        codex_index = next(
            index for index, call in enumerate(stdscr.adds)
            if len(call) >= 3 and call[0] == 2 and call[1] == 0 and "CODEX" in call[2]
        )
        self.assertEqual(stdscr.adds[codex_index - 1], (2, 0, " " * 40))

    def test_header_and_divider_ignore_narrow_curses_errors(self):
        stdscr = FakeWindow()
        stdscr.raise_on_addstr = True

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_header(stdscr, 1)
            renderer.draw_divider(stdscr, 3, 1, renderer.row_action_legend())

        self.assertTrue(stdscr.events)

    def test_header_shows_project_name(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_header(stdscr, 80, project_path="/Users/me/amux")

        rendered = self._line_text(stdscr, 0)
        self.assertIn("AMUX SESSIONS: amux", rendered)
        self.assertNotIn("/Users/me", rendered)

    def test_privileged_header_keeps_project_name(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_header(stdscr, 80, privileged=True, project_path="/repo")

        self.assertIn("AMUX ⚡: repo", self._line_text(stdscr, 0))

    def test_header_truncates_long_project_name_with_ellipsis(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_header(
                stdscr,
                18,
                project_path="/Users/me/very-long-project-name",
            )

        rendered = self._line_text(stdscr, 0)
        self.assertIn("AMUX SESSIONS: v…", rendered)
        self.assertNotIn("very-long-project-name", rendered)

    def test_draw_pill_clears_attrs_when_addstr_fails(self):
        stdscr = FakeWindow()
        stdscr.raise_on_addstr = True

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_pill(stdscr, 0, 0, "OK", 1, bold=True)

        events = [event[0] for event in stdscr.events]
        self.assertIn("attron", events)
        self.assertIn("attroff", events)

    def test_divider_draws_action_legend_when_space_allows(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_divider(stdscr, 3, 80, renderer.row_action_legend())

        rendered = self._line_text(stdscr, 3)
        self.assertIn("retry", rendered)
        self.assertIn("switch", rendered)
        self.assertIn("kill", rendered)

    def test_plain_session_row_is_single_line(self):
        stdscr = FakeWindow()
        session = self._session()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        self.assertEqual(renderer.session_row_height(session), 1)
        self.assertIn("work", self._line_text(stdscr, 0))
        self.assertEqual(
            [],
            [
                call for call in stdscr.adds
                if len(call) >= 3 and call[0] > 0
            ],
        )

    def test_session_row_renders_name_and_tags_on_separate_lines(self):
        stdscr = FakeWindow()
        session = self._session(
            favorite=True,
            sleeping=True,
            tags=["bug", "backend"],
            note="review crash",
        )

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        first_line = self._line_text(stdscr, 0)
        second_line = self._line_text(stdscr, 1)
        third_line = self._line_text(stdscr, 2)
        self.assertIn("work", first_line)
        self.assertNotIn("#bug", first_line)
        self.assertIn("#bug", second_line)
        self.assertNotIn("#backend", second_line)
        self.assertIn("#backend", third_line)
        self.assertIn("*", third_line)
        self.assertIn("sleep", third_line)
        self.assertIn("review crash", third_line)
        self.assertIn(renderer.ICONS["import"], first_line)

    def test_session_row_handles_unknown_agent_type(self):
        stdscr = FakeWindow()
        session = self._session(type="custom")

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        self.assertIn(renderer.ICONS["ai"], self._line_text(stdscr, 0))
        self.assertIn("work", self._line_text(stdscr, 0))

    def test_session_row_clears_status_dot_attrs_when_addstr_fails(self):
        stdscr = FakeWindow()
        stdscr.raise_on_addstr = True

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, self._session(), 100)

        self.assertIn(("attron", (renderer.COLOR_DIM,)), stdscr.events)
        self.assertIn(("attroff", (renderer.COLOR_DIM,)), stdscr.events)

    def test_sleeping_row_dims_name_and_keeps_agent_color(self):
        stdscr = FakeWindow()
        session = self._session(sleeping=True)

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        name_call = next(
            call for call in stdscr.adds
            if len(call) >= 4 and call[0] == 0 and call[1] == 7
        )
        self.assertEqual(name_call[3], renderer.COLOR_DIM)

        badge_index = next(
            index for index, event in enumerate(stdscr.events)
            if event[0] == "addstr" and event[1][0:3] == (0, 3, " ✦ ")
        )
        self.assertEqual(
            stdscr.events[badge_index - 1],
            ("attron", (renderer.COLOR_AI_CLAUDE,)),
        )

    def test_stale_row_uses_distinct_dot_unless_sleeping(self):
        stale = FakeWindow()
        sleeping = FakeWindow()
        stale_session = self._session(activity_state="stale")
        sleeping_stale_session = self._session(
            activity_state="stale",
            sleeping=True,
        )

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stale, 0, stale_session, 100)
            renderer._draw_session_row(sleeping, 0, sleeping_stale_session, 100)

        self.assertEqual(renderer.session_row_height(stale_session), 2)
        self.assertNotIn("stale", self._line_text(sleeping, 1))

        stale_dot_index = next(
            index for index, event in enumerate(stale.events)
            if event[0] == "addstr" and event[1][0:2] == (0, 1)
        )
        self.assertEqual(stale.events[stale_dot_index][1][2], renderer.ICONS["ai"])
        self.assertEqual(
            stale.events[stale_dot_index - 1],
            ("attron", (renderer.COLOR_DANGER,)),
        )

        sleeping_dot_index = next(
            index for index, event in enumerate(sleeping.events)
            if event[0] == "addstr" and event[1][0:2] == (0, 1)
        )
        self.assertEqual(
            sleeping.events[sleeping_dot_index][1][2],
            renderer.ICONS["idle"],
        )
        self.assertEqual(
            sleeping.events[sleeping_dot_index - 1],
            ("attron", (renderer.COLOR_DIM,)),
        )

    def test_sleeping_current_row_does_not_apply_current_highlight(self):
        stdscr = FakeWindow()
        session = self._session(is_current=True, sleeping=True)

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        self.assertNotIn(("attron", (renderer.COLOR_HL,)), stdscr.events)

    def test_highlighted_sleeping_row_still_shows_cursor(self):
        stdscr = FakeWindow()
        session = self._session(is_current=True, sleeping=True)

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 40, highlight=True)

        self.assertIn(("attron", (renderer.COLOR_HL,)), stdscr.events)

    def test_draw_sessions_shows_empty_state(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_sessions(
                stdscr,
                [],
                width=40,
                height=12,
                empty_label="No sessions match filters",
            )

        self.assertIn("No sessions match filters", self._line_text(stdscr, 4))

    def test_draw_error_uses_success_color_for_info(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_error(stdscr, "Saved", 10, 80, "info")

        self.assertEqual(
            stdscr.events[0],
            ("attron", (renderer.COLOR_SUCCESS | renderer.curses.A_BOLD,)),
        )

    def test_session_index_maps_single_line_count_rows(self):
        self.assertEqual(renderer.session_index_at_row(4, 3), 0)
        self.assertEqual(renderer.session_index_at_row(5, 3), 1)
        self.assertEqual(renderer.session_index_at_row(6, 3), 2)
        self.assertTrue(renderer.session_row_is_action_line(4))
        self.assertTrue(renderer.session_row_is_action_line(5))

    def test_action_icons_hide_before_overlapping_name(self):
        self.assertIsNotNone(renderer.session_row_action_bounds(21)["retry"])
        self.assertIsNotNone(renderer.session_row_action_bounds(18)["import"])
        self.assertIsNotNone(renderer.session_row_action_bounds(18)["kill"])
        self.assertIsNone(renderer.session_row_action_bounds(18)["retry"])
        self.assertIsNone(renderer.session_row_action_bounds(17)["import"])
        self.assertIsNotNone(renderer.session_row_action_bounds(17)["kill"])
        self.assertIsNone(renderer.session_row_action_bounds(14)["import"])
        self.assertIsNone(renderer.session_row_action_bounds(14)["kill"])

        stdscr = FakeWindow()
        session = self._session(name="very-long-session-name")

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 17)

        first_line = self._line_text(stdscr, 0)
        self.assertNotIn(renderer.ICONS["import"], first_line)
        self.assertIn(renderer.ICONS["kill"], first_line)

        name_call = next(
            call for call in stdscr.adds
            if len(call) >= 4 and call[0] == 0 and call[1] == 7
        )
        kill_call = next(
            call for call in stdscr.adds
            if len(call) >= 3 and call[2] == renderer.ICONS["kill"]
        )
        self.assertLess(name_call[1] + len(name_call[2]), kill_call[1])

    def test_auto_retry_icon_shows_for_enabled_claude_sessions(self):
        stdscr = FakeWindow()
        session = self._session(auto_retry=True)

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        self.assertIn(renderer.ICONS["auto_retry"], self._line_text(stdscr, 0))

    def test_auto_retry_button_shows_for_claude_sessions(self):
        stdscr = FakeWindow()
        session = self._session(auto_retry=False)

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        self.assertIn(renderer.ICONS["auto_retry"], self._line_text(stdscr, 0))

    def test_auto_retry_button_shows_for_shell_retry_agents_in_yellow(self):
        for agent_id in ("codex", "devin", "gemini"):
            with self.subTest(agent_id=agent_id):
                stdscr = FakeWindow()
                session = self._session(type=agent_id, auto_retry=False)

                with patch.object(renderer.curses, "color_pair", lambda n: n):
                    renderer._draw_session_row(stdscr, 0, session, 100)

                self.assertIn(renderer.ICONS["auto_retry"], self._line_text(stdscr, 0))
                retry_index = next(
                    index for index, event in enumerate(stdscr.events)
                    if event[0] == "addstr" and event[1][2] == renderer.ICONS["auto_retry"]
                )
                self.assertEqual(
                    stdscr.events[retry_index - 1],
                    ("attron", (renderer.COLOR_WARNING,)),
                )

    def test_session_row_wraps_multiple_tags_up_to_limit(self):
        stdscr = FakeWindow()
        session = self._session(
            tags=[f"tag{i}" for i in range(1, 12)],
        )

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        rows = {
            call[0]: call[2]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str) and call[1] == 3
        }
        self.assertEqual(renderer.session_row_height(session), 4)
        self.assertIn("#tag1", rows[1])
        self.assertIn("#tag2", rows[2])
        self.assertIn("#tag3 +8", rows[3])

    def test_session_row_does_not_repeat_name_as_note_or_branch(self):
        stdscr = FakeWindow()
        session = self._session(
            name="same-name",
            note="same-name",
            git_branch="same-name",
            tags=["same-name"],
        )

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer._draw_session_row(stdscr, 0, session, 100)

        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        self.assertEqual(renderer.session_row_height(session), 1)
        self.assertEqual(rendered.count("same-name"), 1)

    def test_session_index_maps_dynamic_tag_rows(self):
        sessions = [
            {"tags": ["one"]},
            {"tags": ["a", "b", "c", "d"]},
        ]

        self.assertEqual(renderer.session_index_at_row(4, sessions), 0)
        self.assertEqual(renderer.session_index_at_row(5, sessions), 0)
        self.assertEqual(renderer.session_index_at_row(6, sessions), 1)
        self.assertEqual(renderer.session_index_at_row(8, sessions), 1)
        self.assertTrue(renderer.session_row_is_action_line(6, sessions))
        self.assertFalse(renderer.session_row_is_action_line(7, sessions))

    def test_visible_session_indices_respect_scroll_offset(self):
        sessions = [self._session(name=f"s{index}") for index in range(6)]

        self.assertEqual(
            renderer.visible_session_indices(sessions, scroll_offset=2, height=8),
            [(2, 4), (3, 5), (4, 6)],
        )
        self.assertEqual(renderer.session_index_at_row(4, sessions, 2), 2)
        self.assertEqual(renderer.session_index_at_row(6, sessions, 2), 4)

    def test_draw_sessions_shows_main_row_when_details_do_not_fit(self):
        stdscr = FakeWindow()
        sessions = [
            self._session(
                name="tagged",
                tags=["one", "two", "three", "four", "five"],
            )
        ]

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_sessions(stdscr, sessions, width=40, height=6)

        rendered_rows = [
            call for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        ]
        self.assertIn("tagged", self._line_text(stdscr, 4))
        self.assertFalse(any(call[0] >= 5 for call in rendered_rows))

    def test_grouped_render_list_draws_headers_and_maps_session_rows(self):
        stdscr = FakeWindow()
        group = {"id": "focus", "name": "FOCUS", "collapsed": False, "color": renderer.COLOR_PRIMARY}
        items = [
            group_model.RenderItem("header", group=group, count=1, visible=1),
            group_model.RenderItem(
                "session",
                group=group,
                session=self._session(name="work"),
                session_index=0,
            ),
        ]

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_sessions(
                stdscr,
                items,
                width=40,
                height=12,
                cursor_index=0,
            )

        self.assertIn("FOCUS", self._line_text(stdscr, 4))
        self.assertIn("work", self._line_text(stdscr, 5))
        self.assertIsNone(renderer.session_index_at_row(4, items))
        self.assertEqual(renderer.session_index_at_row(5, items), 0)
        self.assertEqual(renderer.visible_session_indices(items, 0, 12), [(0, 5)])

    def test_draw_sessions_highlights_cursor_and_shows_scroll_count(self):
        stdscr = FakeWindow()
        sessions = [self._session(name=f"s{index}") for index in range(6)]

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_sessions(
                stdscr,
                sessions,
                width=40,
                height=8,
                scroll_offset=2,
                cursor_index=3,
            )

        rendered = " ".join(
            call[2]
            for call in stdscr.adds
            if len(call) >= 3 and isinstance(call[2], str)
        )
        self.assertIn("s2", rendered)
        self.assertIn("s3", rendered)
        self.assertIn("3-5/6", rendered)
        self.assertIn(("attron", (renderer.COLOR_HL,)), stdscr.events)

    def test_current_row_is_not_highlighted_when_cursor_is_elsewhere(self):
        stdscr = FakeWindow()
        sessions = [
            self._session(name="current", is_current=True),
            self._session(name="cursor"),
        ]

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_sessions(
                stdscr,
                sessions,
                width=40,
                height=12,
                cursor_index=1,
            )

        highlighted_fills = [
            call for call in stdscr.adds
            if len(call) >= 3 and call[2] == " " * 40
        ]
        self.assertEqual([call[0] for call in highlighted_fills], [5])

    def test_inline_search_bar_is_separate_from_error_row(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_inline_search(stdscr, "api", 20, 40, 2, 6)

        self.assertIn("/ api", self._line_text(stdscr, 18))
        self.assertIn("2/6", self._line_text(stdscr, 18))

    def test_inline_search_bar_shows_tail_of_long_query(self):
        stdscr = FakeWindow()

        with patch.object(renderer.curses, "color_pair", lambda n: n):
            renderer.draw_inline_search(
                stdscr,
                "abcdefghijklmnopqrstuvwxyz",
                20,
                24,
                2,
                6,
            )

        rendered = self._line_text(stdscr, 18)
        self.assertIn("klmnopqrstuvwxyz", rendered)
        self.assertNotIn("abcdef", rendered)
        self.assertIn("2/6", rendered)


if __name__ == "__main__":
    unittest.main(verbosity=2)
