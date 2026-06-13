import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import metadata
import settings
import history_conversion
from config import AGENTS, AI_KEYWORDS

_SEARCH_TEXT_LIMIT = 100_000
_GIT_CACHE_TTL = 5.0
_GIT_CACHE: dict[str, tuple[float, dict]] = {}


def _tmux_args(args: tuple[str, ...]) -> list[str]:
    if args and args[0] == "tmux":
        args = args[1:]
    command = ["tmux"]
    socket = os.environ.get("AMUX_TMUX_SOCKET")
    if socket:
        command.extend(["-S", socket])
    command.extend(args)
    return command


def _read(*args: str) -> str:
    if args and args[0] == "tmux":
        return subprocess.check_output(_tmux_args(args), text=True)
    return subprocess.check_output(list(args), text=True)


def _run(*args: str) -> tuple[bool, str]:
    try:
        result = subprocess.run(_tmux_args(args), capture_output=True, text=True)
    except OSError as exc:
        return False, str(exc)

    if result.returncode == 0:
        return True, result.stdout.strip()

    msg = result.stderr.strip() or result.stdout.strip()
    if not msg:
        msg = f"{args[0]} exited with status {result.returncode}"
    return False, msg


# ── Process-tree helpers ───────────────────────────────────────────────────────

def get_ps_tree() -> list[tuple[str, str]]:
    """Return (ppid, args) pairs from a single `ps` call shared across all sessions."""
    try:
        output = _read("ps", "-ao", "ppid,args")
        pairs: list[tuple[str, str]] = []
        for line in output.strip().split("\n")[1:]:   # skip header
            parts = line.strip().split(None, 1)
            if len(parts) == 2:
                pairs.append((parts[0], parts[1]))
        return pairs
    except Exception:
        return []


def _process_rows() -> list[dict[str, str]]:
    try:
        output = subprocess.check_output(
            ["ps", "-ao", "pid=,ppid=,stat=,comm=,args="],
            text=True,
        )
    except Exception:
        return []

    rows = []
    for line in output.splitlines():
        parts = line.strip().split(None, 4)
        if len(parts) < 5:
            continue
        pid, ppid, stat, comm, args = parts
        rows.append({
            "pid": pid,
            "ppid": ppid,
            "stat": stat,
            "comm": comm,
            "args": args,
        })
    return rows


def _descendant_processes(root_pid: str, rows: list[dict[str, str]]) -> list[dict[str, str]]:
    children: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        children.setdefault(row["ppid"], []).append(row)

    descendants = []
    stack = list(children.get(str(root_pid), []))
    while stack:
        row = stack.pop(0)
        descendants.append(row)
        stack.extend(children.get(row["pid"], []))
    return descendants


def get_session_type(session_name: str, ps_tree: list[tuple[str, str]]) -> str | None:
    try:
        win_output = _read(
            "tmux", "list-windows", "-t", session_name, "-F", "#{window_name}"
        ).lower()
        for kw, kind in AI_KEYWORDS.items():
            if kw in win_output:
                return kind

        pane_pids = set(
            _read("tmux", "list-panes", "-t", session_name, "-F", "#{pane_pid}")
            .strip()
            .split("\n")
        )
        pane_pids.discard("")

        for ppid, args in ps_tree:
            # Bug fix: exact PPID field match (avoids "1" matching "10", "12", etc.)
            if ppid not in pane_pids:
                continue
            lower_args = args.lower()
            for kw, kind in AI_KEYWORDS.items():
                if kw in lower_args:
                    return kind

        return None
    except Exception:
        return None


# ── Session queries ────────────────────────────────────────────────────────────

def get_current_session() -> str:
    return _read("tmux", "display-message", "-p", "#{session_name}").strip()


def get_sessions() -> list[dict]:
    try:
        current = get_current_session()
        output  = _read(
            "tmux", "list-sessions", "-F",
            "#{session_name}\t#{session_attached}\t#{@amux_internal}",
        )
        ps_tree = get_ps_tree()   # one ps call shared by all sessions
        project_path = _project_pane_path()
        saved_sessions = {}
        if project_path:
            saved_sessions = metadata.load_state(project_path).get("sessions", {})
        sessions = []
        for line in output.strip().split("\n"):
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            name = parts[0]
            is_internal = len(parts) >= 3 and parts[2] == "1"
            if is_internal:
                continue
            saved = saved_sessions.get(name, {})
            if not isinstance(saved, dict):
                saved = {}
            detected_type = get_session_type(name, ps_tree)
            saved_project_path = saved.get("project_path")
            session = {
                "name":       name,
                "attached":   parts[1] == "1",
                "is_current": name == current,
                "type":       detected_type or saved.get("agent_id"),
                "note":       str(saved.get("note") or ""),
                "tags":       saved.get("tags") if isinstance(saved.get("tags"), list) else [],
                "favorite":   bool(saved.get("favorite", False)),
                "sleeping":   bool(saved.get("sleeping", False)),
                "auto_retry": bool(saved.get("auto_retry", False)),
                "project_path": saved_project_path,
                "source_agent_id": saved.get("source_agent_id"),
                "source_session_id": saved.get("source_session_id"),
                "command": saved.get("command"),
            }
            session.update(_git_context(str(saved_project_path or "")))
            session.update(_session_activity_context(name))
            sessions.append(session)
        for index, session in enumerate(sessions):
            session["_order"] = index
        sessions.sort(key=lambda session: (
            bool(session.get("sleeping")),
            not bool(session.get("favorite")),
            session.get("_order", 0),
        ))
        for session in sessions:
            session.pop("_order", None)
        return sessions
    except Exception:
        return []


# ── Session mutations ─────────────────────────────────────────────────────────

def detach_client() -> tuple[bool, str]:
    return _run("tmux", "detach-client")

def switch_session(name: str) -> tuple[bool, str]:
    _resize_session_to_current_window(name)
    return _run("tmux", "switch-client", "-t", name)


def _hook_env(session_name: str, agent_id: str | None, project_path: str) -> dict[str, str]:
    env = os.environ.copy()
    env.update({
        "AMUX_SESSION_NAME": session_name,
        "AMUX_AGENT_ID": agent_id or "",
        "AMUX_PROJECT_PATH": project_path,
    })
    return env


