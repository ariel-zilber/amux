import json
import importlib
import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_SETTINGS: dict[str, Any] = {
    "agent_flags": {},
    "hooks": {},
    "models": {},
    "prompt_templates": {},
    "panes": [],
    "privileged_mode": {
        "enabled": False,
        "agents": [],
        "audit": True,
    },
    "default_agent": "claude",
    "auto_switch_on_create": True,
    "refresh_interval": 1.5,
    "confirm_kill": True,
    "auto_sleep_after_hours": None,
}

_MODEL_DISCOVERY_COMMANDS = (
    ("--help",),
    ("models", "--json"),
    ("model", "list", "--json"),
    ("--list-models",),
)
_MODEL_DISCOVERY_AGENT_IDS = ("claude", "codex", "gemini", "opencode")
_PRELOADED_MODEL_AGENTS: set[str] = set()
_FALLBACK_MODEL_CHOICES = {
    "claude": ("claude-opus-4-8", "claude-sonnet-4-6", "claude-haiku-4-5"),
    "codex": ("o4-mini", "o3", "o1", "gpt-4o"),
    "gemini": ("gemini-2.5-pro", "gemini-2.0-flash", "gemini-1.5-pro"),
    "opencode": ("claude-sonnet-4-6", "gpt-4o", "gemini-2.5-pro"),
}
_MODEL_JSON_KEYS = {"id", "name", "model", "model_id", "slug"}
_MODEL_PLACEHOLDER_TOKENS = {
    "bool",
    "boolean",
    "choice",
    "choices",
    "file",
    "id",
    "model",
    "models",
    "name",
    "number",
    "path",
    "prompt",
    "string",
    "text",
    "url",
    "value",
}
_MODEL_TOKEN_RE = re.compile(
    r"\b(?:"
    r"claude(?:-[A-Za-z0-9_.]+)+|"
    r"gemini(?:-[A-Za-z0-9_.]+)+|"
    r"gpt(?:-[A-Za-z0-9_.]+)+|"
    r"o[0-9](?:-[A-Za-z0-9_.]+)?|"
    r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
    r")\b"
)


@dataclass(frozen=True)
class ConfigIssue:
    status: str
    scope: str
    path: Path
    message: str
    suggestion: str


@dataclass(frozen=True)
class SettingsReport:
    settings: dict[str, Any]
    loaded_paths: list[Path]
    issues: list[ConfigIssue]


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _one_line(value: object) -> str:
    text = str(value).strip()
    return " ".join(text.split()) if text else "unknown error"


def _config_issue(
    status: str,
    scope: str,
    path: Path,
    message: str,
    suggestion: str,
) -> ConfigIssue:
    return ConfigIssue(
        status=status,
        scope=scope,
        path=path,
        message=message,
        suggestion=suggestion,
    )


def _mapping_or_issue(
    data: Any,
    scope: str,
    path: Path,
) -> tuple[dict[str, Any], ConfigIssue | None]:
    if data is None:
        return {}, None
    if isinstance(data, dict):
        return data, None
    return {}, _config_issue(
        "warn",
        scope,
        path,
        "config root is not a mapping; file was ignored",
        "Use a top-level JSON object or YAML mapping.",
    )


