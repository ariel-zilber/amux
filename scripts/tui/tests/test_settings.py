import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.modules.pop("settings", None)

import settings  # noqa: E402


class TestSettings(unittest.TestCase):
    def tearDown(self):
        settings._discover_cli_models.cache_clear()
        settings._PRELOADED_MODEL_AGENTS.clear()

    def test_project_config_overrides_global_config(self):
        with tempfile.TemporaryDirectory() as home:
            with tempfile.TemporaryDirectory() as project:
                config_home = Path(home)
                global_config = config_home / "amux" / "config.json"
                global_config.parent.mkdir(parents=True)
                global_config.write_text(json.dumps({
                    "agent_flags": {"claude": ["--global"]},
                    "hooks": {"post_create": "echo global"},
                }), encoding="utf-8")

                project_config = Path(project) / ".amux" / "config.json"
                project_config.parent.mkdir(parents=True)
                project_config.write_text(json.dumps({
                    "agent_flags": {"claude": ["--project"]},
                    "prompt_templates": {"bugfix": "Fix it"},
                }), encoding="utf-8")

                with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config_home)}):
                    loaded = settings.load_settings(project)

        self.assertEqual(loaded["agent_flags"]["claude"], ["--project"])
        self.assertEqual(loaded["hooks"]["post_create"], "echo global")
        self.assertEqual(loaded["prompt_templates"]["bugfix"], "Fix it")

    def test_helpers_normalize_flags_hooks_and_templates(self):
        with tempfile.TemporaryDirectory() as project:
            config = Path(project) / ".amux.json"
            config.write_text(json.dumps({
                "agent_flags": {"codex": "--yolo --model gpt-5"},
                "hooks": {"post_create": ["echo one", "echo two"]},
                "prompt_templates": {"review": "Review this"},
            }), encoding="utf-8")

            self.assertEqual(settings.agent_flags("codex", project), [
                "--yolo",
                "--model",
                "gpt-5",
            ])
            self.assertEqual(settings.hooks("post_create", project), [
                "echo one",
                "echo two",
            ])
            self.assertEqual(settings.prompt_templates(project), {
                "review": "Review this",
            })

    def test_general_settings_helpers_and_save_merge_project_config(self):
        with tempfile.TemporaryDirectory() as project:
            config = Path(project) / ".amux" / "config.json"
            config.parent.mkdir(parents=True)
            config.write_text(json.dumps({
                "agent_flags": {"claude": ["--verbose"]},
                "models": {"claude": "claude-sonnet-4-6"},
            }), encoding="utf-8")

            settings.save_general_settings(
                project,
                {"codex": "o3"},
                True,
                ["codex"],
                False,
                "codex",
                False,
                None,
                False,
                4,
            )

            loaded = settings.load_settings(project)
            saved = json.loads(config.read_text(encoding="utf-8"))
            codex_model = settings.model_for_agent("codex", project)
            claude_model = settings.model_for_agent("claude", project)
            privileged_agents = settings.privileged_agents(project)
            privileged_audit = settings.privileged_mode(project)["audit"]
            default_agent = settings.default_agent(project)
            auto_switch = settings.auto_switch_on_create(project)
            refresh_interval = settings.refresh_interval(project)
            confirm_kill = settings.confirm_kill(project)
            auto_sleep_after_hours = settings.auto_sleep_after_hours(project)

        self.assertEqual(saved["agent_flags"], {"claude": ["--verbose"]})
        self.assertEqual(loaded["models"], {"codex": "o3"})
        self.assertEqual(codex_model, "o3")
        self.assertIsNone(claude_model)
        self.assertEqual(privileged_agents, ["codex"])
        self.assertFalse(privileged_audit)
        self.assertEqual(default_agent, "codex")
        self.assertFalse(auto_switch)
        self.assertIsNone(refresh_interval)
        self.assertFalse(confirm_kill)
        self.assertEqual(auto_sleep_after_hours, 4)

    def test_available_models_discovers_models_from_cli_output(self):
        settings._discover_cli_models.cache_clear()

        def fake_run(args, **kwargs):
            self.assertEqual(args[:1], ["/bin/claude"])
            if args[1:] == ["--help"]:
                return subprocess.CompletedProcess(
                    args,
                    0,
                    "Usage: claude [options]\n",
                    "",
                )
            return subprocess.CompletedProcess(
                args,
                0,
                json.dumps({
                    "models": [
                        {"id": "claude-opus-4-8"},
                        {"id": "claude-sonnet-4-6"},
                    ],
                }),
                "",
            )

        with patch("settings._agent_command_name", return_value="claude"):
            with patch("settings.shutil.which", return_value="/bin/claude"):
                with patch("settings.subprocess.run", side_effect=fake_run):
                    models = settings.available_models("claude")

        settings._discover_cli_models.cache_clear()
        self.assertEqual(models, ["claude-opus-4-8", "claude-sonnet-4-6"])

    def test_available_models_ignores_help_noise_and_uses_fallback(self):
        settings._discover_cli_models.cache_clear()

        noisy_help = """
Usage: gemini [options]
  -m, --model Model [string]
  --prompt, -p
Docs: https://geminicli.com/docs
Examples: www.youtube.com/watch core/policy-engine p/--prompt
"""

        def fake_run(args, **kwargs):
            if args[1:] == ["--help"]:
                return subprocess.CompletedProcess(args, 0, noisy_help, "")
            return subprocess.CompletedProcess(args, 1, "", "unknown command")

        with patch("settings._agent_command_name", return_value="gemini"):
            with patch("settings.shutil.which", return_value="/bin/gemini"):
                with patch("settings.subprocess.run", side_effect=fake_run):
                    models = settings.available_models("gemini")

        self.assertEqual(models, [
            "gemini-2.5-pro",
            "gemini-2.0-flash",
            "gemini-1.5-pro",
        ])

    def test_available_models_keeps_configured_model_when_cli_has_none(self):
        settings._discover_cli_models.cache_clear()
        with tempfile.TemporaryDirectory() as project:
            config = Path(project) / ".amux" / "config.json"
            config.parent.mkdir(parents=True)
            config.write_text(json.dumps({
                "models": {"codex": "o3"},
            }), encoding="utf-8")

            with patch("settings._agent_command_name", return_value="codex"):
                with patch("settings.shutil.which", return_value=None):
                    models = settings.available_models("codex", project)

        settings._discover_cli_models.cache_clear()
        self.assertEqual(models, ["o3"])

    def test_preload_model_discovery_runs_each_agent_once(self):
        calls = []
        settings._PRELOADED_MODEL_AGENTS.clear()

        def fake_discover(agent_id):
            calls.append(agent_id)
            return ()

        with patch("settings._discover_cli_models", side_effect=fake_discover):
            settings.preload_model_discovery(("claude", "codex"))
            settings.preload_model_discovery(("claude", "codex"))

        self.assertEqual(calls, ["claude", "codex"])

    def test_bad_json_preserves_defaults_and_reports_issue(self):
        with tempfile.TemporaryDirectory() as project:
            config = Path(project) / ".amux.json"
            config.write_text("{not json", encoding="utf-8")

            loaded = settings.load_settings(project)
            issues = settings.config_issues(project)

        self.assertEqual(loaded["agent_flags"], {})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].status, "error")
        self.assertEqual(issues[0].scope, "project")
        self.assertEqual(issues[0].path, config)
        self.assertIn("JSON parse error", issues[0].message)

    def test_yaml_without_pyyaml_preserves_defaults_and_reports_issue(self):
        with tempfile.TemporaryDirectory() as project:
            config = Path(project) / ".amux.yaml"
            config.write_text("agent_flags:\n  claude:\n    - --project\n", encoding="utf-8")

            with patch("settings.importlib.import_module", side_effect=ImportError):
                loaded = settings.load_settings(project)
                issues = settings.config_issues(project)

        self.assertEqual(loaded["agent_flags"], {})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].status, "warn")
        self.assertEqual(issues[0].scope, "project")
        self.assertEqual(issues[0].path, config)
        self.assertIn("PyYAML is not installed", issues[0].message)
        self.assertIn("Install PyYAML", issues[0].suggestion)


if __name__ == "__main__":
    unittest.main(verbosity=2)
