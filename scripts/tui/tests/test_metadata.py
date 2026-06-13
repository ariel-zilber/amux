import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("metadata", None)

import metadata  # noqa: E402


class TestMetadata(unittest.TestCase):
    def test_record_session_creates_project_state_file(self):
        with tempfile.TemporaryDirectory() as project:
            record = metadata.record_session(
                "work",
                "claude",
                project,
                source_session_id="abc-123",
                command="/bin/claude --resume abc-123",
            )

            state_file = Path(project) / ".amux" / "state.json"
            self.assertTrue(state_file.is_file())
            self.assertEqual(record["name"], "work")
            self.assertEqual(record["agent_id"], "claude")
            self.assertEqual(record["source_session_id"], "abc-123")

            state = metadata.load_state(project)
            self.assertEqual(state["sessions"]["work"]["command"], "/bin/claude --resume abc-123")

    def test_update_preserves_existing_created_at_and_fields(self):
        with tempfile.TemporaryDirectory() as project:
            first = metadata.record_session("work", "codex", project)
            second = metadata.update_session_metadata(
                "work",
                {"favorite": True, "note": "review this", "auto_retry": True},
                project,
            )
            third = metadata.record_session("work", "codex", project)

            self.assertEqual(second["created_at"], first["created_at"])
            self.assertTrue(second["favorite"])
            self.assertEqual(second["note"], "review this")
            self.assertTrue(third["auto_retry"])

    def test_rename_and_remove_session_metadata(self):
        with tempfile.TemporaryDirectory() as project:
            metadata.record_session("old", "claude", project)

            metadata.rename_session_metadata("old", "new", project)
            state = metadata.load_state(project)
            self.assertNotIn("old", state["sessions"])
            self.assertIn("new", state["sessions"])

            metadata.remove_session_metadata("new", project)
            state = metadata.load_state(project)
            self.assertEqual(state["sessions"], {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
