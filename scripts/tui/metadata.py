import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

STATE_VERSION = 1


def state_path(project_path: str | None = None) -> Path:
    root = Path(project_path or os.getcwd()).expanduser()
    return root / ".amux" / "state.json"


def empty_state() -> dict[str, Any]:
    return {
        "version": STATE_VERSION,
        "sessions": {},
    }


def load_state(project_path: str | None = None) -> dict[str, Any]:
    path = state_path(project_path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_state()

    if not isinstance(raw, dict):
        return empty_state()
    sessions = raw.get("sessions")
    if not isinstance(sessions, dict):
        raw["sessions"] = {}
    raw["version"] = STATE_VERSION
    return raw


def save_state(state: dict[str, Any], project_path: str | None = None) -> None:
    path = state_path(project_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    state["version"] = STATE_VERSION
    if not isinstance(state.get("sessions"), dict):
        state["sessions"] = {}

    data = json.dumps(state, indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=".state.",
        suffix=".json",
        dir=str(path.parent),
        text=True,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def session_metadata(
    session_name: str,
    project_path: str | None = None,
) -> dict[str, Any]:
    state = load_state(project_path)
    value = state["sessions"].get(session_name)
    return dict(value) if isinstance(value, dict) else {}


def update_session_metadata(
    session_name: str,
    patch: dict[str, Any],
    project_path: str | None = None,
) -> dict[str, Any]:
    state = load_state(project_path)
    sessions = state.setdefault("sessions", {})
    current = sessions.get(session_name)
    if not isinstance(current, dict):
        current = {}
    current.update(patch)
    current["updated_at"] = time.time()
    sessions[session_name] = current
    save_state(state, project_path)
    return dict(current)


def record_session(
    session_name: str,
    agent_id: str | None,
    project_path: str,
    *,
    source_agent_id: str | None = None,
    source_session_id: str | None = None,
    command: str | None = None,
) -> dict[str, Any]:
    existing = session_metadata(session_name, project_path)
    patch = {
        "name": session_name,
        "agent_id": agent_id,
        "project_path": project_path,
        "created_at": existing.get("created_at") or time.time(),
        "favorite": bool(existing.get("favorite", False)),
        "sleeping": bool(existing.get("sleeping", False)),
        "auto_retry": bool(existing.get("auto_retry", False)),
        "note": str(existing.get("note") or ""),
        "tags": existing.get("tags") if isinstance(existing.get("tags"), list) else [],
    }
    if source_agent_id:
        patch["source_agent_id"] = source_agent_id
    if source_session_id:
        patch["source_session_id"] = source_session_id
    if command:
        patch["command"] = command
    return update_session_metadata(session_name, patch, project_path)


def rename_session_metadata(
    old_name: str,
    new_name: str,
    project_path: str | None = None,
) -> None:
    state = load_state(project_path)
    sessions = state.setdefault("sessions", {})
    current = sessions.pop(old_name, None)
    if isinstance(current, dict):
        current["name"] = new_name
        current["updated_at"] = time.time()
        sessions[new_name] = current
        save_state(state, project_path)


def remove_session_metadata(
    session_name: str,
    project_path: str | None = None,
) -> None:
    state = load_state(project_path)
    sessions = state.setdefault("sessions", {})
    if session_name in sessions:
        del sessions[session_name]
        save_state(state, project_path)
