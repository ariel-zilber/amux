import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("diagnostics", None)

import diagnostics  # noqa: E402


class TestDiagnostics(unittest.TestCase):
    def test_run_checks_reports_commands_and_required_files(self):
        with tempfile.TemporaryDirectory() as root:
            amux_dir = Path(root)
            ensure = amux_dir / "scripts" / "ensure_sidebar.sh"
            tui = amux_dir / "scripts" / "tui" / "__main__.py"
            ensure.parent.mkdir(parents=True)
            tui.parent.mkdir(parents=True)
            ensure.write_text("#!/bin/sh\n", encoding="utf-8")
            tui.write_text("", encoding="utf-8")

            def fake_which(command):
                return f"/bin/{command}" if command in ("tmux", "claude") else None

            def fake_run(args, capture_output=True, text=True):
                return subprocess.CompletedProcess(args, 0, "", "")

            with patch("diagnostics.shutil.which", side_effect=fake_which):
                with patch("diagnostics.subprocess.run", side_effect=fake_run):
                    checks = diagnostics.run_checks(amux_dir, Path(root))

        by_name = {check["name"]: check for check in checks}
        self.assertEqual(by_name["tmux"]["status"], "ok")
        self.assertEqual(by_name["claude"]["status"], "ok")
        self.assertEqual(by_name["codex"]["status"], "warn")
        self.assertIn("suggestion", by_name["codex"])
        self.assertEqual(by_name["ensure-sidebar"]["status"], "ok")
        self.assertEqual(by_name["tui-entrypoint"]["status"], "ok")

    def test_run_checks_reports_bad_config_with_repair_suggestion(self):
        with tempfile.TemporaryDirectory() as root:
            amux_dir = Path(root)
            ensure = amux_dir / "scripts" / "ensure_sidebar.sh"
            tui = amux_dir / "scripts" / "tui" / "__main__.py"
            ensure.parent.mkdir(parents=True)
            tui.parent.mkdir(parents=True)
            ensure.write_text("#!/bin/sh\n", encoding="utf-8")
            tui.write_text("", encoding="utf-8")

            project = Path(root) / "project"
            project.mkdir()
            config = project / ".amux.json"
            config.write_text("{bad json", encoding="utf-8")

            def fake_which(command):
                return f"/bin/{command}"

            def fake_run(args, capture_output=True, text=True):
                return subprocess.CompletedProcess(args, 0, "", "")

            with patch("diagnostics.shutil.which", side_effect=fake_which):
                with patch("diagnostics.subprocess.run", side_effect=fake_run):
                    checks = diagnostics.run_checks(amux_dir, project)

        config_checks = [
            check for check in checks
            if check["name"] == "project-config"
        ]
        self.assertEqual(len(config_checks), 1)
        self.assertEqual(config_checks[0]["status"], "error")
        self.assertIn(str(config), config_checks[0]["message"])
        self.assertIn("JSON parse error", config_checks[0]["message"])
        self.assertIn("suggestion", config_checks[0])

    def test_format_checks_is_plain_text(self):
        output = diagnostics.format_checks([
            {
                "status": "ok",
                "name": "tmux",
                "message": "running",
                "suggestion": "no action needed",
            },
        ])

        self.assertIn("AMUX diagnostics", output)
        self.assertIn("[OK] tmux: running", output)
        self.assertIn("fix: no action needed", output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