def _read_json(path: Path, scope: str) -> tuple[dict[str, Any], ConfigIssue | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {}, _config_issue(
            "error",
            scope,
            path,
            f"JSON parse error: {_one_line(exc)}",
            "Fix the JSON syntax or remove the file so AMUX can use defaults.",
        )
    return _mapping_or_issue(data, scope, path)


def _read_yaml(path: Path, scope: str) -> tuple[dict[str, Any], ConfigIssue | None]:
    try:
        yaml = importlib.import_module("yaml")
    except ImportError:
        return {}, _config_issue(
            "warn",
            scope,
            path,
            "PyYAML is not installed; YAML config was not loaded",
            "Install PyYAML or convert this config file to JSON.",
        )

    text = path.read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(text)
    except Exception as exc:
        return {}, _config_issue(
            "error",
            scope,
            path,
            f"YAML parse error: {_one_line(exc)}",
            "Fix the YAML syntax or remove the file so AMUX can use defaults.",
        )
    return _mapping_or_issue(data, scope, path)


def _read_config(path: Path, scope: str) -> tuple[dict[str, Any], ConfigIssue | None]:
    try:
        if path.suffix.lower() in (".yaml", ".yml"):
            return _read_yaml(path, scope)
        return _read_json(path, scope)
    except OSError as exc:
        return {}, _config_issue(
            "error",
            scope,
            path,
            f"could not read config: {_one_line(exc)}",
            "Check that the file exists and is readable.",
        )


def global_config_paths() -> list[Path]:
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return [
        config_home / "amux" / "config.json",
        config_home / "amux" / "config.yaml",
        config_home / "amux" / "config.yml",
    ]


def project_config_paths(project_path: str | None = None) -> list[Path]:
    root = Path(project_path or os.getcwd()).expanduser()
    return [
        root / ".amux" / "config.json",
        root / ".amux.json",
        root / ".amux.yaml",
        root / ".amux.yml",
    ]


def load_report(project_path: str | None = None) -> SettingsReport:
    config = dict(DEFAULT_SETTINGS)
    loaded_paths: list[Path] = []
    issues: list[ConfigIssue] = []

    for scope, paths in (
        ("global", global_config_paths()),
        ("project", project_config_paths(project_path)),
    ):
        for path in paths:
            if path.is_file():
                data, issue = _read_config(path, scope)
                if issue:
                    issues.append(issue)
                else:
                    loaded_paths.append(path)
                if data:
                    config = _deep_merge(config, data)
                break

    return SettingsReport(settings=config, loaded_paths=loaded_paths, issues=issues)


def config_issues(project_path: str | None = None) -> list[ConfigIssue]:
    return load_report(project_path).issues


def load_settings(project_path: str | None = None) -> dict[str, Any]:
    return load_report(project_path).settings


def agent_flags(agent_id: str, project_path: str | None = None) -> list[str]:
    raw = load_settings(project_path).get("agent_flags", {})
    if not isinstance(raw, dict):
        return []
    value = raw.get(agent_id)
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        import shlex

        return shlex.split(value)
    return []


def model_for_agent(agent_id: str, project_path: str | None = None) -> str | None:
    raw = load_settings(project_path).get("models", {})
    if not isinstance(raw, dict):
        return None
    value = raw.get(agent_id)
    if not isinstance(value, str):
        return None
    model = value.strip()
    return model or None


def _agent_command_name(agent_id: str) -> str | None:
    try:
        from config import AGENTS
    except ImportError:
        return None
    agent = next((item for item in AGENTS if item.get("id") == agent_id), None)
    cmd = agent.get("cmd") if isinstance(agent, dict) else None
    return str(cmd) if cmd else None


def _json_model_values(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in _MODEL_JSON_KEYS and isinstance(item, str):
                found.append(item)
            found.extend(_json_model_values(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_json_model_values(item))
    elif isinstance(value, str):
        found.extend(_model_tokens(value))
    return found


def _model_tokens(text: str) -> list[str]:
    found: list[str] = []
    for match in _MODEL_TOKEN_RE.finditer(text):
        token = match.group(0).strip(" ,;:()[]{}<>\"'")
        if token and token.lower() not in {"--model", "model", "models"}:
            found.append(token)
    return found


def _split_model_choices(text: str) -> list[str]:
    found: list[str] = []
    for match in re.finditer(r"--model[^\n]*(?:\{([^}]+)\}|\[([^\]]+)\])", text):
        raw = match.group(1) or match.group(2) or ""
        for token in re.split(r"[,|]\s*|\s{2,}", raw):
            cleaned = token.strip(" ,;:()[]{}<>\"'")
            if cleaned:
                found.append(cleaned)
    return found


def _extract_models_from_cli_output(text: str, *, help_output: bool = False) -> list[str]:
    found: list[str] = []
    stripped = text.strip()
    if stripped and stripped[0] in "[{":
        try:
            found.extend(_json_model_values(json.loads(stripped)))
        except json.JSONDecodeError:
            pass

    found.extend(_split_model_choices(text))
    if help_output:
        return _unique_models(found)

    for line in text.splitlines():
        if "model" in line.lower() or _MODEL_TOKEN_RE.search(line):
            found.extend(_model_tokens(line))

    return _unique_models(found)


def _unique_models(found: list[str]) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()
    for item in found:
        model = str(item).strip()
        if not model or model.lower() in _MODEL_PLACEHOLDER_TOKENS:
            continue
        key = model.lower()
        if key not in seen:
            ordered.append(model)
            seen.add(key)
    return ordered


def _help_mentions_model_flag(text: str) -> bool:
    return bool(re.search(r"(?:^|\s)(?:-m,\s*)?--model(?:\s|=|$)", text))


@lru_cache(maxsize=16)
def _discover_cli_models(agent_id: str) -> tuple[str, ...]:
    command = _agent_command_name(agent_id)
    if not command:
        return ()
    command_path = shutil.which(command)
    if not command_path:
        return ()

    env = os.environ.copy()
    env.update({
        "NO_COLOR": "1",
        "CLICOLOR": "0",
        "TERM": "dumb",
    })

    found: list[str] = []
    supports_model_flag = False
    for args in _MODEL_DISCOVERY_COMMANDS:
        try:
            result = subprocess.run(
                [command_path, *args],
                capture_output=True,
                text=True,
                timeout=1.5,
                env=env,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        output = "\n".join(part for part in (result.stdout, result.stderr) if part)
        if not output:
            continue
        is_help = args == ("--help",)
        if is_help:
            supports_model_flag = _help_mentions_model_flag(output)
        elif result.returncode != 0:
            continue
        found.extend(_extract_models_from_cli_output(output, help_output=is_help))
        if found:
            break
        if is_help and supports_model_flag and agent_id in _FALLBACK_MODEL_CHOICES:
            break

    if not found and supports_model_flag:
        found.extend(_FALLBACK_MODEL_CHOICES.get(agent_id, ()))

    ordered: list[str] = []
    seen: set[str] = set()
    for model in found:
        key = model.lower()
        if key not in seen:
            ordered.append(model)
            seen.add(key)
    return tuple(ordered)


def available_models(agent_id: str, project_path: str | None = None) -> list[str]:
    models = list(_discover_cli_models(agent_id))
    configured = model_for_agent(agent_id, project_path)
    if configured and configured.lower() not in {model.lower() for model in models}:
        models.append(configured)
    return models


def preload_model_discovery(agent_ids: tuple[str, ...] | list[str] | None = None) -> None:
    ids = tuple(agent_ids or _MODEL_DISCOVERY_AGENT_IDS)
    for agent_id in ids:
        if agent_id in _PRELOADED_MODEL_AGENTS:
            continue
        _discover_cli_models(str(agent_id))
        _PRELOADED_MODEL_AGENTS.add(str(agent_id))


def hooks(event: str, project_path: str | None = None) -> list[str]:
    raw = load_settings(project_path).get("hooks", {})
    if not isinstance(raw, dict):
        return []
    value = raw.get(event)
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        return [value]
    return []


def prompt_templates(project_path: str | None = None) -> dict[str, str]:
    raw = load_settings(project_path).get("prompt_templates", {})
    if not isinstance(raw, dict):
        return {}
    return {
        str(key): str(value)
        for key, value in raw.items()
        if str(key).strip() and str(value).strip()
    }


def panes(project_path: str | None = None) -> list[dict[str, Any]]:
    raw = load_settings(project_path).get("panes", [])
    return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []


def privileged_mode(project_path: str | None = None) -> dict[str, Any]:
    raw = load_settings(project_path).get("privileged_mode", {})
    if not isinstance(raw, dict):
        return {"enabled": False, "agents": [], "audit": True}
    return raw


def privileged_agents(project_path: str | None = None) -> list[str]:
    pm = privileged_mode(project_path)
    if not pm.get("enabled"):
        return []
    agents = pm.get("agents", [])
    return list(agents) if isinstance(agents, list) else []


def default_agent(project_path: str | None = None) -> str:
    value = load_settings(project_path).get("default_agent", "claude")
    return str(value).strip() or "claude"


def auto_switch_on_create(project_path: str | None = None) -> bool:
    return bool(load_settings(project_path).get("auto_switch_on_create", True))


def refresh_interval(project_path: str | None = None) -> float | None:
    value = load_settings(project_path).get("refresh_interval", 1.5)
    if isinstance(value, str) and value.strip().lower() == "manual":
        return None
    try:
        interval = float(value)
    except (TypeError, ValueError):
        return 1.5
    return interval if interval > 0 else 1.5


def confirm_kill(project_path: str | None = None) -> bool:
    return bool(load_settings(project_path).get("confirm_kill", True))


def auto_sleep_after_hours(project_path: str | None = None) -> int | None:
    value = load_settings(project_path).get("auto_sleep_after_hours")
    if value is None:
        return None
    try:
        hours = int(value)
    except (TypeError, ValueError):
        return None
    return hours if hours > 0 else None


def _project_writable_config(project_path: str | None) -> Path:
    return Path(project_path or os.getcwd()).expanduser() / ".amux" / "config.json"


def _read_writable_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    fd, tmp = tempfile.mkstemp(
        prefix=".config.", suffix=".json", dir=str(path.parent), text=True
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def save_project_settings(project_path: str | None, patch: dict[str, Any]) -> None:
    path = _project_writable_config(project_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = _read_writable_config(path)
    existing.update(patch)
    _atomic_write_json(path, existing)


def save_models(project_path: str | None, models: dict[str, str]) -> None:
    save_project_settings(project_path, {
        "models": {
            str(agent): str(model)
            for agent, model in models.items()
            if str(agent).strip() and str(model).strip()
        },
    })


def save_behavior(
    project_path: str | None,
    default_agent_id: str,
    auto_switch: bool,
    refresh_value: float | None,
    kill_confirm: bool,
    auto_sleep_hours: int | None,
) -> None:
    save_project_settings(project_path, {
        "default_agent": str(default_agent_id),
        "auto_switch_on_create": bool(auto_switch),
        "refresh_interval": "manual" if refresh_value is None else float(refresh_value),
        "confirm_kill": bool(kill_confirm),
        "auto_sleep_after_hours": auto_sleep_hours,
    })


def save_privileged_mode(
    project_path: str | None,
    enabled: bool,
    agents: list[str],
    audit: bool,
) -> None:
    save_project_settings(project_path, {
        "privileged_mode": {
            "enabled": bool(enabled),
            "agents": list(agents),
            "audit": bool(audit),
        },
    })


def save_general_settings(
    project_path: str | None,
    models: dict[str, str],
    privileged_enabled: bool,
    privileged_agents: list[str],
    privileged_audit: bool,
    default_agent_id: str,
    auto_switch: bool,
    refresh_value: float | None,
    kill_confirm: bool,
    auto_sleep_hours: int | None,
) -> None:
    clean_models = {
        str(agent): str(model)
        for agent, model in models.items()
        if str(agent).strip() and str(model).strip()
    }
    save_project_settings(project_path, {
        "models": clean_models,
        "privileged_mode": {
            "enabled": bool(privileged_enabled),
            "agents": list(privileged_agents),
            "audit": bool(privileged_audit),
        },
        "default_agent": str(default_agent_id),
        "auto_switch_on_create": bool(auto_switch),
        "refresh_interval": "manual" if refresh_value is None else float(refresh_value),
        "confirm_kill": bool(kill_confirm),
        "auto_sleep_after_hours": auto_sleep_hours,
    })
