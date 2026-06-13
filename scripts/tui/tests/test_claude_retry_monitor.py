import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("claude_retry_monitor", None)

import claude_retry_monitor as monitor  # noqa: E402


class TestClaudeRetryMonitor(unittest.TestCase):
    def test_detects_multiline_claude_rate_limit(self):
        text = """
Claude Code
You've hit your limit
· resets 3pm (Europe/Dublin)
"""

        self.assertTrue(monitor.is_rate_limited(text))
        self.assertEqual(
            monitor.find_rate_limit_message(text),
            "· resets 3pm (Europe/Dublin)",
        )

    def test_relative_wait_adds_margin(self):
        seconds = monitor.wait_seconds_from_message(
            "Please try again in 5 minutes",
            margin_seconds=60,
            fallback_seconds=3600,
        )

        self.assertEqual(seconds, 360)

    def test_send_retry_sends_literal_continue_and_enter(self):
        calls = []

        def fake_run(args):
            calls.append(args)

        with patch("claude_retry_monitor._run_tmux", side_effect=fake_run):
            monitor.send_retry("%1", "continue")

        self.assertEqual(calls, [
            ["send-keys", "-t", "%1", "-l", "continue"],
            ["send-keys", "-t", "%1", "Enter"],
        ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