def _run_hooks(
    event: str,
    session_name: str,
    agent_id: str | None,
    project_path: str | None,
) -> tuple[bool, str]:
    if not project_path:
        return True, ""

    for command in settings.hooks(event, project_path):
        result = subprocess.run(
            command,
            cwd=project_path,
            env=_hook_env(session_name, agent_id, project_path),
            shell=True,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            msg = result.stderr.strip() or result.stdout.strip()
            return False, msg or f"{event} hook failed"
    return True, ""


def _git_context(path: str | None) -> dict:
    if not path or not os.path.isdir(path):
        return {}

    now = time.time()
    cached = _GIT_CACHE.get(path)
    if cached and now - cached[0] < _GIT_CACHE_TTL:
        return dict(cached[1])

    try:
        branch = subprocess.check_output(
            ["git", "-C", path, "rev-parse", "--abbrev-ref", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=1,
        ).strip()
        status = subprocess.check_output(
            ["git", "-C", path, "status", "--porcelain"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=1,
        )
    except Exception:
        context = {}
    else:
        context = {
            "git_branch": branch,
            "git_dirty": bool(status.strip()),
        }

    _GIT_CACHE[path] = (now, context)
    return dict(context)


def _session_activity_context(session_name: str) -> dict:
    try:
        raw = _read("tmux", "list-windows", "-t", session_name, "-F", "#{window_activity}")
        values = [float(line.strip()) for line in raw.splitlines() if line.strip()]
    except Exception:
        return {}
    if not values:
        return {}

    last_activity = max(values)
    age = max(0, time.time() - last_activity)
    if age < 60:
        state = "active"
    elif age > 900:
        state = "stale"
    else:
        state = "idle"
    return {
        "last_activity_at": last_activity,
        "activity_state": state,
    }


def _looks_like_amux_ui_transcript(text: str) -> bool:
    if history_conversion.looks_like_amux_ui_text(text):
        return True
    head = "\n".join(text.splitlines()[:30]).upper()
    if "IMPORT TO" in head and "CONFIRM" in head and "CANCEL" in head:
        return True
    if "IMPORT / CLONE" in head and (
        "DESTINATION" in head
        or "CLONE NAME" in head
        or "CHOOSE IMPORT" in head
    ):
        return True
    return False


def _capture_session_text(session_name: str) -> str:
    targets: list[str] = []
    try:
        raw = _read(
            "tmux",
            "list-panes",
            "-t",
            f"{session_name}:",
            "-F",
            "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_current_command}",
        )
        panes = []
        for line in raw.splitlines():
            parts = line.split("\t")
            if len(parts) < 4:
                parts.extend([""] * (4 - len(parts)))
            pane_id, is_sidebar, is_active, command = parts[:4]
            if pane_id and is_sidebar != "1":
                panes.append({
                    "id": pane_id,
                    "active": is_active == "1",
                    "command": command.lower(),
                })
        targets = [
            pane["id"]
            for pane in panes
            if pane["active"] and pane["command"] not in {"python", "python3"}
        ]
        targets.extend([
            pane["id"]
            for pane in panes
            if pane["id"] not in targets and pane["command"] not in {"python", "python3"}
        ])
        targets.extend([
            pane["id"]
            for pane in panes
            if pane["id"] not in targets
        ])
    except Exception:
        targets = [f"{session_name}:"]

    for target in targets:
        try:
            text = _read("tmux", "capture-pane", "-t", target, "-p", "-S", "-").strip()
        except Exception:
            continue
        if text and not _looks_like_amux_ui_transcript(text):
            return text
    return ""


def kill_session(name: str) -> tuple[bool, str]:
    project_path = _project_pane_path()
    agent_id = None
    if project_path:
        saved = metadata.session_metadata(name, project_path)
        agent_id = str(saved.get("agent_id") or "") or None
    ok, msg = _run_hooks("pre_kill", name, agent_id, project_path)
    if not ok:
        return False, msg

    ok, msg = _run("tmux", "kill-session", "-t", name)
    if ok and project_path:
        try:
            metadata.remove_session_metadata(name, project_path)
        except OSError:
            pass
    return ok, msg


def rename_session(old_name: str, new_name: str) -> tuple[bool, str]:
    project_path = _project_pane_path()
    ok, msg = _run("tmux", "rename-session", "-t", old_name, new_name)
    if ok and project_path:
        try:
            metadata.rename_session_metadata(old_name, new_name, project_path)
        except OSError:
            pass
    return ok, msg


def _current_window_size() -> tuple[str, str] | None:
    try:
        raw = _read("tmux", "display-message", "-p", "#{window_width} #{window_height}")
        width, height = raw.strip().split()
        if int(width) <= 0 or int(height) <= 0:
            return None
        return width, height
    except Exception:
        return None


def _current_window_size_flags() -> list[str]:
    size = _current_window_size()
    if not size:
        return []
    width, height = size
    return ["-x", width, "-y", height]


def _current_pane_path() -> str | None:
    try:
        raw = _read("tmux", "display-message", "-p", "#{pane_current_path}")
        path = raw.strip()
        if path and os.path.isdir(path):
            return path
    except Exception:
        return None
    return None


def _project_pane_path() -> str | None:
    try:
        window_id = _read("tmux", "display-message", "-p", "#{window_id}").strip()
        raw = _read(
            "tmux",
            "list-panes",
            "-t",
            window_id,
            "-F",
            "#{@amux_sidebar}\t#{pane_current_path}",
        )
    except Exception:
        return _current_pane_path()

    for line in raw.splitlines():
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        is_sidebar, path = parts
        if is_sidebar != "1" and path and os.path.isdir(path):
            return path

    return _current_pane_path()


def _current_start_directory_flags() -> list[str]:
    path = _project_pane_path()
    if not path:
        return []
    return ["-c", path]


def _resize_session_to_current_window(name: str) -> None:
    size = _current_window_size()
    if not size:
        return
    width, height = size
    _run("tmux", "resize-window", "-t", f"{name}:", "-x", width, "-y", height)


def expand_current_pane_for_picker(
    max_width: int = 90,
    right_margin: int = 20,
) -> tuple[str, int, int] | None:
    try:
        raw = _read(
            "tmux",
            "display-message",
            "-p",
            "#{pane_id}\t#{pane_width}\t#{window_width}",
        )
        pane_id, old_width_raw, window_width_raw = raw.strip().split("\t")
        old_width = int(old_width_raw)
        window_width = int(window_width_raw)
    except Exception:
        return None

    target_width = min(max_width, max(1, window_width - right_margin))
    if not pane_id or old_width <= 0 or target_width <= old_width:
        return None

    ok, _ = _run("tmux", "resize-pane", "-t", pane_id, "-x", str(target_width))
    if not ok:
        return None
    return pane_id, old_width, target_width


def restore_pane_width(state: tuple[str, int, int] | None) -> None:
    if not state:
        return

    pane_id, width = state[0], state[1]
    if not pane_id or width <= 0:
        return
    _run("tmux", "resize-pane", "-t", pane_id, "-x", str(width))


def _send_command(pane_id: str, command: str) -> tuple[bool, str]:
    ok, msg = _run("tmux", "send-keys", "-t", pane_id, "-l", command)
    if not ok:
        return ok, msg
    return _run("tmux", "send-keys", "-t", pane_id, "Enter")


def _new_shell_session(name: str) -> tuple[bool, str]:
    return _run(
        "tmux",
        "new-session",
        "-d",
        "-s",
        name,
        *_current_window_size_flags(),
        *_current_start_directory_flags(),
        "-P",
        "-F",
        "#{pane_id}",
    )


def _new_shell_session_at_path(name: str, path: str) -> tuple[bool, str]:
    return _run(
        "tmux",
        "new-session",
        "-d",
        "-s",
        name,
        *_current_window_size_flags(),
        "-c",
        path,
        "-P",
        "-F",
        "#{pane_id}",
    )


_PRIVILEGED_FLAGS: dict[str, list[str]] = {
    "claude": ["--dangerously-skip-permissions"],
    "codex":  ["--yolo"],
}


def _agent_command(
    command_path: str,
    agent_id: str,
    session_name: str,
    initial_prompt: str | None = None,
    project_path: str | None = None,
) -> str:
    launch_path = command_path
    if (
        agent_id == "claude"
        and project_path
        and metadata.session_metadata(session_name, project_path).get("auto_retry")
    ):
        launch_path = "claude"

    args = [launch_path]
    model = settings.model_for_agent(agent_id, project_path)
    if model:
        args.extend(["--model", model])
    args.extend(settings.agent_flags(agent_id, project_path))

    for flag in _PRIVILEGED_FLAGS.get(agent_id, []):
        if agent_id in settings.privileged_agents(project_path) and flag not in args:
            args.append(flag)
    if agent_id == "claude":
        args.extend(["-n", session_name])
        if initial_prompt:
            args.append(initial_prompt)
    elif agent_id == "codex":
        if initial_prompt:
            args.append(initial_prompt)
    elif agent_id == "gemini":
        if initial_prompt:
            args.extend(["--prompt-interactive", initial_prompt])
    elif agent_id == "devin":
        if initial_prompt:
            args.extend(["--", initial_prompt])
    elif agent_id == "opencode":
        args.append(session_name)
        if initial_prompt:
            args.append(initial_prompt)
    return shlex.join(args)


def _agent_placeholder_command(agent_id: str, project_path: str | None) -> str:
    agent = next((a for a in AGENTS if a["id"] == agent_id), None)
    if not agent or not agent["cmd"]:
        return os.environ.get("SHELL", "sh")
    command_path = shutil.which(agent["cmd"]) or agent["cmd"]
    return shlex.join([command_path, *settings.agent_flags(agent_id, project_path)])


def _pane_command(command: str, agent_id: str, project_path: str | None) -> str:
    return command.replace("<agent>", _agent_placeholder_command(agent_id, project_path))


def _apply_configured_panes(
    session_name: str,
    agent_id: str,
    project_path: str | None,
) -> tuple[bool, str]:
    if not project_path:
        return True, ""

    for pane in settings.panes(project_path):
        args = ["tmux", "split-window", "-d", "-t", f"{session_name}:"]
        split = str(pane.get("split") or "").lower()
        if split == "vertical":
            args.append("-v")
        else:
            args.append("-h")

        size = pane.get("size")
        percentage = pane.get("percentage")
        if isinstance(size, int) and size > 0:
            args.extend(["-l", str(size)])
        elif isinstance(percentage, int) and 0 < percentage <= 100:
            args.extend(["-p", str(percentage)])

        args.extend(["-c", project_path, "-P", "-F", "#{pane_id}"])
        command = str(pane.get("command") or "").strip()
        if command:
            args.append(_pane_command(command, agent_id, project_path))

        ok, pane_or_error = _run(*args)
        if not ok:
            return False, pane_or_error
        pane_id = pane_or_error.strip()
        if pane.get("focus") and pane_id:
            _run("tmux", "select-pane", "-t", pane_id)
        if pane.get("zoom") and pane_id:
            _run("tmux", "resize-pane", "-Z", "-t", pane_id)

    return True, ""


def create_agentic_session(
    name: str,
    agent_id: str,
    initial_prompt: str | None = None,
) -> tuple[bool, str]:
    agent = next((a for a in AGENTS if a["id"] == agent_id), None)
    if not agent:
        return False, f"Unknown agent: {agent_id}"

    project_path = _project_pane_path()
    config_path = project_path or os.getcwd()
    command_path = None
    if agent["cmd"]:
        command_path = shutil.which(agent["cmd"])
        if not command_path:
            return False, f"Agent command not found: {agent['cmd']}"

    ok, pane_or_error = _new_shell_session(name)
    if not ok:
        return False, pane_or_error

    if not command_path:
        if project_path:
            try:
                metadata.record_session(
                    name,
                    agent_id,
                    project_path,
                    source_agent_id=agent_id,
                )
            except OSError:
                pass
            ok, msg = _apply_configured_panes(name, agent_id, project_path)
            if not ok:
                return False, msg
        ok, msg = _run_hooks("post_create", name, agent_id, project_path)
        if not ok:
            return False, msg
        return True, ""

    # Start the agent from the shell instead of using it as tmux's initial
    # command. If the agent exits immediately, the tmux session stays open.
    command = _agent_command(command_path, agent_id, name, initial_prompt, config_path)
    ok, msg = _send_command(pane_or_error, command)
    if ok and project_path:
        try:
            metadata.record_session(
                name,
                agent_id,
                project_path,
                source_agent_id=agent_id,
                command=command,
            )
        except OSError:
            pass
        ok, msg = _apply_configured_panes(name, agent_id, project_path)
        if not ok:
            return False, msg
        ok, msg = _run_hooks("post_create", name, agent_id, project_path)
    if ok:
        _write_audit_log(name, agent_id, config_path)
    return ok, msg


def _write_audit_log(session_name: str, agent_id: str, project_path: str | None) -> None:
    pm = settings.privileged_mode(project_path)
    if not pm.get("audit"):
        return
    privileged = agent_id in settings.privileged_agents(project_path)
    mode = "PRIVILEGED" if privileged else "NORMAL"
    flags = " ".join(_PRIVILEGED_FLAGS.get(agent_id, [])) if privileged else ""
    import datetime
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = f"{ts}  {mode:<10}  agent={agent_id}  session={session_name}  flags={flags}\n"
    if not project_path:
        return
    log_path = Path(project_path) / ".amux" / "audit.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(line)
    except OSError:
        pass


# ── Saved agent-session queries ──────────────────────────────────────────────

def _current_scope_path() -> str:
    return _project_pane_path() or os.getcwd()


def current_project_path() -> str:
    return _current_scope_path()


def _metadata_project_path() -> str:
    return _project_pane_path() or os.getcwd()


def _rewrite_claude_command_auto_retry(command: str, enabled: bool) -> str:
    try:
        args = shlex.split(command)
    except ValueError:
        return command
    if not args:
        return command

    command_name = Path(args[0]).name
    if command_name != "claude":
        return command
    if enabled:
        args[0] = "claude"
    else:
        args[0] = shutil.which("claude") or args[0]
    return shlex.join(args)


_AUTO_RETRY_AGENTS = {"claude", "codex", "devin", "gemini"}
_SHELL_AUTO_RETRY_AGENTS = _AUTO_RETRY_AGENTS - {"claude"}


def _auto_retry_agent_id(session_metadata: dict) -> str:
    return str(
        session_metadata.get("source_agent_id")
        or session_metadata.get("agent_id")
        or ""
    )


def _auto_retry_agent_name(agent_id: str) -> str:
    agent = next((item for item in AGENTS if item["id"] == agent_id), None)
    if not agent:
        return agent_id.capitalize()
    return str(agent.get("name") or agent_id).replace(" CLI", "")


def _wrap_shell_command_auto_retry(command: str, agent_id: str) -> str:
    agent_name = _auto_retry_agent_name(agent_id)
    script = (
        'delay="${AMUX_AUTO_RETRY_DELAY:-300}"; '
        "while :; do "
        f"{command}; "
        'status=$?; '
        'case "$status" in 0|130|143) exit "$status";; esac; '
        f'printf "\\nAMUX {agent_name} auto retry: exited with %s; retrying in %ss...\\n" "$status" "$delay"; '
        'sleep "$delay"; '
        "done"
    )
    return shlex.join(["sh", "-lc", script])


def _shell_auto_retry_command_patch(current: dict, agent_id: str, enabled: bool) -> dict:
    command = str(current.get("command") or "").strip()
    base_command = str(current.get("auto_retry_base_command") or "").strip()
    if enabled:
        base = base_command or command
        patch = {"auto_retry_base_command": base}
        if base:
            patch["command"] = _wrap_shell_command_auto_retry(base, agent_id)
        return patch

    patch = {"auto_retry_base_command": ""}
    if base_command:
        patch["command"] = base_command
    return patch


def _claude_auto_retry_monitor_path() -> Path | None:
    command = shutil.which("claude-auto-retry")
    if not command:
        return None
    try:
        cli = Path(command).resolve()
    except OSError:
        cli = Path(command)
    candidates = [
        cli.parent.parent / "src" / "monitor.js",
        cli.parent / ".." / "src" / "monitor.js",
    ]
    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate.is_file():
            return candidate
    return None


def _amux_claude_retry_monitor_path() -> Path:
    return Path(__file__).with_name("claude_retry_monitor.py")


def _claude_pane_and_pid(session_name: str) -> tuple[str | None, str | None]:
    try:
        raw = _read(
            "tmux",
            "list-panes",
            "-t",
            f"{session_name}:",
            "-F",
            "#{pane_id}\t#{@amux_sidebar}\t#{pane_active}\t#{pane_pid}",
        )
    except Exception:
        return None, None

    panes = []
    for line in raw.splitlines():
        pane_id, is_sidebar, is_active, pane_pid = (line.split("\t") + ["", "", "", ""])[:4]
        if pane_id and is_sidebar != "1" and pane_pid:
            panes.append({
                "pane_id": pane_id,
                "active": is_active == "1",
                "pane_pid": pane_pid,
            })
    panes.sort(key=lambda pane: not pane["active"])

    rows = _process_rows()
    for pane in panes:
        descendants = _descendant_processes(pane["pane_pid"], rows)
        descendants.sort(key=lambda row: "+" not in row["stat"])
        for row in descendants:
            haystack = f"{row['comm']} {row['args']}".lower()
            if "claude" in haystack:
                return pane["pane_id"], row["pid"]
    return None, None


def _start_claude_auto_retry_monitor(session_name: str) -> tuple[bool, str, int | None]:
    pane_id, pid = _claude_pane_and_pid(session_name)
    if not pane_id or not pid:
        return False, "auto retry saved; restart/resume this Claude session to activate", None
    monitor = _amux_claude_retry_monitor_path()
    if monitor.is_file():
        try:
            process = subprocess.Popen(
                [sys.executable, str(monitor), pane_id, pid],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as exc:
            return False, str(exc), None
        return True, "auto retry enabled", process.pid

    upstream_monitor = _claude_auto_retry_monitor_path()
    if not upstream_monitor:
        return False, "auto retry monitor not found", None
    node = shutil.which("node")
    if not node:
        return False, "node is not available for claude-auto-retry", None
    try:
        process = subprocess.Popen(
            [node, str(upstream_monitor), pane_id, pid],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        return False, str(exc), None
    return True, "auto retry enabled", process.pid


def _stop_claude_auto_retry_monitor(pid: object) -> None:
    try:
        monitor_pid = int(pid)
    except (TypeError, ValueError):
        return
    if monitor_pid <= 0:
        return
    try:
        os.kill(monitor_pid, 15)
    except OSError:
        pass


def _pid_is_running(pid: object) -> bool:
    try:
        process_pid = int(pid)
    except (TypeError, ValueError):
        return False
    if process_pid <= 0:
        return False
    try:
        os.kill(process_pid, 0)
    except OSError:
        return False
    return True


def set_session_note(name: str, note: str) -> tuple[bool, str]:
    try:
        metadata.update_session_metadata(
            name,
            {"note": note.strip()},
            _metadata_project_path(),
        )
    except OSError as exc:
        return False, str(exc)
    return True, ""


def toggle_session_auto_retry(
    name: str,
    project_path: str | None = None,
    agent_id: str | None = None,
) -> tuple[bool, str, bool]:
    path = project_path or _metadata_project_path()
    try:
        current = metadata.session_metadata(name, path)
        retry_agent_id = str(agent_id or _auto_retry_agent_id(current))
        if retry_agent_id not in _AUTO_RETRY_AGENTS:
            return False, "Auto retry supports Claude, Codex, Devin, and Gemini only", False
        current_enabled = bool(current.get("auto_retry", False))
        restart_missing_claude_monitor = (
            retry_agent_id == "claude"
            and current_enabled
            and not _pid_is_running(current.get("auto_retry_monitor_pid"))
        )
        enabled = True if restart_missing_claude_monitor else not current_enabled
        if not enabled:
            _stop_claude_auto_retry_monitor(current.get("auto_retry_monitor_pid"))
        patch = {"auto_retry": enabled}
        if retry_agent_id and not current.get("agent_id"):
            patch["agent_id"] = retry_agent_id
        if retry_agent_id and not current.get("source_agent_id"):
            patch["source_agent_id"] = retry_agent_id
        command = str(current.get("command") or "").strip()
        if retry_agent_id == "claude" and command:
            patch["command"] = _rewrite_claude_command_auto_retry(command, enabled)
        elif retry_agent_id in _SHELL_AUTO_RETRY_AGENTS:
            patch.update(_shell_auto_retry_command_patch(current, retry_agent_id, enabled))
        if not enabled:
            patch["auto_retry_monitor_pid"] = 0
        metadata.update_session_metadata(name, patch, path)
    except OSError as exc:
        return False, str(exc), False

    if not enabled:
        return True, "auto retry disabled", False

    if retry_agent_id in _SHELL_AUTO_RETRY_AGENTS:
        agent_name = _auto_retry_agent_name(retry_agent_id)
        return True, f"{agent_name} auto retry saved; restart or resurrect this session to activate", True

    started, msg, monitor_pid = _start_claude_auto_retry_monitor(name)
    if started:
        try:
            metadata.update_session_metadata(
                name,
                {"auto_retry_monitor_pid": monitor_pid or 0},
                path,
            )
        except OSError:
            pass
        return True, msg, True
    return True, msg, True


def set_session_tags(
    name: str,
    tags: list[str],
    project_path: str | None = None,
) -> tuple[bool, str]:
    cleaned = []
    seen = set()
    for tag in tags:
        value = re.sub(r"\s+", "-", tag.strip().lower()).strip("-")
        if value and value not in seen:
            cleaned.append(value[:32])
            seen.add(value)

    try:
        metadata.update_session_metadata(
            name,
            {"tags": cleaned},
            project_path or _metadata_project_path(),
        )
    except OSError as exc:
        return False, str(exc)
    return True, ""


def toggle_session_flag(name: str, flag: str) -> tuple[bool, str]:
    if flag not in ("favorite", "sleeping"):
        return False, f"Unsupported session flag: {flag}"

    try:
        project_path = _metadata_project_path()
        current = metadata.session_metadata(name, project_path)
        return set_session_flag(name, flag, not bool(current.get(flag, False)), project_path)
    except OSError as exc:
        return False, str(exc)


def set_session_flag(
    name: str,
    flag: str,
    value: bool,
    project_path: str | None = None,
) -> tuple[bool, str]:
    if flag not in ("favorite", "sleeping"):
        return False, f"Unsupported session flag: {flag}"

    try:
        metadata.update_session_metadata(
            name,
            {flag: bool(value)},
            project_path or _metadata_project_path(),
        )
    except OSError as exc:
        return False, str(exc)
    return True, ""


def cleanup_candidates(sessions: list[dict]) -> list[dict]:
    candidates = []
    for session in sessions:
        if session.get("is_current"):
            continue
        if session.get("favorite"):
            continue
        if session.get("sleeping"):
            candidates.append(session)
            continue
        if not session.get("attached") and not session.get("type"):
            candidates.append(session)
    return candidates


def safe_cleanup_sessions(sessions: list[dict]) -> tuple[bool, str, int]:
    candidates = cleanup_candidates(sessions)
    killed = 0
    errors = []
    for session in candidates:
        ok, msg = kill_session(str(session.get("name", "")))
        if ok:
            killed += 1
        else:
            errors.append(f"{session.get('name')}: {msg}")

    if errors:
        return False, "; ".join(errors), killed
    return True, "", killed


def get_prompt_templates() -> dict[str, str]:
    return settings.prompt_templates(_project_pane_path() or os.getcwd())


def export_session_summary(session: dict) -> tuple[bool, str, str | None]:
    project_path = str(session.get("project_path") or _metadata_project_path())
    try:
        export_dir = Path(project_path) / ".amux" / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        safe_name = _sanitize_tmux_session_name(str(session.get("name") or "session"))
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = export_dir / f"{safe_name}-{stamp}.md"
        tags = session.get("tags") if isinstance(session.get("tags"), list) else []
        lines = [
            f"# {session.get('name')}",
            "",
            f"- Agent: {session.get('type') or 'unknown'}",
            f"- Project: {project_path}",
            f"- Favorite: {bool(session.get('favorite', False))}",
            f"- Sleeping: {bool(session.get('sleeping', False))}",
            f"- Tags: {', '.join(str(tag) for tag in tags) if tags else ''}",
            f"- Git: {session.get('git_branch') or ''}{'*' if session.get('git_dirty') else ''}",
            "",
            "## Note",
            "",
            str(session.get("note") or ""),
            "",
        ]
        path.write_text("\n".join(lines), encoding="utf-8")
    except OSError as exc:
        return False, str(exc), None
    return True, "", str(path)


def open_session_path_shell(session: dict) -> tuple[bool, str, str | None]:
    project_path = str(session.get("project_path") or "").strip()
    if not project_path or not os.path.isdir(project_path):
        return False, "Session path is not available", None

    base = f"{Path(project_path).name}-shell"
    name = _unique_tmux_session_name(base, base)
    ok, msg = _new_shell_session_at_path(name, project_path)
    if not ok:
        return False, msg, None
    return True, "", name


def resurrect_sessions(project_path: str | None = None) -> tuple[bool, str, int]:
    path = project_path or _metadata_project_path()
    state = metadata.load_state(path)
    existing = {session["name"] for session in get_sessions()}
    restored = 0
    errors = []
    for name, record in state.get("sessions", {}).items():
        if name in existing or not isinstance(record, dict):
            continue
        command = str(record.get("command") or "").strip()
        session_path = str(record.get("project_path") or path)
        if not os.path.isdir(session_path):
            continue
        ok, pane_or_error = _new_shell_session_at_path(name, session_path)
        if not ok:
            errors.append(f"{name}: {pane_or_error}")
            continue
        if command:
            ok, msg = _send_command(pane_or_error, command)
            if not ok:
                errors.append(f"{name}: {msg}")
                continue
        restored += 1

    if errors:
        return False, "; ".join(errors), restored
    return True, "", restored


def _claude_project_key(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "-", path)


def _claude_project_dir() -> Path:
    return Path.home() / ".claude" / "projects" / _claude_project_key(_current_scope_path())


def _codex_sessions_dir() -> Path:
    return Path.home() / ".codex" / "sessions"


def _codex_session_index_path() -> Path:
    return Path.home() / ".codex" / "session_index.jsonl"


def _message_text(message: object) -> str:
    if isinstance(message, str):
        return message
    if isinstance(message, list):
        parts = []
        for item in message:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return " ".join(parts)
    return ""


def _append_search_text(chunks: list[str], text: str) -> None:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return
    current_len = sum(len(chunk) for chunk in chunks)
    remaining = _SEARCH_TEXT_LIMIT - current_len
    if remaining <= 0:
        return
    chunks.append(text[:remaining])


def _event_search_text(event: dict) -> str:
    chunks = []

    for key in ("customTitle", "agentName", "sessionName", "name"):
        value = event.get(key)
        if isinstance(value, str):
            chunks.append(value)

    message = event.get("message")
    if isinstance(message, dict):
        chunks.append(_message_text(message.get("content")))

    content = event.get("content")
    if content is not None:
        chunks.append(_message_text(content))

    return " ".join(chunk for chunk in chunks if chunk)


def _first_string(mapping: dict, keys: tuple[str, ...]) -> str:
    for key in keys:
        value = mapping.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _read_claude_record(path: Path) -> dict:
    agent_name = ""
    custom_title = ""
    first_prompt = ""
    search_chunks = []
    session_id = path.stem
    created_at = None

    try:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                _append_search_text(search_chunks, _event_search_text(event))

                timestamp = _parse_iso_timestamp(str(event.get("timestamp") or ""))
                if timestamp is not None:
                    created_at = timestamp if created_at is None else min(created_at, timestamp)

                event_session_id = event.get("sessionId")
                if isinstance(event_session_id, str):
                    session_id = event_session_id

                if event.get("type") == "custom-title" and event.get("customTitle"):
                    custom_title = str(event["customTitle"]).strip()
                elif event.get("type") in ("agent-name", "session-name"):
                    agent_name = _first_string(
                        event, ("agentName", "sessionName", "name")
                    )
                elif event.get("type") == "user" and not first_prompt:
                    message = event.get("message", {})
                    if isinstance(message, dict):
                        first_prompt = _message_text(message.get("content")).strip()
    except OSError:
        pass

    stat = path.stat()
    updated_at = stat.st_mtime
    if created_at is None:
        created_at = getattr(stat, "st_birthtime", updated_at)
    description = custom_title or first_prompt
    if agent_name and description == agent_name:
        description = first_prompt
    title = agent_name or description or session_id[:8]

    return {
        "id": session_id,
        "name": agent_name.replace("\n", " ")[:80],
        "title": title.replace("\n", " ")[:80],
        "description": description.replace("\n", " ")[:120] if agent_name else "",
        "path": str(path),
        "search_text": " ".join(search_chunks),
        "created_date": time.strftime("%Y-%m-%d", time.localtime(created_at)),
        "created_at": created_at,
        "created_label": time.strftime("%Y-%m-%d %H:%M", time.localtime(created_at)),
        "updated_date": time.strftime("%Y-%m-%d", time.localtime(updated_at)),
        "updated_at": updated_at,
        "updated_label": time.strftime("%Y-%m-%d %H:%M", time.localtime(updated_at)),
    }


def _parse_iso_timestamp(value: str) -> float | None:
    raw = value.strip()
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = f"{raw[:-1]}+00:00"
    try:
        return datetime.fromisoformat(raw).timestamp()
    except ValueError:
        return None


def _codex_index() -> dict[str, dict]:
    index_path = _codex_session_index_path()
    records: dict[str, dict] = {}
    try:
        with index_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                session_id = str(event.get("id") or "").strip()
                if not session_id:
                    continue
                records[session_id] = {
                    "title": str(event.get("thread_name") or "").strip(),
                    "updated_at": _parse_iso_timestamp(
                        str(event.get("updated_at") or "")
                    ),
                }
    except OSError:
        pass
    return records


def _codex_message_text(payload: dict) -> str:
    if payload.get("type") != "message":
        return ""

    role = payload.get("role")
    if role not in ("user", "assistant"):
        return ""

    chunks = []
    content = payload.get("content")
    if isinstance(content, list):
        for item in content:
            if not isinstance(item, dict):
                continue
            text = (
                item.get("text")
                or item.get("input_text")
                or item.get("output_text")
            )
            if isinstance(text, str):
                cleaned = text.strip()
                if cleaned.startswith("<environment_context>"):
                    continue
                chunks.append(cleaned)
    elif isinstance(content, str):
        chunks.append(content.strip())

    return " ".join(chunk for chunk in chunks if chunk)


def _codex_event_text(event: dict) -> str:
    event_type = event.get("type")
    payload = event.get("payload")

    if event_type == "response_item" and isinstance(payload, dict):
        return _codex_message_text(payload)

    if event_type == "event_msg" and isinstance(payload, dict):
        message = payload.get("message")
        if isinstance(message, str):
            return message.strip()

    return ""


def _codex_session_id_from_path(path: Path) -> str:
    match = re.search(
        r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
        path.stem,
        re.IGNORECASE,
    )
    return match.group(1) if match else path.stem


def _same_scope(path: str, scope: str) -> bool:
    if not path:
        return False
    try:
        return os.path.realpath(path) == os.path.realpath(scope)
    except OSError:
        return path == scope


def _read_codex_record(path: Path, index: dict[str, dict], scope_path: str) -> dict | None:
    session_id = _codex_session_id_from_path(path)
    cwd = ""
    first_prompt = ""
    search_chunks = []
    created_at = None

    try:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if event.get("type") == "session_meta":
                    payload = event.get("payload")
                    if isinstance(payload, dict):
                        event_id = payload.get("id")
                        if isinstance(event_id, str) and event_id.strip():
                            session_id = event_id.strip()
                        event_cwd = payload.get("cwd")
                        if isinstance(event_cwd, str):
                            cwd = event_cwd.strip()
                        event_created = _parse_iso_timestamp(
                            str(payload.get("timestamp") or "")
                        )
                        if event_created is not None:
                            created_at = (
                                event_created
                                if created_at is None
                                else min(created_at, event_created)
                            )

                text = _codex_event_text(event)
                if text:
                    _append_search_text(search_chunks, text)
                    if not first_prompt:
                        first_prompt = text
    except OSError:
        return None

    if not cwd or not _same_scope(cwd, scope_path):
        return None

    indexed = index.get(session_id, {})
    updated_at = indexed.get("updated_at")
    if not isinstance(updated_at, (int, float)):
        updated_at = path.stat().st_mtime
    if created_at is None:
        stat = path.stat()
        created_at = getattr(stat, "st_birthtime", stat.st_mtime)

    title = str(indexed.get("title") or first_prompt or session_id[:8]).strip()
    description = first_prompt.strip()
    if description == title:
        description = ""

    return {
        "id": session_id,
        "name": title.replace("\n", " ")[:80],
        "title": title.replace("\n", " ")[:80],
        "description": description.replace("\n", " ")[:120],
        "path": str(path),
        "search_text": " ".join(search_chunks),
        "created_date": time.strftime("%Y-%m-%d", time.localtime(created_at)),
        "created_at": created_at,
        "created_label": time.strftime("%Y-%m-%d %H:%M", time.localtime(created_at)),
        "updated_date": time.strftime("%Y-%m-%d", time.localtime(updated_at)),
        "updated_at": updated_at,
        "updated_label": time.strftime("%Y-%m-%d %H:%M", time.localtime(updated_at)),
    }


def _codex_records() -> list[dict]:
    sessions_dir = _codex_sessions_dir()
    if not sessions_dir.is_dir():
        return []

    scope_path = _current_scope_path()
    index = _codex_index()
    records = []
    for path in sessions_dir.glob("**/*.jsonl"):
        record = _read_codex_record(path, index, scope_path)
        if record:
            records.append(record)
    records.sort(key=lambda record: record["updated_at"], reverse=True)
    return records


def get_resumable_sessions(agent_id: str) -> tuple[bool, str, list[dict]]:
    if agent_id == "codex":
        return True, "", _codex_records()

    if agent_id != "claude":
        agent = next((a for a in AGENTS if a["id"] == agent_id), None)
        name = agent["name"] if agent else agent_id
        return False, f"{name} load is not supported yet", []

    project_dir = _claude_project_dir()
    if not project_dir.is_dir():
        return True, "", []

    records = [_read_claude_record(path) for path in project_dir.glob("*.jsonl")]
    records.sort(key=lambda record: record["updated_at"], reverse=True)
    return True, "", records


def _sanitize_tmux_session_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip()).strip("._-")
    return cleaned[:40] or "claude"


def _unique_tmux_session_name(base: str, session_id: str) -> str:
    existing = {session["name"] for session in get_sessions()}
    root = _sanitize_tmux_session_name(base) or f"claude-{session_id[:8]}"
    candidate = root
    suffix = 2
    while candidate in existing:
        tail = f"-{suffix}"
        candidate = f"{root[:40 - len(tail)]}{tail}"
        suffix += 1
    return candidate


def _resume_command(command_path: str, agent_id: str, session_id: str) -> str:
    if agent_id == "claude":
        return shlex.join([command_path, "--resume", session_id])
    if agent_id == "codex":
        return shlex.join([command_path, "resume", session_id])
    raise ValueError(f"Unsupported resume agent: {agent_id}")


def _validate_resume_agent(agent_id: str) -> tuple[bool, str]:
    if agent_id not in ("claude", "codex"):
        agent = next((a for a in AGENTS if a["id"] == agent_id), None)
        name = agent["name"] if agent else agent_id
        return False, f"{name} load is not supported yet"
    return True, ""


def _launch_resume_session(
    agent_id: str,
    session_id: str,
    tmux_base_name: str,
) -> tuple[bool, str, str | None]:
    ok, msg = _validate_resume_agent(agent_id)
    if not ok:
        return False, msg, None

    agent = next((a for a in AGENTS if a["id"] == agent_id), None)
    command_name = str(agent.get("cmd") if agent else agent_id)
    command_path = shutil.which(command_name)
    if not command_path:
        return False, f"Agent command not found: {command_name}", None

    if not session_id:
        agent_name = agent["name"] if agent else agent_id
        return False, f"Missing {agent_name} session id", None

    tmux_name = _unique_tmux_session_name(tmux_base_name, session_id)
    ok, pane_or_error = _new_shell_session(tmux_name)
    if not ok:
        return False, pane_or_error, None

    command = _resume_command(command_path, agent_id, session_id)
    ok, msg = _send_command(pane_or_error, command)
    if not ok:
        return False, msg, None
    project_path = _project_pane_path()
    if project_path:
        try:
            metadata.record_session(
                tmux_name,
                agent_id,
                project_path,
                source_agent_id=agent_id,
                source_session_id=session_id,
                command=command,
            )
        except OSError:
            pass
        ok, msg = _run_hooks("post_resume", tmux_name, agent_id, project_path)
        if not ok:
            return False, msg, None
    return True, "", tmux_name


def create_resumed_session(agent_id: str, record: dict) -> tuple[bool, str, str | None]:
    session_id = str(record.get("id", "")).strip()
    tmux_base_name = str(record.get("name") or record.get("title") or session_id)
    return _launch_resume_session(agent_id, session_id, tmux_base_name)


def supported_history_import_agents() -> tuple[str, ...]:
    return history_conversion.SUPPORTED_AGENTS


def _agent_display_name(agent_id: str) -> str:
    agent = next((a for a in AGENTS if a["id"] == agent_id), None)
    return agent["name"].replace(" CLI", "") if agent else agent_id


def _matching_history_record(session: dict, source_agent_id: str) -> tuple[bool, str, dict | None]:
    ok, msg, records = get_resumable_sessions(source_agent_id)
    if not ok:
        return False, msg, None

    source_session_id = str(session.get("source_session_id") or "").strip()
    if source_session_id:
        for record in records:
            if str(record.get("id") or "") == source_session_id:
                return True, "", record

    command = str(session.get("command") or "").strip()
    if command:
        for record in records:
            record_id = str(record.get("id") or "").strip()
            if record_id and record_id in command:
                return True, "", record

    session_name = str(session.get("name") or "").strip().lower()
    if session_name:
        matches = [
            record for record in records
            if session_name in {
                str(record.get("name") or "").strip().lower(),
                str(record.get("title") or "").strip().lower(),
            }
        ]
        if len(matches) == 1:
            return True, "", matches[0]

        contains_matches = [
            record for record in records
            if session_name and session_name in " ".join([
                str(record.get("name") or "").strip().lower(),
                str(record.get("title") or "").strip().lower(),
                str(record.get("description") or "").strip().lower(),
            ])
        ]
        if len(contains_matches) == 1:
            return True, "", contains_matches[0]

    agent_name = _agent_display_name(source_agent_id)
    return False, f"{agent_name} history record not found for this session", None


def _create_import_history_from_transcript(
    session: dict,
    dest_agent_id: str,
    import_name: str,
    project_path: str,
) -> tuple[bool, str, str | None]:
    session_name = str(session.get("name") or "").strip()
    if not session_name:
        return False, "Source session name not found", None

    transcript = _capture_session_text(session_name)
    messages = history_conversion.standard_messages_from_text(transcript, session_name)
    if not messages:
        return False, "Source history not found and pane transcript is empty or not importable", None
    try:
        dest_session_id, _ = history_conversion.create_history_from_standard(
            messages,
            dest_agent_id,
            import_name,
            project_path,
        )
    except (OSError, ValueError) as exc:
        return False, str(exc), None
    return True, "", dest_session_id


def _history_import_agents_label() -> str:
    names = [_agent_display_name(agent_id) for agent_id in history_conversion.SUPPORTED_AGENTS]
    if len(names) <= 2:
        return " or ".join(names)
    return ", ".join(names[:-1]) + f", or {names[-1]}"


def _source_messages_from_history_or_transcript(
    session: dict,
    source_agent_id: str,
) -> tuple[bool, str, list[dict[str, str]]]:
    history_msg = ""
    if source_agent_id in history_conversion.RESUMABLE_AGENTS:
        ok, msg, record = _matching_history_record(session, source_agent_id)
        if ok and record:
            source_path = str(record.get("path") or "").strip()
            if not source_path:
                history_msg = "Source history path not found"
            else:
                try:
                    messages = history_conversion.read_standard_history(
                        source_agent_id,
                        source_path,
                    )
                except (OSError, ValueError) as exc:
                    history_msg = str(exc)
                else:
                    if messages:
                        return True, "", messages
                    history_msg = "No importable messages found in session history"
        else:
            history_msg = msg

    session_name = str(session.get("name") or "").strip()
    if not session_name:
        fallback_msg = "Source session name not found"
        return False, f"{history_msg}; {fallback_msg}" if history_msg else fallback_msg, []

    transcript = _capture_session_text(session_name)
    messages = history_conversion.standard_messages_from_text(transcript, session_name)
    if messages:
        return True, "", messages

    fallback_msg = "Source history not found and pane transcript is empty or not importable"
    return False, f"{history_msg}; {fallback_msg}" if history_msg else fallback_msg, []


def _launch_prompt_import_session(
    source_agent_id: str,
    dest_agent_id: str,
    import_name: str,
    project_path: str,
    messages: list[dict[str, str]],
    source_session_name: str | None = None,
) -> tuple[bool, str, str | None]:
    try:
        prompt = history_conversion.prompt_from_standard(
            messages,
            source_session_name or import_name,
            source_agent_id,
            dest_agent_id,
        )
    except ValueError as exc:
        return False, str(exc), None

    ok, msg = create_agentic_session(import_name, dest_agent_id, prompt)
    if not ok:
        return False, msg, None

    try:
        metadata.update_session_metadata(
            import_name,
            {
                "source_agent_id": dest_agent_id,
                "imported_from_agent_id": source_agent_id,
                "project_path": project_path,
            },
            project_path,
        )
    except OSError:
        pass
    return True, "", import_name


def clone_session_history(
    session: dict,
    clone_name: str,
) -> tuple[bool, str, str | None]:
    source_agent_id = str(
        session.get("source_agent_id") or session.get("type") or ""
    ).strip()
    if source_agent_id not in history_conversion.SUPPORTED_AGENTS:
        return False, f"Clone needs {_history_import_agents_label()} history", None

    clean_name = clone_name.strip()
    if not clean_name:
        return False, "Clone name required", None

    project_path = _project_pane_path() or os.getcwd()
    tmux_name = _unique_tmux_session_name(clean_name, clean_name)

    if source_agent_id in history_conversion.PROMPT_ONLY_AGENTS:
        ok, msg, messages = _source_messages_from_history_or_transcript(
            session,
            source_agent_id,
        )
        if not ok:
            return False, msg, None
        return _launch_prompt_import_session(
            source_agent_id,
            source_agent_id,
            tmux_name,
            project_path,
            messages,
            str(session.get("name") or tmux_name),
        )

    ok, msg = _validate_resume_agent(source_agent_id)
    if not ok:
        return False, msg, None

    ok, msg, record = _matching_history_record(session, source_agent_id)
    if ok and record:
        source_path = str(record.get("path") or "").strip()
        if not source_path:
            ok = False
            msg = "Source history path not found"
        else:
            try:
                clone_session_id, _ = history_conversion.clone_history(
                    source_agent_id,
                    source_path,
                    tmux_name,
                    project_path,
                )
            except (OSError, ValueError) as exc:
                ok = False
                msg = str(exc)
            else:
                return _launch_resume_session(source_agent_id, clone_session_id, tmux_name)

    ok, fallback_msg, clone_session_id = _create_import_history_from_transcript(
        session,
        source_agent_id,
        tmux_name,
        project_path,
    )
    if not ok or not clone_session_id:
        return False, f"{msg}; {fallback_msg}" if msg else fallback_msg, None
    return _launch_resume_session(source_agent_id, clone_session_id, tmux_name)


def import_session_to_agent(
    session: dict,
    dest_agent_id: str,
) -> tuple[bool, str, str | None]:
    source_agent_id = str(
        session.get("source_agent_id") or session.get("type") or ""
    ).strip()
    if source_agent_id not in history_conversion.SUPPORTED_AGENTS:
        return False, f"Import needs {_history_import_agents_label()} history", None
    if dest_agent_id not in history_conversion.SUPPORTED_AGENTS:
        return False, f"{_agent_display_name(dest_agent_id)} import is not supported yet", None
    if source_agent_id == dest_agent_id:
        return False, "Source and destination agents must differ", None

    project_path = _project_pane_path() or os.getcwd()
    source_name = str(session.get("name") or "import")
    import_name = _unique_tmux_session_name(f"{source_name}-{dest_agent_id}", source_name)

    if (
        source_agent_id not in history_conversion.RESUMABLE_AGENTS
        or dest_agent_id not in history_conversion.RESUMABLE_AGENTS
    ):
        ok, msg, messages = _source_messages_from_history_or_transcript(
            session,
            source_agent_id,
        )
        if not ok:
            return False, msg, None
        if dest_agent_id in history_conversion.PROMPT_ONLY_AGENTS:
            return _launch_prompt_import_session(
                source_agent_id,
                dest_agent_id,
                import_name,
                project_path,
                messages,
                source_name,
            )
        try:
            dest_session_id, _ = history_conversion.create_history_from_standard(
                messages,
                dest_agent_id,
                import_name,
                project_path,
            )
        except (OSError, ValueError) as exc:
            return False, str(exc), None
        return _launch_resume_session(dest_agent_id, dest_session_id, import_name)

    ok, msg = _validate_resume_agent(dest_agent_id)
    if not ok:
        return False, msg, None

    ok, msg, record = _matching_history_record(session, source_agent_id)
    if ok and record:
        source_path = str(record.get("path") or "").strip()
        if not source_path:
            ok = False
            msg = "Source history path not found"
        else:
            try:
                dest_session_id, _ = history_conversion.convert_history(
                    source_agent_id,
                    source_path,
                    dest_agent_id,
                    import_name,
                    project_path,
                )
            except (OSError, ValueError) as exc:
                ok = False
                msg = str(exc)
            else:
                return _launch_resume_session(dest_agent_id, dest_session_id, import_name)

    ok, fallback_msg, dest_session_id = _create_import_history_from_transcript(
        session,
        dest_agent_id,
        import_name,
        project_path,
    )
    if not ok or not dest_session_id:
        return False, f"{msg}; {fallback_msg}" if msg else fallback_msg, None
    return _launch_resume_session(dest_agent_id, dest_session_id, import_name)


def _claude_record_path(record: dict) -> Path:
    raw_path = str(record.get("path") or "").strip()
    if raw_path:
        path = Path(raw_path)
        if path.is_file():
            return path

    session_id = str(record.get("id") or "").strip()
    if session_id:
        path = _claude_project_dir() / f"{session_id}.jsonl"
        if path.is_file():
            return path

    raise FileNotFoundError("Claude session history not found")


def _rewrite_claude_clone_event(event: dict, clone_id: str, uuid_map: dict[str, str]) -> dict:
    cloned = dict(event)
    for key in ("uuid", "parentUuid", "logicalParentUuid"):
        value = cloned.get(key)
        if isinstance(value, str):
            cloned[key] = uuid_map.setdefault(value, str(uuid.uuid4()))
    cloned["sessionId"] = clone_id
    return cloned


def _write_claude_clone(source_path: Path, clone_name: str) -> tuple[str, Path]:
    project_dir = _claude_project_dir()
    project_dir.mkdir(parents=True, exist_ok=True)
    project_dir.chmod(0o700)

    clone_id = str(uuid.uuid4())
    target_path = project_dir / f"{clone_id}.jsonl"
    uuid_map: dict[str, str] = {}

    with source_path.open("r", encoding="utf-8") as source:
        with target_path.open("w", encoding="utf-8") as target:
            for line in source:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                cloned = _rewrite_claude_clone_event(event, clone_id, uuid_map)
                target.write(json.dumps(cloned, ensure_ascii=False) + "\n")

            now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            target.write(json.dumps({
                "type": "custom-title",
                "customTitle": clone_name,
                "sessionId": clone_id,
                "uuid": str(uuid.uuid4()),
                "timestamp": now,
            }, ensure_ascii=False) + "\n")
            target.write(json.dumps({
                "type": "agent-name",
                "agentName": clone_name,
                "sessionId": clone_id,
                "uuid": str(uuid.uuid4()),
                "timestamp": now,
            }, ensure_ascii=False) + "\n")

    target_path.chmod(0o600)
    return clone_id, target_path


def create_cloned_session(
    agent_id: str,
    record: dict,
    clone_name: str,
) -> tuple[bool, str, str | None]:
    ok, msg = _validate_resume_agent(agent_id)
    if not ok:
        return False, msg, None

    clean_name = clone_name.strip()
    if not clean_name:
        return False, "Clone name required", None

    try:
        clone_id, _ = _write_claude_clone(_claude_record_path(record), clean_name)
    except OSError as exc:
        return False, str(exc), None
    except FileNotFoundError as exc:
        return False, str(exc), None

    return _launch_resume_session(agent_id, clone_id, clean_name)
