import json
import os
import re
import sqlite3
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
except ImportError:
    AIMessage = HumanMessage = SystemMessage = None


SUPPORTED_AGENTS = ("claude", "codex", "gemini")
RESUMABLE_AGENTS = ("claude", "codex")
PROMPT_ONLY_AGENTS = ("gemini",)


def _message_text(message: object) -> str:
    if isinstance(message, str):
        return message
    if isinstance(message, list):
        chunks = []
        for item in message:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict):
                text = item.get("text") or item.get("input_text") or item.get("output_text")
                if isinstance(text, str):
                    chunks.append(text)
        return "\n".join(chunks)
    return ""


def _clean_text(value: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", value).strip()


def looks_like_amux_ui_text(text: str) -> bool:
    head = "\n".join(_clean_text(text).splitlines()[:50]).upper()
    if "AMUX SESSIONS" not in head:
        return False
    if "IMPORTED TMUX TRANSCRIPT FROM" in head:
        return True

    markers = (
        "FILTER",
        "QUIT",
        "IMPORT / CLONE",
        "IMPORT TO",
        "CLONE NAME",
        "CONFIRM",
        "CANCEL",
        "COMMANDS",
    )
    return sum(1 for marker in markers if marker in head) >= 2


def _standard_message(role: str, content: str) -> dict[str, str]:
    return {"role": role, "content": _clean_text(content)}


def _to_langchain_message(message: dict[str, str]) -> Any:
    role = message["role"]
    content = message["content"]
    if role == "user" and HumanMessage:
        return HumanMessage(content=content)
    if role == "assistant" and AIMessage:
        return AIMessage(content=content)
    if role == "system" and SystemMessage:
        return SystemMessage(content=content)
    return message


def _from_langchain_message(message: Any) -> dict[str, str]:
    if isinstance(message, dict):
        return _standard_message(str(message.get("role") or ""), str(message.get("content") or ""))

    content = str(getattr(message, "content", "") or "")
    if HumanMessage and isinstance(message, HumanMessage):
        return _standard_message("user", content)
    if AIMessage and isinstance(message, AIMessage):
        return _standard_message("assistant", content)
    if SystemMessage and isinstance(message, SystemMessage):
        return _standard_message("system", content)

    role = str(getattr(message, "type", "") or getattr(message, "role", "") or "")
    if role == "human":
        role = "user"
    if role == "ai":
        role = "assistant"
    return _standard_message(role, content)


def _normalize_standard(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    normalized = []
    for message in messages:
        role = str(message.get("role") or "").strip()
        content = _clean_text(str(message.get("content") or ""))
        if role not in ("system", "user", "assistant") or not content:
            continue
        if looks_like_amux_ui_text(content):
            continue
        normalized.append(_from_langchain_message(_to_langchain_message({
            "role": role,
            "content": content,
        })))
    return normalized


def standard_messages_from_text(text: str, source_name: str) -> list[dict[str, str]]:
    cleaned = _clean_text(text)
    if not cleaned or looks_like_amux_ui_text(cleaned):
        return []
    return _normalize_standard([_standard_message(
        "user",
        f"Imported tmux transcript from {source_name}:\n\n{cleaned}",
    )])


def _read_claude_standard(path: Path) -> list[dict[str, str]]:
    messages = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue

            role = str(event.get("type") or "")
            if role not in ("system", "user", "assistant"):
                continue
            payload = event.get("message")
            if isinstance(payload, dict):
                content = _message_text(payload.get("content"))
            else:
                content = _message_text(event.get("content"))
            if content:
                messages.append(_standard_message(role, content))
    return _normalize_standard(messages)


def _read_codex_standard(path: Path) -> list[dict[str, str]]:
    messages = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") != "response_item":
                continue
            payload = event.get("payload")
            if not isinstance(payload, dict) or payload.get("type") != "message":
                continue
            role = payload.get("role")
            if role not in ("user", "assistant", "system"):
                continue
            content = _message_text(payload.get("content"))
            if content and not content.lstrip().startswith("<environment_context>"):
                messages.append(_standard_message(str(role), content))
    return _normalize_standard(messages)


def _read_standard(source_agent_id: str, source_path: Path) -> list[dict[str, str]]:
    if source_agent_id == "claude":
        return _read_claude_standard(source_path)
    if source_agent_id == "codex":
        return _read_codex_standard(source_path)
    raise ValueError(f"{source_agent_id} import is not supported yet")


def read_standard_history(source_agent_id: str, source_path: str) -> list[dict[str, str]]:
    if source_agent_id not in SUPPORTED_AGENTS:
        raise ValueError(f"{source_agent_id} import is not supported yet")
    return _read_standard(source_agent_id, Path(source_path))


def prompt_from_standard(
    messages: list[dict[str, str]],
    session_name: str,
    source_agent_id: str,
    dest_agent_id: str,
) -> str:
    normalized = _normalize_standard(messages)
    if not normalized:
        raise ValueError("No importable messages found")
    source = source_agent_id.capitalize() if source_agent_id else "source"
    dest = dest_agent_id.capitalize() if dest_agent_id else "destination"
    parts = [
        f"Imported context from {source} session {session_name}.",
        f"Continue this work in {dest}.",
        "",
        "Conversation so far:",
    ]
    for message in normalized:
        role = message["role"].upper()
        parts.extend(["", f"{role}:", message["content"]])
    return _clean_text("\n".join(parts))


def _claude_project_key(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "-", path)


def _claude_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _claude_common_event(
    session_id: str,
    project_path: str,
    timestamp: str,
    parent_uuid: str | None,
) -> dict[str, Any]:
    return {
        "parentUuid": parent_uuid,
        "isSidechain": False,
        "timestamp": timestamp,
        "userType": "external",
        "entrypoint": "cli",
        "cwd": project_path,
        "sessionId": session_id,
        "version": os.environ.get("CLAUDE_CODE_VERSION", "unknown"),
        "gitBranch": "",
    }


def _claude_user_event(
    session_id: str,
    project_path: str,
    timestamp: str,
    parent_uuid: str | None,
    content: str,
) -> dict[str, Any]:
    event_uuid = str(uuid.uuid4())
    event = _claude_common_event(session_id, project_path, timestamp, parent_uuid)
    event.update({
        "promptId": str(uuid.uuid4()),
        "type": "user",
        "message": {
            "role": "user",
            "content": content,
        },
        "uuid": event_uuid,
        "permissionMode": "default",
        "promptSource": "typed",
    })
    return event


def _claude_assistant_event(
    session_id: str,
    project_path: str,
    timestamp: str,
    parent_uuid: str | None,
    content: str,
) -> dict[str, Any]:
    event_uuid = str(uuid.uuid4())
    event = _claude_common_event(session_id, project_path, timestamp, parent_uuid)
    event.update({
        "type": "assistant",
        "uuid": event_uuid,
        "requestId": f"req_{uuid.uuid4().hex}",
        "message": {
            "model": os.environ.get("CLAUDE_CODE_MODEL", "claude-sonnet-4-6"),
            "id": f"msg_{uuid.uuid4().hex}",
            "type": "message",
            "role": "assistant",
            "content": [{"type": "text", "text": content}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "stop_details": None,
            "usage": {
                "input_tokens": 0,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
                "output_tokens": 0,
                "server_tool_use": {"web_search_requests": 0, "web_fetch_requests": 0},
                "service_tier": "standard",
            },
            "diagnostics": None,
        },
    })
    return event


def _write_claude_standard(
    messages: list[dict[str, str]],
    session_name: str,
    project_path: str,
) -> tuple[str, Path]:
    session_id = str(uuid.uuid4())
    project_dir = Path.home() / ".claude" / "projects" / _claude_project_key(project_path)
    project_dir.mkdir(parents=True, exist_ok=True)
    project_dir.chmod(0o700)
    path = project_dir / f"{session_id}.jsonl"
    parent_uuid = None
    now = _claude_timestamp()
    last_user_message = _first_user_message(messages, session_name)

    with path.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps({
            "type": "custom-title",
            "customTitle": session_name,
            "sessionId": session_id,
        }, ensure_ascii=False, separators=(",", ":")) + "\n")
        handle.write(json.dumps({
            "type": "agent-name",
            "agentName": session_name,
            "sessionId": session_id,
        }, ensure_ascii=False, separators=(",", ":")) + "\n")
        handle.write(json.dumps({
            "type": "mode",
            "mode": "normal",
            "sessionId": session_id,
        }, ensure_ascii=False, separators=(",", ":")) + "\n")
        handle.write(json.dumps({
            "type": "permission-mode",
            "permissionMode": "default",
            "sessionId": session_id,
        }, ensure_ascii=False, separators=(",", ":")) + "\n")

        for message in messages:
            role = message["role"]
            content = message["content"]
            if role == "assistant":
                event = _claude_assistant_event(
                    session_id, project_path, now, parent_uuid, content,
                )
            else:
                if role == "system":
                    content = f"System context:\n\n{content}"
                event = _claude_user_event(
                    session_id, project_path, now, parent_uuid, content,
                )
            handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
            parent_uuid = event["uuid"]

        handle.write(json.dumps({
            "type": "last-prompt",
            "lastPrompt": last_user_message,
            "leafUuid": parent_uuid,
            "sessionId": session_id,
        }, ensure_ascii=False, separators=(",", ":")) + "\n")

    path.chmod(0o600)

    return session_id, path


def _codex_content(role: str, text: str) -> list[dict[str, str]]:
    content_type = "output_text" if role == "assistant" else "input_text"
    return [{"type": content_type, "text": text}]


def _codex_response_item_event(message: dict[str, str], timestamp: str) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": "message",
        "role": message["role"],
        "content": _codex_content(message["role"], message["content"]),
    }
    if message["role"] == "assistant":
        payload["phase"] = "final_answer"
    return {
        "timestamp": timestamp,
        "type": "response_item",
        "payload": payload,
    }


def _codex_display_event(message: dict[str, str], timestamp: str) -> dict[str, Any] | None:
    role = message["role"]
    content = message["content"]
    if role == "user":
        return {
            "timestamp": timestamp,
            "type": "event_msg",
            "payload": {
                "type": "user_message",
                "message": content,
                "images": [],
                "local_images": [],
                "text_elements": [],
            },
        }
    if role == "assistant":
        return {
            "timestamp": timestamp,
            "type": "event_msg",
            "payload": {
                "type": "agent_message",
                "message": content,
                "phase": "final_answer",
                "memory_citation": None,
            },
        }
    return None


def _first_user_message(messages: list[dict[str, str]], fallback: str) -> str:
    for message in messages:
        if message.get("role") == "user" and message.get("content"):
            return str(message["content"]).strip()[:1000]
    return fallback


def _codex_event_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _codex_filename_timestamp(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.strftime("%Y-%m-%dT%H-%M-%S")


def _uuid7_like() -> str:
    timestamp_ms = int(time.time() * 1000)
    random_bytes = bytearray(os.urandom(10))
    value = (timestamp_ms << 80) | int.from_bytes(random_bytes, "big")
    value &= ~(0xF << 76)
    value |= 0x7 << 76
    value &= ~(0x3 << 62)
    value |= 0x2 << 62
    raw = f"{value:032x}"
    return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"


def _codex_time_values(timestamp: str) -> tuple[int, int]:
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    seconds = int(parsed.timestamp())
    millis = int(parsed.timestamp() * 1000)
    return seconds, millis


def _codex_sandbox_policy(project_path: str) -> str:
    return json.dumps({
        "type": "managed",
        "file_system": {
            "type": "restricted",
            "entries": [
                {"path": {"type": "special", "value": {"kind": "root"}}, "access": "read"},
                {"path": {"type": "path", "path": project_path}, "access": "write"},
                {"path": {"type": "special", "value": {"kind": "slash_tmp"}}, "access": "write"},
                {"path": {"type": "special", "value": {"kind": "tmpdir"}}, "access": "write"},
            ],
        },
        "network": "restricted",
    }, separators=(",", ":"))


def _codex_cli_version() -> str:
    try:
        result = subprocess.run(
            ["codex", "--version"],
            capture_output=True,
            text=True,
        )
    except OSError:
        return "0.139.0"
    if result.returncode != 0:
        return "0.139.0"
    output = (result.stdout or result.stderr or "").strip()
    if not output:
        return "0.139.0"
    match = re.search(r"(\d+\.\d+\.\d+)", output)
    return match.group(1) if match else output


def _codex_base_instructions() -> dict[str, str]:
    sessions_dir = Path.home() / ".codex" / "sessions"
    try:
        paths = sorted(
            sessions_dir.glob("**/*.jsonl"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        paths = []

    for path in paths[:50]:
        try:
            with path.open("r", encoding="utf-8") as handle:
                first_line = handle.readline()
            event = json.loads(first_line)
        except (OSError, json.JSONDecodeError):
            continue
        payload = event.get("payload")
        if not isinstance(payload, dict):
            continue
        instructions = payload.get("base_instructions")
        if isinstance(instructions, dict) and isinstance(instructions.get("text"), str):
            return {"text": instructions["text"]}

    return {"text": "You are Codex, a coding agent."}


def _git_value(project_path: str, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", project_path, *args],
            capture_output=True,
            text=True,
        )
    except OSError:
        return ""
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def _codex_git_metadata(project_path: str) -> dict[str, str]:
    return {
        "commit_hash": _git_value(project_path, "rev-parse", "HEAD"),
        "branch": _git_value(project_path, "rev-parse", "--abbrev-ref", "HEAD"),
        "repository_url": _git_value(project_path, "config", "--get", "remote.origin.url"),
    }


def _register_codex_thread(
    session_id: str,
    rollout_path: Path,
    timestamp: str,
    session_name: str,
    project_path: str,
    first_user_message: str,
) -> None:
    db_path = Path.home() / ".codex" / "state_5.sqlite"
    if not db_path.exists():
        return

    created_at, created_at_ms = _codex_time_values(timestamp)
    title = session_name or first_user_message[:80] or session_id[:8]
    preview = first_user_message or title
    conn = None
    try:
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            """
            INSERT OR REPLACE INTO threads (
                id, rollout_path, created_at, updated_at, source, model_provider,
                cwd, title, sandbox_policy, approval_mode, has_user_event,
                cli_version, first_user_message, memory_mode, created_at_ms,
                updated_at_ms, thread_source, preview
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                str(rollout_path),
                created_at,
                created_at,
                "cli",
                "openai",
                project_path,
                title,
                _codex_sandbox_policy(project_path),
                "on-request",
                1 if first_user_message else 0,
                _codex_cli_version(),
                first_user_message,
                "enabled",
                created_at_ms,
                created_at_ms,
                "user",
                preview,
            ),
        )
        conn.commit()
    except sqlite3.Error as exc:
        raise OSError(f"Failed to register Codex thread: {exc}") from exc
    finally:
        if conn is not None:
            conn.close()


def _write_codex_standard(
    messages: list[dict[str, str]],
    session_name: str,
    project_path: str,
) -> tuple[str, Path]:
    session_id = _uuid7_like()
    today = time.strftime("%Y/%m/%d")
    sessions_dir = Path.home() / ".codex" / "sessions" / today
    sessions_dir.mkdir(parents=True, exist_ok=True)
    timestamp = _codex_event_timestamp()
    path = sessions_dir / f"rollout-{_codex_filename_timestamp(timestamp)}-{session_id}.jsonl"

    with path.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps({
            "timestamp": timestamp,
            "type": "session_meta",
            "payload": {
                "id": session_id,
                "timestamp": timestamp,
                "cwd": project_path,
                "originator": "codex-tui",
                "cli_version": _codex_cli_version(),
                "source": "cli",
                "thread_source": "user",
                "model_provider": "openai",
                "base_instructions": _codex_base_instructions(),
                "git": _codex_git_metadata(project_path),
            },
        }, ensure_ascii=False, separators=(",", ":")) + "\n")
        for message in messages:
            if message["role"] == "assistant":
                display_event = _codex_display_event(message, timestamp)
                if display_event:
                    handle.write(
                        json.dumps(
                            display_event,
                            ensure_ascii=False,
                            separators=(",", ":"),
                        ) + "\n"
                    )
                handle.write(
                    json.dumps(
                        _codex_response_item_event(message, timestamp),
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ) + "\n"
                )
                continue

            handle.write(
                json.dumps(
                    _codex_response_item_event(message, timestamp),
                    ensure_ascii=False,
                    separators=(",", ":"),
                ) + "\n"
            )
            display_event = _codex_display_event(message, timestamp)
            if display_event:
                handle.write(
                    json.dumps(
                        display_event,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ) + "\n"
                )

    index_path = Path.home() / ".codex" / "session_index.jsonl"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    with index_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({
            "id": session_id,
            "thread_name": session_name,
            "updated_at": timestamp,
        }, ensure_ascii=False, separators=(",", ":")) + "\n")

    _register_codex_thread(
        session_id,
        path,
        timestamp,
        session_name,
        project_path,
        _first_user_message(messages, session_name),
    )

    return session_id, path


def convert_history(
    source_agent_id: str,
    source_path: str,
    dest_agent_id: str,
    session_name: str,
    project_path: str,
) -> tuple[str, Path]:
    if source_agent_id not in SUPPORTED_AGENTS:
        raise ValueError(f"{source_agent_id} import is not supported yet")
    if dest_agent_id not in SUPPORTED_AGENTS:
        raise ValueError(f"{dest_agent_id} import is not supported yet")
    if source_agent_id == dest_agent_id:
        raise ValueError("Source and destination agents must differ")

    messages = _read_standard(source_agent_id, Path(source_path))
    if not messages:
        raise ValueError("No importable messages found in session history")

    if dest_agent_id == "claude":
        return _write_claude_standard(messages, session_name, project_path)
    if dest_agent_id == "gemini":
        raise ValueError("Gemini imports launch from an imported prompt instead of native resume history")
    return _write_codex_standard(messages, session_name, project_path)


def create_history_from_standard(
    messages: list[dict[str, str]],
    dest_agent_id: str,
    session_name: str,
    project_path: str,
) -> tuple[str, Path]:
    normalized = _normalize_standard(messages)
    if not normalized:
        raise ValueError("No importable messages found")
    if dest_agent_id == "claude":
        return _write_claude_standard(normalized, session_name, project_path)
    if dest_agent_id == "codex":
        return _write_codex_standard(normalized, session_name, project_path)
    if dest_agent_id == "gemini":
        raise ValueError("Gemini imports launch from an imported prompt instead of native resume history")
    raise ValueError(f"{dest_agent_id} import is not supported yet")


def clone_history(
    source_agent_id: str,
    source_path: str,
    session_name: str,
    project_path: str,
) -> tuple[str, Path]:
    if source_agent_id not in SUPPORTED_AGENTS:
        raise ValueError(f"{source_agent_id} clone is not supported yet")
    messages = _read_standard(source_agent_id, Path(source_path))
    return create_history_from_standard(messages, source_agent_id, session_name, project_path)
