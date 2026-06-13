import os
import shutil
import subprocess
import sys
from pathlib import Path

import settings

AGENT_COMMANDS = ("claude", "codex", "gemini", "devin", "opencode")


def _check(
    status: str,
    name: str,
    message: str,
    suggestion: str | None = None,
) -> dict:
    check = {"status": status, "name": name, "message": message}
    if suggestion:
        check["suggestion"] = suggestion
    return check


def _tmux_args(*args: str) -> list[str]:
    command = ["tmux"]
    socket = os.environ.get("AMUX_TMUX_SOCKET")
    if socket:
        command.extend(["-S", socket])
    command.extend(args)
    return command


def _command_status(command: str) -> dict:
    path = shutil.which(command)
    if path:
        return _check("ok", command, path)
    return _check(
        "warn",
        command,
        "not found on PATH",
        f"Install the {command} CLI or add its install directory to PATH.",
    )


def _tmux_status() -> dict:
    tmux = shutil.which("tmux")
    if not tmux:
        return _check(
            "error",
            "tmux",
            "tmux not found on PATH",
            "Install tmux and ensure its binary directory is on PATH.",
        )

    result = subprocess.run(
        _tmux_args("info"),
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return _check("ok", "tmux", "tmux server is running")
    detail = (result.stderr or result.stdout).strip()
    message = "tmux server is not running"
    if detail:
        message = f"{message}: {detail}"
    return _check(
        "warn",
        "tmux",
        message,
        "Start AMUX with bin/amux or run tmux new-session before opening the TUI.",
    )


def _inside_tmux_check() -> dict:
    if os.environ.get("TMUX"):
        return _check("ok", "inside-tmux", "AMUX is running inside tmux")
    return _check(
        "warn",
        "inside-tmux",
        "AMUX is not running inside tmux",
        "Launch with bin/amux so AMUX can bootstrap or attach to a tmux session.",
    )


def _config_checks(project_path: Path) -> list[dict]:
    checks = []
    for issue in settings.config_issues(str(project_path)):
        checks.append(_check(
            issue.status,
            f"{issue.scope}-config",
            f"{issue.path}: {issue.message}",
            issue.suggestion,
        ))
    return checks


def run_checks(amux_dir: Path, project_path: Path) -> list[dict]:
    checks = []

    checks.append(_tmux_status())

    for command in AGENT_COMMANDS:
        checks.append(_command_status(command))

    checks.extend(_config_checks(project_path))

    checks.append(_check("ok", "project", str(project_path)))
    checks.append(_inside_tmux_check())
    checks.append(_check("ok", "tmux-socket", os.environ.get("AMUX_TMUX_SOCKET") or "default"))

    ensure_sidebar = amux_dir / "scripts" / "ensure_sidebar.sh"
    tui_entry = amux_dir / "scripts" / "tui" / "__main__.py"
    checks.append(_check(
        "ok" if ensure_sidebar.is_file() else "error",
        "ensure-sidebar",
        str(ensure_sidebar),
        None if ensure_sidebar.is_file() else "Restore scripts/ensure_sidebar.sh from the AMUX install.",
    ))
    checks.append(_check(
        "ok" if tui_entry.is_file() else "error",
        "tui-entrypoint",
        str(tui_entry),
        None if tui_entry.is_file() else "Restore scripts/tui/__main__.py from the AMUX install.",
    ))

    return checks


def format_checks(checks: list[dict]) -> str:
    lines = ["AMUX diagnostics"]
    for check in checks:
        status = str(check.get("status", "unknown")).upper()
        name = str(check.get("name", "check"))
        message = str(check.get("message", ""))
        lines.append(f"[{status}] {name}: {message}")
        suggestion = str(check.get("suggestion", "")).strip()
        if suggestion:
            lines.append(f"       fix: {suggestion}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    amux_dir = Path(argv[1]).resolve() if len(argv) > 1 else Path.cwd()
    project_path = Path.cwd().resolve()
    checks = run_checks(amux_dir, project_path)
    print(format_checks(checks))
    return 1 if any(check["status"] == "error" for check in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
