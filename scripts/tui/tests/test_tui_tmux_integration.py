import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import app as app_module  # noqa: E402
from app import App  # noqa: E402


class TestTuiTmuxIntegration(unittest.TestCase):
    def setUp(self):
        self.old_env = os.environ.copy()
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.socket_name = f"amux-test-{os.getpid()}-{int(time.time() * 1000)}"
        self.session_name = f"amux-claude-{os.getpid()}"
        self.socket_path = ""

    def tearDown(self):
        if self.socket_path:
            subprocess.run(
                ["tmux", "-L", self.socket_name, "kill-server"],
                capture_output=True,
                text=True,
            )
        os.environ.clear()
        os.environ.update(self.old_env)
        self.tmp.cleanup()

    def _tmux(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["tmux", "-L", self.socket_name, *args],
            capture_output=True,
            text=True,
        )

    def _start_isolated_tmux(self) -> bool:
        result = self._tmux("-f", "/dev/null", "new-session", "-d", "-s", "main")
        if result.returncode != 0:
            self.skipTest(f"isolated tmux server unavailable: {result.stderr.strip()}")
            return False

        socket = self._tmux("display-message", "-p", "#{socket_path}")
        if socket.returncode != 0:
            self.skipTest(f"tmux socket path unavailable: {socket.stderr.strip()}")
            return False
        self.socket_path = socket.stdout.strip()
        os.environ["AMUX_TMUX_SOCKET"] = self.socket_path
        return True

    def _install_fake_claude(self) -> Path:
        marker = self.tmp_path / "claude-args.txt"
        fake_claude = self.tmp_path / "claude"
        fake_claude.write_text(
            "#!/usr/bin/env sh\n"
            f"printf 'cwd=%s\\n' \"$PWD\" > '{marker}'\n"
            f"printf 'arg=%s\\n' \"$@\" >> '{marker}'\n"
        )
        fake_claude.chmod(fake_claude.stat().st_mode | stat.S_IXUSR)
        os.environ["PATH"] = f"{self.tmp_path}{os.pathsep}{self.old_env.get('PATH', '')}"
        return marker

    @unittest.skipUnless(shutil.which("tmux"), "tmux is required")
    def test_tui_creates_named_claude_session_then_exit_session_exists(self):
        self._start_isolated_tmux()
        marker = self._install_fake_claude()

        tui = App()
        stdscr = MagicMock()

        with patch.object(
            app_module,
            "get_new_session_form",
            return_value=("claude", self.session_name),
        ):
            tui._new_session_flow(stdscr, 80)
            tui._handle_key(stdscr, 80, ord("q"))

        sessions = self._tmux("list-sessions", "-F", "#{session_name}")
        self.assertEqual(sessions.returncode, 0, sessions.stderr)
        self.assertIn(self.session_name, sessions.stdout.splitlines())
        self.assertFalse(tui.running)

        for _ in range(20):
            if marker.exists():
                break
            time.sleep(0.05)

        self.assertTrue(marker.exists(), "fake Claude command did not run")
        self.assertEqual(
            marker.read_text().splitlines(),
            ["cwd=" + os.getcwd(), "arg=-n", "arg=" + self.session_name],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
