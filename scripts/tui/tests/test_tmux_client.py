import os
import json
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("tmux_client", None)

import tmux_client  # noqa: E402
import history_conversion  # noqa: E402


def _create_codex_state_db(home: str) -> Path:
    db_path = Path(home) / ".codex" / "state_5.sqlite"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("""
            CREATE TABLE threads (
                id TEXT PRIMARY KEY,
                rollout_path TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                source TEXT NOT NULL,
                model_provider TEXT NOT NULL,
                cwd TEXT NOT NULL,
                title TEXT NOT NULL,
                sandbox_policy TEXT NOT NULL,
                approval_mode TEXT NOT NULL,
                has_user_event INTEGER NOT NULL DEFAULT 0,
                cli_version TEXT NOT NULL DEFAULT '',
                first_user_message TEXT NOT NULL DEFAULT '',
                memory_mode TEXT NOT NULL DEFAULT 'enabled',
                created_at_ms INTEGER,
                updated_at_ms INTEGER,
                thread_source TEXT,
                preview TEXT NOT NULL DEFAULT ''
            )
        """)
        conn.commit()
    finally:
        conn.close()
    return db_path


class TestSessionSizing(unittest.TestCase):
    def test_switch_session_resizes_target_to_current_window_size(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client._read", return_value="160 48\n"):
            with patch("tmux_client.subprocess.run", side_effect=fake_run):
                ok, msg = tmux_client.switch_session("work")

        self.assertTrue(ok, msg)
        self.assertEqual(
            calls,
            [
                ["tmux", "resize-window", "-t", "work:", "-x", "160", "-y", "48"],
                ["tmux", "switch-client", "-t", "work"],
            ],
        )

    def test_create_session_inherits_current_window_size(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client._read", return_value="160 48\n"):
            with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                with patch("tmux_client.subprocess.run", side_effect=fake_run):
                    ok, msg = tmux_client.create_agentic_session("work", "claude")

        self.assertTrue(ok, msg)
        self.assertIn([
            "tmux", "new-session", "-d", "-s", "work",
            "-x", "160", "-y", "48", "-P", "-F", "#{pane_id}",
        ], calls)
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", "/bin/claude -n work"],
            calls,
        )

    def test_create_session_inherits_project_pane_path(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as project_dir:
            with tempfile.TemporaryDirectory() as sidebar_dir:

                def fake_read(*args):
                    if args == ("tmux", "display-message", "-p", "#{window_width} #{window_height}"):
                        return "160 48\n"
                    if args == ("tmux", "display-message", "-p", "#{window_id}"):
                        return "@1\n"
                    if args[:4] == ("tmux", "list-panes", "-t", "@1"):
                        return f"\t{project_dir}\n1\t{sidebar_dir}\n"
                    if args == ("tmux", "display-message", "-p", "#{pane_current_path}"):
                        return f"{sidebar_dir}\n"
                    raise AssertionError(f"unexpected tmux read: {args}")

                with patch("tmux_client._read", side_effect=fake_read):
                    with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                            ok, msg = tmux_client.create_agentic_session("work", "claude")

        self.assertTrue(ok, msg)
        self.assertIn(
            [
                "tmux", "new-session", "-d", "-s", "work",
                "-x", "160", "-y", "48", "-c", project_dir, "-P", "-F", "#{pane_id}",
            ],
            calls,
        )

    def test_capture_session_text_skips_amux_sidebar_pane(self):
        read_calls = []

        def fake_read(*args):
            read_calls.append(args)
            if args == (
                "tmux",
                "list-panes",
                "-t",
                "work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ):
                return "%10\t1\t1\tpython3\n%11\t\t0\tzsh\n"
            if args == ("tmux", "capture-pane", "-t", "%11", "-p", "-S", "-"):
                return "real agent transcript\n"
            raise AssertionError(f"unexpected tmux read: {args}")

        with patch("tmux_client._read", side_effect=fake_read):
            text = tmux_client._capture_session_text("work")

        self.assertEqual(text, "real agent transcript")
        self.assertNotIn(
            ("tmux", "capture-pane", "-t", "%10", "-p", "-S", "-"),
            read_calls,
        )

    def test_capture_session_text_rejects_amux_ui_transcript(self):
        def fake_read(*args):
            if args == (
                "tmux",
                "list-panes",
                "-t",
                "work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ):
                raise OSError("tmux list failed")
            if args == ("tmux", "capture-pane", "-t", "work:", "-p", "-S", "-"):
                return (
                    "Imported tmux transcript from h1:\n\n"
                    "AMUX SESSIONS\n\n"
                    " ✦ CLAUDE   FILTER       QUIT\n"
                    "─ IMPORT / CLONE ─────────────\n"
                    " Action > choose import or clone\n"
                    " CLONE NAME: h3\n"
                )
            raise AssertionError(f"unexpected tmux read: {args}")

        with patch("tmux_client._read", side_effect=fake_read):
            text = tmux_client._capture_session_text("work")

        self.assertEqual(text, "")

    def test_history_conversion_rejects_amux_ui_transcript_text(self):
        messages = history_conversion.standard_messages_from_text(
            (
                "AMUX SESSIONS\n\n"
                " ✦ CLAUDE   FILTER       QUIT\n"
                "─ IMPORT / CLONE ─────────────\n"
                " Action > choose import or clone\n"
                " CLONE NAME: h3\n"
            ),
            "h1",
        )

        self.assertEqual(messages, [])

    def test_clone_history_rejects_saved_amux_ui_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "rollout.jsonl"
            source.write_text(
                json.dumps({
                    "type": "response_item",
                    "payload": {
                        "type": "message",
                        "role": "user",
                        "content": [{
                            "type": "input_text",
                            "text": (
                                "Imported tmux transcript from h1:\n\n"
                                "AMUX SESSIONS\n\n"
                                " ✦ CLAUDE   FILTER       QUIT\n"
                                "─ IMPORT / CLONE ─────────────\n"
                                " Action > choose import or clone\n"
                                " CLONE NAME: h3\n"
                            ),
                        }],
                    },
                }) + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "No importable messages found"):
                history_conversion.clone_history(
                    "codex",
                    str(source),
                    "h3",
                    tmp,
                )

    def test_claude_session_name_matches_tmux_session_name_with_spaces(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client._read", return_value="160 48\n"):
            with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                with patch("tmux_client.subprocess.run", side_effect=fake_run):
                    ok, msg = tmux_client.create_agentic_session("my work", "claude")

        self.assertTrue(ok, msg)
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", "/bin/claude -n 'my work'"],
            calls,
        )

    def test_agentic_cli_name_arguments_match_supported_flags(self):
        cases = {
            "claude": "/bin/agent -n work",
            "codex": "/bin/agent",
            "devin": "/bin/agent",
            "gemini": "/bin/agent",
            "opencode": "/bin/agent work",
        }

        for agent_id, expected_command in cases.items():
            with self.subTest(agent_id=agent_id):
                calls = []

                def fake_run(args, capture_output=True, text=True):
                    calls.append(args)
                    if args[:2] == ["tmux", "new-session"]:
                        return subprocess.CompletedProcess(args, 0, "%1\n", "")
                    return subprocess.CompletedProcess(args, 0, "", "")

                with patch("tmux_client._read", return_value="160 48\n"):
                    with patch("tmux_client.shutil.which", return_value="/bin/agent"):
                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                            ok, msg = tmux_client.create_agentic_session("work", agent_id)

                self.assertTrue(ok, msg)
                self.assertIn(
                    ["tmux", "send-keys", "-t", "%1", "-l", expected_command],
                    calls,
                )

    def test_agent_command_applies_configured_flags_and_prompt(self):
        with patch("tmux_client.settings.agent_flags", return_value=["--yolo"]):
            self.assertEqual(
                tmux_client._agent_command(
                    "/bin/codex", "codex", "work", "fix tests", "/tmp/project"
                ),
                "/bin/codex --yolo 'fix tests'",
            )
            self.assertEqual(
                tmux_client._agent_command(
                    "/bin/gemini", "gemini", "work", "fix tests", "/tmp/project"
                ),
                "/bin/gemini --yolo --prompt-interactive 'fix tests'",
            )

    def test_agent_command_injects_configured_model_before_flags(self):
        with patch("tmux_client.settings.model_for_agent", return_value="o3"):
            with patch("tmux_client.settings.agent_flags", return_value=["--yolo"]):
                command = tmux_client._agent_command(
                    "/bin/codex", "codex", "work", "fix tests", "/tmp/project"
                )

        self.assertEqual(command, "/bin/codex --model o3 --yolo 'fix tests'")

    def test_create_session_runs_post_create_hooks(self):
        calls = []

        def fake_run(args, capture_output=True, text=True, **kwargs):
            calls.append((args, kwargs.get("cwd")))
            if isinstance(args, list) and args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as project:
            with patch("tmux_client._project_pane_path", return_value=project):
                with patch("tmux_client._read", return_value="bad-size\n"):
                    with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                        with patch("tmux_client.settings.hooks", return_value=["echo hook"]):
                            with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                ok, msg = tmux_client.create_agentic_session("work", "claude")

        self.assertTrue(ok, msg)
        self.assertIn(("echo hook", project), calls)

    def test_create_session_applies_configured_extra_panes(self):
        calls = []

        def fake_run(args, capture_output=True, text=True, **kwargs):
            calls.append(args)
            if isinstance(args, list) and args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            if isinstance(args, list) and args[:2] == ["tmux", "split-window"]:
                return subprocess.CompletedProcess(args, 0, "%2\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as project:
            with patch("tmux_client._project_pane_path", return_value=project):
                with patch("tmux_client._read", return_value="bad-size\n"):
                    with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                        with patch("tmux_client.settings.hooks", return_value=[]):
                            with patch("tmux_client.settings.panes", return_value=[{
                                "command": "npm test",
                                "split": "vertical",
                                "percentage": 30,
                                "focus": True,
                            }]):
                                with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                    ok, msg = tmux_client.create_agentic_session("work", "claude")

        self.assertTrue(ok, msg)
        self.assertIn([
            "tmux", "split-window", "-d", "-t", "work:", "-v",
            "-p", "30", "-c", project, "-P", "-F", "#{pane_id}", "npm test",
        ], calls)
        self.assertIn(["tmux", "select-pane", "-t", "%2"], calls)

    def test_create_session_skips_size_flags_when_size_unknown(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, "%1\n", "")

        with patch("tmux_client._read", return_value="bad-size\n"):
            with patch("tmux_client.subprocess.run", side_effect=fake_run):
                ok, msg = tmux_client.create_agentic_session("work", "none")

        self.assertTrue(ok, msg)
        self.assertIn(
            ["tmux", "new-session", "-d", "-s", "work", "-P", "-F", "#{pane_id}"],
            calls,
        )

    def test_expand_current_pane_for_picker_resizes_and_returns_original_width(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client._read", return_value="%1\t30\t140\n"):
            with patch("tmux_client.subprocess.run", side_effect=fake_run):
                state = tmux_client.expand_current_pane_for_picker()

        self.assertEqual(state, ("%1", 30, 90))
        self.assertEqual(calls, [["tmux", "resize-pane", "-t", "%1", "-x", "90"]])

    def test_expand_current_pane_for_picker_caps_to_window_margin(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client._read", return_value="%1\t30\t80\n"):
            with patch("tmux_client.subprocess.run", side_effect=fake_run):
                state = tmux_client.expand_current_pane_for_picker()

        self.assertEqual(state, ("%1", 30, 60))
        self.assertEqual(calls, [["tmux", "resize-pane", "-t", "%1", "-x", "60"]])

    def test_restore_pane_width_resizes_original_pane(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client.subprocess.run", side_effect=fake_run):
            tmux_client.restore_pane_width(("%1", 30, 90))

        self.assertEqual(calls, [["tmux", "resize-pane", "-t", "%1", "-x", "30"]])

    def test_get_sessions_enriches_and_sorts_metadata(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session("sleepy", "claude", project)
            tmux_client.metadata.update_session_metadata(
                "sleepy", {"sleeping": True}, project
            )
            tmux_client.metadata.record_session("favorite", "codex", project)
            tmux_client.metadata.update_session_metadata(
                "favorite",
                {"favorite": True, "note": "important", "auto_retry": True},
                project,
            )

            with patch("tmux_client.get_current_session", return_value="normal"):
                with patch("tmux_client.get_ps_tree", return_value=[]):
                    with patch("tmux_client.get_session_type", return_value=None):
                        with patch("tmux_client._project_pane_path", return_value=project):
                            with patch(
                                "tmux_client._read",
                                return_value="sleepy\t0\nnormal\t1\nfavorite\t0\n",
                            ):
                                sessions = tmux_client.get_sessions()

        self.assertEqual([session["name"] for session in sessions], [
            "favorite",
            "normal",
            "sleepy",
        ])
        self.assertEqual(sessions[0]["type"], "codex")
        self.assertEqual(sessions[0]["note"], "important")
        self.assertTrue(sessions[0]["favorite"])
        self.assertTrue(sessions[0]["auto_retry"])
        self.assertTrue(sessions[2]["sleeping"])

    def test_get_sessions_hides_internal_bootstrap_session(self):
        with tempfile.TemporaryDirectory() as project:
            with patch("tmux_client.get_current_session", return_value="amux"):
                with patch("tmux_client.get_ps_tree", return_value=[]):
                    with patch("tmux_client.get_session_type", return_value=None):
                        with patch("tmux_client._project_pane_path", return_value=project):
                            with patch(
                                "tmux_client._read",
                                return_value="amux\t1\t1\nwork\t0\t\n",
                            ):
                                sessions = tmux_client.get_sessions()

        self.assertEqual([session["name"] for session in sessions], ["work"])

    def test_set_session_tags_sanitizes_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as project:
            with patch("tmux_client._metadata_project_path", return_value=project):
                ok, msg = tmux_client.set_session_tags(
                    "work", ["Bug Fix", "bug-fix", "API"]
                )

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertEqual(state["sessions"]["work"]["tags"], ["bug-fix", "api"])

    def test_set_session_tags_can_target_explicit_project(self):
        with tempfile.TemporaryDirectory() as current:
            with tempfile.TemporaryDirectory() as target:
                with patch("tmux_client._metadata_project_path", return_value=current):
                    ok, msg = tmux_client.set_session_tags(
                        "work", ["Backend"], target
                    )

                current_state = tmux_client.metadata.load_state(current)
                target_state = tmux_client.metadata.load_state(target)

        self.assertTrue(ok, msg)
        self.assertEqual(current_state["sessions"], {})
        self.assertEqual(target_state["sessions"]["work"]["tags"], ["backend"])

    def test_toggle_session_auto_retry_persists_and_rewrites_command(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session(
                "work",
                "claude",
                project,
                command="/bin/claude -n work",
            )

            with patch("tmux_client._start_claude_auto_retry_monitor", return_value=(False, "restart", None)):
                ok, msg, enabled = tmux_client.toggle_session_auto_retry("work", project)

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertTrue(enabled)
        self.assertEqual(msg, "restart")
        self.assertTrue(state["sessions"]["work"]["auto_retry"])
        self.assertEqual(state["sessions"]["work"]["command"], "claude -n work")

    def test_toggle_session_auto_retry_disable_rewrites_to_binary_when_available(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session(
                "work",
                "claude",
                project,
                command="claude -n work",
            )
            tmux_client.metadata.update_session_metadata(
                "work",
                {"auto_retry": True, "auto_retry_monitor_pid": 1234},
                project,
            )

            with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                with patch("tmux_client._pid_is_running", return_value=True):
                    ok, msg, enabled = tmux_client.toggle_session_auto_retry("work", project)

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertFalse(enabled)
        self.assertFalse(state["sessions"]["work"]["auto_retry"])
        self.assertEqual(state["sessions"]["work"]["command"], "/bin/claude -n work")

    def test_toggle_session_auto_retry_stores_started_monitor_pid(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session("work", "claude", project)

            with patch(
                "tmux_client._start_claude_auto_retry_monitor",
                return_value=(True, "auto retry enabled", 1234),
            ):
                ok, msg, enabled = tmux_client.toggle_session_auto_retry("work", project)

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertTrue(enabled)
        self.assertEqual(state["sessions"]["work"]["auto_retry_monitor_pid"], 1234)

    def test_toggle_session_auto_retry_restarts_missing_claude_monitor(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session("work", "claude", project)
            tmux_client.metadata.update_session_metadata(
                "work",
                {"auto_retry": True, "auto_retry_monitor_pid": 0},
                project,
            )

            with patch(
                "tmux_client._start_claude_auto_retry_monitor",
                return_value=(True, "auto retry enabled", 4321),
            ):
                ok, msg, enabled = tmux_client.toggle_session_auto_retry("work", project)

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertTrue(enabled)
        self.assertEqual(msg, "auto retry enabled")
        self.assertTrue(state["sessions"]["work"]["auto_retry"])
        self.assertEqual(state["sessions"]["work"]["auto_retry_monitor_pid"], 4321)

    def test_start_claude_auto_retry_uses_builtin_monitor(self):
        with patch("tmux_client._claude_pane_and_pid", return_value=("%1", "1234")):
            with patch("tmux_client.subprocess.Popen") as popen:
                popen.return_value.pid = 4321
                started, msg, pid = tmux_client._start_claude_auto_retry_monitor("work")

        self.assertTrue(started, msg)
        self.assertEqual(msg, "auto retry enabled")
        self.assertEqual(pid, 4321)
        args = popen.call_args.args[0]
        self.assertEqual(args[0], sys.executable)
        self.assertTrue(args[1].endswith("claude_retry_monitor.py"))
        self.assertEqual(args[2:], ["%1", "1234"])

    def test_toggle_session_auto_retry_stops_existing_monitor_on_disable(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session("work", "claude", project)
            tmux_client.metadata.update_session_metadata(
                "work",
                {"auto_retry": True, "auto_retry_monitor_pid": 1234},
                project,
            )

            with patch("tmux_client._pid_is_running", return_value=True):
                with patch("tmux_client.os.kill") as kill:
                    ok, msg, enabled = tmux_client.toggle_session_auto_retry("work", project)

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertFalse(enabled)
        kill.assert_called_once_with(1234, 15)
        self.assertEqual(state["sessions"]["work"]["auto_retry_monitor_pid"], 0)

    def test_agent_command_uses_shell_claude_when_auto_retry_enabled(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session("work", "claude", project)
            tmux_client.metadata.update_session_metadata(
                "work",
                {"auto_retry": True},
                project,
            )

            command = tmux_client._agent_command(
                "/bin/claude",
                "claude",
                "work",
                project_path=project,
            )

        self.assertEqual(command, "claude -n work")

    def test_toggle_session_auto_retry_wraps_shell_retry_agents(self):
        cases = (
            ("codex", "/bin/codex resume abc", "Codex"),
            ("devin", "/bin/devin -- task", "Devin"),
            ("gemini", "/bin/gemini --prompt-interactive hi", "Gemini"),
        )

        for agent_id, command, label in cases:
            with self.subTest(agent_id=agent_id):
                with tempfile.TemporaryDirectory() as project:
                    tmux_client.metadata.record_session(
                        "work",
                        agent_id,
                        project,
                        command=command,
                    )

                    ok, msg, enabled = tmux_client.toggle_session_auto_retry("work", project)

                    state = tmux_client.metadata.load_state(project)

                self.assertTrue(ok, msg)
                self.assertTrue(enabled)
                self.assertEqual(
                    msg,
                    f"{label} auto retry saved; restart or resurrect this session to activate",
                )
                session = state["sessions"]["work"]
                self.assertTrue(session["auto_retry"])
                self.assertEqual(session["auto_retry_base_command"], command)
                wrapped_args = shlex.split(session["command"])
                self.assertEqual(wrapped_args[:2], ["sh", "-lc"])
                self.assertIn(command, wrapped_args[2])
                self.assertIn(f"AMUX {label} auto retry", wrapped_args[2])

    def test_toggle_session_auto_retry_disables_shell_retry_agent(self):
        with tempfile.TemporaryDirectory() as project:
            base_command = "/bin/gemini --prompt-interactive hi"
            wrapped_command = tmux_client._wrap_shell_command_auto_retry(
                base_command,
                "gemini",
            )
            tmux_client.metadata.record_session(
                "work",
                "gemini",
                project,
                command=wrapped_command,
            )
            tmux_client.metadata.update_session_metadata(
                "work",
                {
                    "auto_retry": True,
                    "auto_retry_base_command": base_command,
                },
                project,
            )

            ok, msg, enabled = tmux_client.toggle_session_auto_retry("work", project)

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertFalse(enabled)
        self.assertEqual(msg, "auto retry disabled")
        self.assertFalse(state["sessions"]["work"]["auto_retry"])
        self.assertEqual(state["sessions"]["work"]["command"], base_command)
        self.assertEqual(state["sessions"]["work"]["auto_retry_base_command"], "")

    def test_toggle_session_auto_retry_uses_supplied_agent_id_without_metadata(self):
        with tempfile.TemporaryDirectory() as project:
            ok, msg, enabled = tmux_client.toggle_session_auto_retry(
                "work",
                project,
                "devin",
            )

            state = tmux_client.metadata.load_state(project)

        self.assertTrue(ok, msg)
        self.assertTrue(enabled)
        self.assertEqual(
            msg,
            "Devin auto retry saved; restart or resurrect this session to activate",
        )
        self.assertTrue(state["sessions"]["work"]["auto_retry"])
        self.assertEqual(state["sessions"]["work"]["agent_id"], "devin")
        self.assertEqual(state["sessions"]["work"]["source_agent_id"], "devin")

    def test_cleanup_candidates_are_conservative(self):
        sessions = [
            {"name": "current", "is_current": True, "attached": True, "type": None},
            {"name": "favorite", "is_current": False, "attached": False, "type": None, "favorite": True},
            {"name": "sleepy", "is_current": False, "attached": True, "type": "claude", "sleeping": True},
            {"name": "plain", "is_current": False, "attached": False, "type": None},
            {"name": "agent", "is_current": False, "attached": False, "type": "claude"},
        ]

        candidates = tmux_client.cleanup_candidates(sessions)

        self.assertEqual([session["name"] for session in candidates], ["sleepy", "plain"])

    def test_export_session_summary_writes_markdown(self):
        with tempfile.TemporaryDirectory() as project:
            ok, msg, path = tmux_client.export_session_summary({
                "name": "work",
                "type": "claude",
                "project_path": project,
                "tags": ["bug"],
                "note": "review crash",
                "git_branch": "main",
                "git_dirty": True,
            })

            text = Path(path).read_text(encoding="utf-8")

        self.assertTrue(ok, msg)
        self.assertIn("# work", text)
        self.assertIn("- Agent: claude", text)
        self.assertIn("review crash", text)

    def test_open_session_path_shell_creates_shell_at_path(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as project:
            with patch("tmux_client._read", return_value="bad-size\n"):
                with patch("tmux_client.get_sessions", return_value=[]):
                    with patch("tmux_client.subprocess.run", side_effect=fake_run):
                        ok, msg, name = tmux_client.open_session_path_shell({
                            "name": "work",
                            "project_path": project,
                        })

        self.assertTrue(ok, msg)
        self.assertEqual(name, f"{Path(project).name}-shell")
        self.assertIn([
            "tmux", "new-session", "-d", "-s", name, "-c", project, "-P", "-F", "#{pane_id}",
        ], calls)

    def test_resurrect_sessions_restores_missing_metadata_sessions(self):
        with tempfile.TemporaryDirectory() as project:
            tmux_client.metadata.record_session(
                "work",
                "claude",
                project,
                command="/bin/claude -n work",
            )
            with patch("tmux_client.get_sessions", return_value=[]):
                with patch("tmux_client._new_shell_session_at_path", return_value=(True, "%1")) as new_shell:
                    with patch("tmux_client._send_command", return_value=(True, "")) as send:
                        ok, msg, restored = tmux_client.resurrect_sessions(project)

        self.assertTrue(ok, msg)
        self.assertEqual(restored, 1)
        new_shell.assert_called_once_with("work", project)
        send.assert_called_once_with("%1", "/bin/claude -n work")

    def test_git_context_reads_branch_and_dirty_state(self):
        calls = []

        def fake_check_output(args, text=True, stderr=None, timeout=None):
            calls.append(args)
            if args[3] == "rev-parse":
                return "main\n"
            return " M file.py\n"

        with tempfile.TemporaryDirectory() as project:
            tmux_client._GIT_CACHE.clear()
            with patch("tmux_client.subprocess.check_output", side_effect=fake_check_output):
                context = tmux_client._git_context(project)

        self.assertEqual(context, {"git_branch": "main", "git_dirty": True})
        self.assertEqual(len(calls), 2)

    def test_session_activity_context_marks_stale_windows(self):
        old = str(time.time() - 1000)

        with patch("tmux_client._read", return_value=f"{old}\n"):
            context = tmux_client._session_activity_context("work")

        self.assertEqual(context["activity_state"], "stale")

    def test_non_claude_resume_listing_is_not_supported(self):
        ok, msg, records = tmux_client.get_resumable_sessions("gemini")

        self.assertFalse(ok)
        self.assertIn("not supported yet", msg)
        self.assertEqual(records, [])

    def test_get_resumable_sessions_reads_codex_current_scope(self):
        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                codex_dir = Path(home) / ".codex"
                session_dir = codex_dir / "sessions" / "2026" / "06" / "12"
                session_dir.mkdir(parents=True)
                session_id = "019ebb9c-139a-74d0-b355-8db334d570e1"
                session_file = session_dir / f"rollout-2026-06-12T14-33-48-{session_id}.jsonl"
                session_file.write_text(
                    json.dumps({
                        "type": "session_meta",
                        "payload": {
                            "id": session_id,
                            "cwd": scope,
                            "timestamp": "2026-06-12T11:33:48.716Z",
                        },
                    }) + "\n"
                    + json.dumps({
                        "type": "response_item",
                        "payload": {
                            "type": "message",
                            "role": "user",
                            "content": [{
                                "type": "input_text",
                                "text": "fix codex resume loading",
                            }],
                        },
                    }) + "\n",
                    encoding="utf-8",
                )
                (codex_dir / "session_index.jsonl").write_text(
                    json.dumps({
                        "id": session_id,
                        "thread_name": "Codex load work",
                        "updated_at": "2026-06-12T12:00:00Z",
                    }) + "\n",
                    encoding="utf-8",
                )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("tmux_client._project_pane_path", return_value=scope):
                        ok, msg, records = tmux_client.get_resumable_sessions("codex")

        self.assertTrue(ok, msg)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], session_id)
        self.assertEqual(records[0]["name"], "Codex load work")
        self.assertEqual(records[0]["description"], "fix codex resume loading")
        self.assertEqual(records[0]["created_date"], "2026-06-12")
        self.assertEqual(records[0]["updated_date"], "2026-06-12")
        self.assertIn("fix codex resume loading", records[0]["search_text"])

    def test_get_resumable_sessions_filters_codex_to_current_scope(self):
        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                other_scope = tempfile.mkdtemp()
                codex_dir = Path(home) / ".codex"
                session_dir = codex_dir / "sessions" / "2026" / "06" / "12"
                session_dir.mkdir(parents=True)
                session_file = session_dir / (
                    "rollout-2026-06-12T14-33-48-"
                    "019ebb9c-139a-74d0-b355-8db334d570e1.jsonl"
                )
                session_file.write_text(
                    json.dumps({
                        "type": "session_meta",
                        "payload": {
                            "id": "019ebb9c-139a-74d0-b355-8db334d570e1",
                            "cwd": other_scope,
                        },
                    }) + "\n",
                    encoding="utf-8",
                )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("tmux_client._project_pane_path", return_value=scope):
                        ok, msg, records = tmux_client.get_resumable_sessions("codex")

        self.assertTrue(ok, msg)
        self.assertEqual(records, [])

    def test_claude_project_key_matches_claude_directory_encoding(self):
        self.assertEqual(
            tmux_client._claude_project_key("/Users/ariel.zilbershteyin/amux"),
            "-Users-ariel-zilbershteyin-amux",
        )

    def test_get_resumable_sessions_reads_claude_current_scope(self):
        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                project_dir = (
                    Path(home)
                    / ".claude"
                    / "projects"
                    / tmux_client._claude_project_key(scope)
                )
                project_dir.mkdir(parents=True)
                session_file = project_dir / "abc-123.jsonl"
                session_file.write_text(
                    '{"type":"custom-title","customTitle":"first prompt summary","sessionId":"abc-123","timestamp":"2026-06-10T09:30:00Z"}\n'
                    '{"type":"agent-name","agentName":"old work","sessionId":"abc-123","timestamp":"2026-06-10T09:31:00Z"}\n'
                    '{"type":"user","message":{"content":"first prompt"},"sessionId":"abc-123","timestamp":"2026-06-10T09:32:00Z"}\n',
                    encoding="utf-8",
                )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("tmux_client._project_pane_path", return_value=scope):
                        with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                            ok, msg, records = tmux_client.get_resumable_sessions("claude")

        self.assertTrue(ok, msg)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], "abc-123")
        self.assertEqual(records[0]["name"], "old work")
        self.assertEqual(records[0]["title"], "old work")
        self.assertEqual(records[0]["description"], "first prompt summary")
        expected_created = time.strftime(
            "%Y-%m-%d %H:%M",
            time.localtime(tmux_client._parse_iso_timestamp("2026-06-10T09:30:00Z")),
        )
        self.assertEqual(records[0]["created_date"], "2026-06-10")
        self.assertEqual(records[0]["created_label"], expected_created)
        self.assertEqual(records[0]["updated_date"], records[0]["updated_label"][:10])
        self.assertIn("first prompt", records[0]["search_text"])

    def test_get_resumable_sessions_uses_summary_when_claude_session_has_no_name(self):
        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                project_dir = (
                    Path(home)
                    / ".claude"
                    / "projects"
                    / tmux_client._claude_project_key(scope)
                )
                project_dir.mkdir(parents=True)
                session_file = project_dir / "abc-123.jsonl"
                session_file.write_text(
                    '{"type":"custom-title","customTitle":"first prompt summary","sessionId":"abc-123"}\n',
                    encoding="utf-8",
                )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("tmux_client._project_pane_path", return_value=scope):
                        ok, msg, records = tmux_client.get_resumable_sessions("claude")

        self.assertTrue(ok, msg)
        self.assertEqual(records[0]["name"], "")
        self.assertEqual(records[0]["title"], "first prompt summary")
        self.assertEqual(records[0]["description"], "")

    def test_create_resumed_session_launches_claude_resume(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client._read", return_value="bad-size\n"):
            with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                with patch("tmux_client.get_sessions", return_value=[]):
                    with patch("tmux_client.subprocess.run", side_effect=fake_run):
                        ok, msg, name = tmux_client.create_resumed_session(
                            "claude",
                            {"id": "abc-123", "title": "old work"},
                        )

        self.assertTrue(ok, msg)
        self.assertEqual(name, "old_work")
        self.assertIn(
            ["tmux", "new-session", "-d", "-s", "old_work", "-P", "-F", "#{pane_id}"],
            calls,
        )
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", "/bin/claude --resume abc-123"],
            calls,
        )

    def test_create_resumed_session_launches_codex_resume(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with patch("tmux_client._read", return_value="bad-size\n"):
            with patch("tmux_client.shutil.which", return_value="/bin/codex"):
                with patch("tmux_client.get_sessions", return_value=[]):
                    with patch("tmux_client.subprocess.run", side_effect=fake_run):
                        ok, msg, name = tmux_client.create_resumed_session(
                            "codex",
                            {"id": "019ebb9c-139a-74d0-b355-8db334d570e1", "title": "Codex load work"},
                        )

        self.assertTrue(ok, msg)
        self.assertEqual(name, "Codex_load_work")
        self.assertIn(
            [
                "tmux", "send-keys", "-t", "%1", "-l",
                "/bin/codex resume 019ebb9c-139a-74d0-b355-8db334d570e1",
            ],
            calls,
        )

    def test_create_cloned_session_copies_context_and_launches_clone(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                project_dir = (
                    Path(home)
                    / ".claude"
                    / "projects"
                    / tmux_client._claude_project_key(scope)
                )
                project_dir.mkdir(parents=True)
                source = project_dir / "abc-123.jsonl"
                source.write_text(
                    json.dumps({
                        "type": "user",
                        "uuid": "u1",
                        "sessionId": "abc-123",
                        "message": {"content": "clone this context"},
                    }) + "\n"
                    + json.dumps({
                        "type": "assistant",
                        "uuid": "u2",
                        "parentUuid": "u1",
                        "sessionId": "abc-123",
                        "message": {"content": "existing answer"},
                    }) + "\n",
                    encoding="utf-8",
                )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("tmux_client._project_pane_path", return_value=scope):
                        with patch("tmux_client._read", return_value="bad-size\n"):
                            with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                                with patch("tmux_client.get_sessions", return_value=[]):
                                    with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                        ok, msg, name = tmux_client.create_cloned_session(
                                            "claude",
                                            {"id": "abc-123", "path": str(source)},
                                            "clone work",
                                        )

                clone_files = [path for path in project_dir.glob("*.jsonl") if path != source]
                self.assertEqual(len(clone_files), 1)
                clone_path = clone_files[0]
                events = [
                    json.loads(line)
                    for line in clone_path.read_text(encoding="utf-8").splitlines()
                ]
                clone_mode = clone_path.stat().st_mode & 0o777
                clone_dir_mode = clone_path.parent.stat().st_mode & 0o777

        self.assertTrue(ok, msg)
        self.assertEqual(name, "clone_work")
        clone_id = clone_path.stem
        self.assertNotEqual(clone_id, "abc-123")
        self.assertTrue(all(event.get("sessionId") == clone_id for event in events))
        self.assertEqual(events[0]["message"]["content"], "clone this context")
        self.assertEqual(events[-1]["type"], "agent-name")
        self.assertEqual(events[-1]["agentName"], "clone work")
        self.assertEqual(clone_mode, 0o600)
        self.assertEqual(clone_dir_mode, 0o700)
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", f"/bin/claude --resume {clone_id}"],
            calls,
        )

    def test_convert_codex_history_to_claude_writes_resumable_shape(self):
        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                source = Path(home) / "codex.jsonl"
                source.write_text(
                    json.dumps({
                        "type": "response_item",
                        "payload": {
                            "type": "message",
                            "role": "user",
                            "content": [{"type": "input_text", "text": "hello claude"}],
                        },
                    }) + "\n"
                    + json.dumps({
                        "type": "response_item",
                        "payload": {
                            "type": "message",
                            "role": "assistant",
                            "content": [{"type": "output_text", "text": "hello back"}],
                        },
                    }) + "\n",
                    encoding="utf-8",
                )

                with patch("history_conversion.Path.home", return_value=Path(home)):
                    session_id, path = history_conversion.convert_history(
                        "codex",
                        str(source),
                        "claude",
                        "converted",
                        scope,
                    )

                events = [
                    json.loads(line)
                    for line in path.read_text(encoding="utf-8").splitlines()
                ]
                mode = path.stat().st_mode & 0o777
                dir_mode = path.parent.stat().st_mode & 0o777
                path_name = path.name

        self.assertEqual(mode, 0o600)
        self.assertEqual(dir_mode, 0o700)
        self.assertEqual(path_name, f"{session_id}.jsonl")
        self.assertEqual(events[0]["type"], "custom-title")
        self.assertEqual(events[1]["type"], "agent-name")
        self.assertEqual(events[2]["type"], "mode")
        self.assertEqual(events[3]["type"], "permission-mode")

        user_event = next(event for event in events if event.get("type") == "user")
        assistant_event = next(event for event in events if event.get("type") == "assistant")
        self.assertEqual(user_event["message"]["role"], "user")
        self.assertEqual(user_event["message"]["content"], "hello claude")
        self.assertEqual(user_event["cwd"], scope)
        self.assertEqual(user_event["permissionMode"], "default")
        self.assertEqual(assistant_event["message"]["role"], "assistant")
        self.assertEqual(
            assistant_event["message"]["content"],
            [{"type": "text", "text": "hello back"}],
        )
        self.assertEqual(assistant_event["parentUuid"], user_event["uuid"])
        self.assertEqual(events[-1]["type"], "last-prompt")
        self.assertEqual(events[-1]["lastPrompt"], "hello claude")

    def test_import_session_to_agent_converts_claude_history_to_codex_and_launches(self):
        calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                db_path = _create_codex_state_db(home)
                project_dir = (
                    Path(home)
                    / ".claude"
                    / "projects"
                    / tmux_client._claude_project_key(scope)
                )
                project_dir.mkdir(parents=True)
                source = project_dir / "abc-123.jsonl"
                source.write_text(
                    json.dumps({
                        "type": "agent-name",
                        "agentName": "work",
                        "sessionId": "abc-123",
                    }) + "\n"
                    + json.dumps({
                        "type": "user",
                        "uuid": "u1",
                        "sessionId": "abc-123",
                        "message": {"content": "convert this context"},
                    }) + "\n"
                    + json.dumps({
                        "type": "assistant",
                        "uuid": "u2",
                        "parentUuid": "u1",
                        "sessionId": "abc-123",
                        "message": {"content": "converted answer"},
                    }) + "\n",
                    encoding="utf-8",
                )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("history_conversion.Path.home", return_value=Path(home)):
                        with patch("tmux_client._project_pane_path", return_value=scope):
                            with patch("tmux_client._read", return_value="bad-size\n"):
                                with patch("tmux_client.shutil.which", return_value="/bin/codex"):
                                    with patch("tmux_client.get_sessions", return_value=[]):
                                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                            ok, msg, name = tmux_client.import_session_to_agent(
                                                {
                                                    "name": "work",
                                                    "type": "claude",
                                                    "source_session_id": "abc-123",
                                                },
                                                "codex",
                                            )

                codex_files = list((Path(home) / ".codex" / "sessions").glob("**/*.jsonl"))
                self.assertEqual(len(codex_files), 1)
                self.assertTrue(codex_files[0].name.startswith("rollout-"))
                self.assertRegex(
                    codex_files[0].name,
                    r"^rollout-\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-019.*\.jsonl$",
                )
                codex_text = codex_files[0].read_text(encoding="utf-8")
                codex_events = [
                    json.loads(line)
                    for line in codex_text.splitlines()
                ]
                first_line = codex_files[0].read_text(encoding="utf-8").splitlines()[0]
                codex_id = codex_events[0]["payload"]["id"]
                self.assertTrue(codex_id.startswith("019"))
                self.assertTrue(all(event.get("timestamp") for event in codex_events))
                index_text = (Path(home) / ".codex" / "session_index.jsonl").read_text(
                    encoding="utf-8"
                )
                conn = sqlite3.connect(str(db_path))
                try:
                    row = conn.execute(
                        "select title, rollout_path, cwd from threads where id = ?",
                        (codex_id,),
                    ).fetchone()
                finally:
                    conn.close()

        self.assertTrue(ok, msg)
        self.assertEqual(name, "work-codex")
        self.assertTrue(first_line.startswith('{"timestamp":'))
        self.assertEqual(codex_events[0]["type"], "session_meta")
        self.assertEqual(codex_events[0]["payload"]["model_provider"], "openai")
        self.assertIn("cli_version", codex_events[0]["payload"])
        self.assertIn("base_instructions", codex_events[0]["payload"])
        self.assertIsInstance(codex_events[0]["payload"]["git"], dict)
        display_events = [
            event["payload"]
            for event in codex_events
            if event.get("type") == "event_msg"
        ]
        self.assertIn(
            {"type": "user_message", "message": "convert this context", "images": [], "local_images": [], "text_elements": []},
            display_events,
        )
        self.assertIn(
            {"type": "agent_message", "message": "converted answer", "phase": "final_answer", "memory_citation": None},
            display_events,
        )
        self.assertIn("convert this context", codex_text)
        self.assertIn("work-codex", index_text)
        self.assertEqual(row[0], "work-codex")
        self.assertEqual(row[1], str(codex_files[0]))
        self.assertEqual(row[2], scope)
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", f"/bin/codex resume {codex_id}"],
            calls,
        )

    def test_import_session_to_agent_falls_back_to_pane_transcript(self):
        calls = []
        read_calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        def fake_read(*args):
            read_calls.append(args)
            if args == (
                "tmux",
                "list-panes",
                "-t",
                "work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ):
                return "%10\t1\t1\tpython3\n%11\t\t0\tzsh\n"
            if args == ("tmux", "capture-pane", "-t", "%11", "-p", "-S", "-"):
                return "user asked for work\nassistant answered\n"
            return "bad-size\n"

        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                with patch("history_conversion.Path.home", return_value=Path(home)):
                    with patch("tmux_client._project_pane_path", return_value=scope):
                        with patch("tmux_client._read", side_effect=fake_read):
                            with patch("tmux_client.get_resumable_sessions", return_value=(True, "", [])):
                                with patch("tmux_client.shutil.which", return_value="/bin/codex"):
                                    with patch("tmux_client.get_sessions", return_value=[]):
                                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                            ok, msg, name = tmux_client.import_session_to_agent(
                                                {
                                                    "name": "work",
                                                    "type": "claude",
                                                },
                                                "codex",
                                            )

                codex_files = list((Path(home) / ".codex" / "sessions").glob("**/*.jsonl"))
                self.assertEqual(len(codex_files), 1)
                self.assertTrue(codex_files[0].name.startswith("rollout-"))
                codex_text = codex_files[0].read_text(encoding="utf-8")
                codex_events = [
                    json.loads(line)
                    for line in codex_text.splitlines()
                ]
                first_line = codex_files[0].read_text(encoding="utf-8").splitlines()[0]
                codex_id = codex_events[0]["payload"]["id"]
                self.assertTrue(codex_id.startswith("019"))
                self.assertTrue(all(event.get("timestamp") for event in codex_events))

        self.assertTrue(ok, msg)
        self.assertEqual(name, "work-codex")
        self.assertTrue(first_line.startswith('{"timestamp":'))
        self.assertEqual(codex_events[0]["type"], "session_meta")
        self.assertEqual(codex_events[0]["payload"]["model_provider"], "openai")
        self.assertIn("cli_version", codex_events[0]["payload"])
        self.assertIn("base_instructions", codex_events[0]["payload"])
        self.assertIsInstance(codex_events[0]["payload"]["git"], dict)
        display_events = [
            event["payload"]
            for event in codex_events
            if event.get("type") == "event_msg"
        ]
        self.assertTrue(any(
            event.get("type") == "user_message"
            and "Imported tmux transcript from work" in event.get("message", "")
            for event in display_events
        ))
        self.assertIn("Imported tmux transcript from work", codex_text)
        self.assertIn(
            (
                "tmux",
                "list-panes",
                "-t",
                "work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ),
            read_calls,
        )
        self.assertNotIn(
            ("tmux", "capture-pane", "-t", "%10", "-p", "-S", "-"),
            read_calls,
        )
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", f"/bin/codex resume {codex_id}"],
            calls,
        )

    def test_import_session_to_agent_converts_gemini_transcript_to_codex_and_launches(self):
        calls = []
        read_calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        def fake_read(*args):
            read_calls.append(args)
            if args == (
                "tmux",
                "list-panes",
                "-t",
                "gemini-work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ):
                return "%10\t1\t1\tpython3\n%11\t\t1\tzsh\n"
            if args == ("tmux", "capture-pane", "-t", "%11", "-p", "-S", "-"):
                return "gemini user asked\nassistant answered\n"
            return "bad-size\n"

        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                _create_codex_state_db(home)

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("history_conversion.Path.home", return_value=Path(home)):
                        with patch("tmux_client._project_pane_path", return_value=scope):
                            with patch("tmux_client._read", side_effect=fake_read):
                                with patch("tmux_client.shutil.which", return_value="/bin/codex"):
                                    with patch("tmux_client.get_sessions", return_value=[]):
                                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                            ok, msg, name = tmux_client.import_session_to_agent(
                                                {
                                                    "name": "gemini-work",
                                                    "type": "gemini",
                                                },
                                                "codex",
                                            )

                codex_files = list((Path(home) / ".codex" / "sessions").glob("**/*.jsonl"))
                self.assertEqual(len(codex_files), 1)
                codex_text = codex_files[0].read_text(encoding="utf-8")
                codex_events = [
                    json.loads(line)
                    for line in codex_text.splitlines()
                ]
                codex_id = codex_events[0]["payload"]["id"]

        self.assertTrue(ok, msg)
        self.assertEqual(name, "gemini-work-codex")
        self.assertEqual(codex_events[0]["type"], "session_meta")
        self.assertIn("Imported tmux transcript from gemini-work", codex_text)
        self.assertIn("gemini user asked", codex_text)
        self.assertIn(
            (
                "tmux",
                "list-panes",
                "-t",
                "gemini-work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ),
            read_calls,
        )
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", f"/bin/codex resume {codex_id}"],
            calls,
        )

    def test_import_session_to_agent_converts_gemini_transcript_to_claude_and_launches(self):
        calls = []
        read_calls = []

        def fake_run(args, capture_output=True, text=True):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        def fake_read(*args):
            read_calls.append(args)
            if args == (
                "tmux",
                "list-panes",
                "-t",
                "gemini-work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ):
                return "%10\t1\t1\tpython3\n%11\t\t1\tzsh\n"
            if args == ("tmux", "capture-pane", "-t", "%11", "-p", "-S", "-"):
                return "gemini user asked\nassistant answered\n"
            return "bad-size\n"

        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("history_conversion.Path.home", return_value=Path(home)):
                        with patch("tmux_client._project_pane_path", return_value=scope):
                            with patch("tmux_client._read", side_effect=fake_read):
                                with patch("tmux_client.shutil.which", return_value="/bin/claude"):
                                    with patch("tmux_client.get_sessions", return_value=[]):
                                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                            ok, msg, name = tmux_client.import_session_to_agent(
                                                {
                                                    "name": "gemini-work",
                                                    "type": "gemini",
                                                },
                                                "claude",
                                            )

                claude_files = list(
                    (
                        Path(home)
                        / ".claude"
                        / "projects"
                        / tmux_client._claude_project_key(scope)
                    ).glob("*.jsonl")
                )
                self.assertEqual(len(claude_files), 1)
                claude_text = claude_files[0].read_text(encoding="utf-8")
                claude_events = [
                    json.loads(line)
                    for line in claude_text.splitlines()
                ]
                claude_id = claude_events[0]["sessionId"]

        self.assertTrue(ok, msg)
        self.assertEqual(name, "gemini-work-claude")
        self.assertEqual(claude_events[0]["type"], "custom-title")
        self.assertIn("Imported tmux transcript from gemini-work", claude_text)
        self.assertIn("gemini user asked", claude_text)
        self.assertIn(
            (
                "tmux",
                "list-panes",
                "-t",
                "gemini-work:",
                "-F",
                "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
            ),
            read_calls,
        )
        self.assertIn(
            ["tmux", "send-keys", "-t", "%1", "-l", f"/bin/claude --resume {claude_id}"],
            calls,
        )

    def test_import_session_to_agent_launches_gemini_from_claude_history(self):
        calls = []

        def fake_run(args, capture_output=True, text=True, **kwargs):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                project_dir = (
                    Path(home)
                    / ".claude"
                    / "projects"
                    / tmux_client._claude_project_key(scope)
                )
                project_dir.mkdir(parents=True)
                source = project_dir / "abc-123.jsonl"
                source.write_text(
                    json.dumps({
                        "type": "agent-name",
                        "agentName": "work",
                        "sessionId": "abc-123",
                    }) + "\n"
                    + json.dumps({
                        "type": "user",
                        "uuid": "u1",
                        "sessionId": "abc-123",
                        "message": {"content": "convert this context"},
                    }) + "\n"
                    + json.dumps({
                        "type": "assistant",
                        "uuid": "u2",
                        "parentUuid": "u1",
                        "sessionId": "abc-123",
                        "message": {"content": "converted answer"},
                    }) + "\n",
                    encoding="utf-8",
                )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("history_conversion.Path.home", return_value=Path(home)):
                        with patch("tmux_client._project_pane_path", return_value=scope):
                            with patch("tmux_client._read", return_value="bad-size\n"):
                                with patch("tmux_client.shutil.which", return_value="/bin/gemini"):
                                    with patch("tmux_client.get_sessions", return_value=[]):
                                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                            ok, msg, name = tmux_client.import_session_to_agent(
                                                {
                                                    "name": "work",
                                                    "type": "claude",
                                                    "source_session_id": "abc-123",
                                                },
                                                "gemini",
                                            )

                saved = tmux_client.metadata.session_metadata("work-gemini", scope)

        send_commands = [
            args[5]
            for args in calls
            if args[:2] == ["tmux", "send-keys"] and len(args) > 5 and args[4] == "-l"
        ]
        self.assertTrue(ok, msg)
        self.assertEqual(name, "work-gemini")
        self.assertEqual(saved["source_agent_id"], "gemini")
        self.assertEqual(saved["imported_from_agent_id"], "claude")
        self.assertTrue(send_commands)
        self.assertIn("/bin/gemini --prompt-interactive", send_commands[0])
        self.assertIn("Imported context from Claude session work", send_commands[0])
        self.assertIn("convert this context", send_commands[0])
        self.assertIn("converted answer", send_commands[0])

    def test_import_session_to_agent_launches_gemini_from_codex_history(self):
        calls = []

        def fake_run(args, capture_output=True, text=True, **kwargs):
            calls.append(args)
            if args[:2] == ["tmux", "new-session"]:
                return subprocess.CompletedProcess(args, 0, "%1\n", "")
            return subprocess.CompletedProcess(args, 0, "", "")

        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as scope:
                with patch("history_conversion.Path.home", return_value=Path(home)):
                    codex_id, _ = history_conversion.create_history_from_standard(
                        [
                            {"role": "user", "content": "codex asks"},
                            {"role": "assistant", "content": "codex answers"},
                        ],
                        "codex",
                        "codex-work",
                        scope,
                    )

                with patch("tmux_client.Path.home", return_value=Path(home)):
                    with patch("history_conversion.Path.home", return_value=Path(home)):
                        with patch("tmux_client._project_pane_path", return_value=scope):
                            with patch("tmux_client._read", return_value="bad-size\n"):
                                with patch("tmux_client.shutil.which", return_value="/bin/gemini"):
                                    with patch("tmux_client.get_sessions", return_value=[]):
                                        with patch("tmux_client.subprocess.run", side_effect=fake_run):
                                            ok, msg, name = tmux_client.import_session_to_agent(
                                                {
                                                    "name": "codex-work",
                                                    "type": "codex",
                                                    "source_session_id": codex_id,
                                                },
                                                "gemini",
                                            )

                saved = tmux_client.metadata.session_metadata("codex-work-gemini", scope)

        send_commands = [
            args[5]
            for args in calls
            if args[:2] == ["tmux", "send-keys"] and len(args) > 5 and args[4] == "-l"
        ]
        self.assertTrue(ok, msg)
        self.assertEqual(name, "codex-work-gemini")
        self.assertEqual(saved["source_agent_id"], "gemini")
        self.assertEqual(saved["imported_from_agent_id"], "codex")
        self.assertTrue(send_commands)
        self.assertIn("/bin/gemini --prompt-interactive", send_commands[0])
        self.assertIn("Imported context from Codex session codex-work", send_commands[0])
        self.assertIn("codex asks", send_commands[0])
        self.assertIn("codex answers", send_commands[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
