import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("groups", None)

import groups  # noqa: E402


class TestGroups(unittest.TestCase):
    def test_load_groups_creates_project_file_from_defaults(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            data = groups.load_groups(tmpdir)
            path = groups.project_groups_path(tmpdir)

            self.assertTrue(path.exists())
            self.assertEqual(data["version"], groups.GROUPS_VERSION)
            self.assertTrue(data["groups"])
            self.assertIn("focus", data["order"])

    def test_build_render_list_groups_sessions_and_ungrouped(self):
        data = groups.default_data()
        sessions = [
            {"name": "api", "updated_at": 2},
            {"name": "docs", "updated_at": 1},
        ]
        assignments = {"api": "focus"}

        render = groups.build_render_list(
            data["groups"],
            data["order"],
            assignments,
            {},
            sessions,
        )

        headers = [
            item.group["id"] if item.group else groups.UNGROUPED_ID
            for item in render
            if item.kind == "header"
        ]
        session_names = [
            item.session["name"] for item in render if item.kind == "session"
        ]
        self.assertIn("focus", headers)
        self.assertIn(groups.UNGROUPED_ID, headers)
        self.assertEqual(session_names, ["api", "docs"])

    def test_collapsed_group_hides_sessions_until_search(self):
        data = groups.default_data()
        sessions = [{"name": "old"}]
        assignments = {"old": "parked"}

        collapsed = groups.build_render_list(
            data["groups"],
            data["order"],
            assignments,
            {},
            sessions,
        )
        self.assertNotIn("old", [
            item.session["name"] for item in collapsed if item.kind == "session"
        ])

        searching = groups.build_render_list(
            data["groups"],
            data["order"],
            assignments,
            {},
            sessions,
            search_query="old",
        )
        self.assertIn("old", [
            item.session["name"] for item in searching if item.kind == "session"
        ])

    def test_mutations_preserve_assignments_and_order(self):
        assignments = groups.assign({}, "api", "focus")
        session_order = groups.move_session_in_group({}, "focus", "api", -1)

        assignments, session_order = groups.rename_session(
            assignments,
            session_order,
            "api",
            "api-v2",
        )

        self.assertEqual(assignments, {"api-v2": "focus"})
        self.assertEqual(session_order["focus"], ["api-v2"])

        assignments, session_order = groups.remove_session(
            assignments,
            session_order,
            "api-v2",
        )

        self.assertEqual(assignments, {})
        self.assertEqual(session_order["focus"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
