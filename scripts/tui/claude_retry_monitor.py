#!/usr/bin/env python3
"""AMUX Claude pane auto-retry monitor.

This is intentionally dependency-free. It watches a tmux pane for Claude Code
rate-limit text and sends a retry message after the reset window has elapsed.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ANSI_RE = re.compile(
    r"\x1b\][\s\S]*?(?:\x07|\x1b\\)"
    r"|\x1bP[\s\S]*?(?:\x07|\x1b\\)"
    r"|\x1b[_X^][\s\S]*?(?:\x07|\x1b\\)"
    r"|\x1b\[[\x20-\x3f]*[\x40-\x7e]"
)
LIMIT_PATTERNS = (
    re.compile(r"(?:hit|exceeded|reached).*(?:your|the)\s*(?:\d+-hour\s+)?limit", re.I),
    re.compile(r"\d+-hour limit", re.I),
    re.compile(r"limit reached", re.I),
    re.compile(r"usage limit", re.I),
    re.compile(r"out of.*usage", re.I),
    re.compile(r"rate limit", re.I),
    re.compile(r"try again in", re.I),
)
RESET_PATTERNS = (
    re.compile(r"resets?\s+(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:am|pm)?", re.I),
    re.compile(r"resets?\s+in[:\s]\s*\d", re.I),
    re.compile(r"try again in \d+\s*(?:hours?|minutes?|h|m)", re.I),
)
RELATIVE_WAIT_RE = re.compile(
    r"(?:resets?\s+in|try again in)[:\s]*(\d+)\s*(hours?|hrs?|h|minutes?|mins?|m)",
    re.I,
)
RESET_CLOCK_RE = re.compile(
    r"resets?\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?(?:\s*\(([^)]+)\))?",
    re.I,
)
FOREGROUND_COMMANDS = ("node", "claude", "npx", "tsx", "bun", "deno")


def _env_float(name: str, default: float) -> float:
    try:
        value = float(os.environ.get(name, ""))
    except ValueError:
        return default
    return value if value > 0 else default


def _env_int(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, ""))
    except ValueError:
        return default
    return value if value > 0 else default


def _tmux_args(args: list[str]) -> list[str]:
    command = ["tmux"]
    socket = os.environ.get("AMUX_TMUX_SOCKET")
    if socket:
        command.extend(["-S", socket])
    command.extend(args)
    return command


def _read_tmux(args: list[str]) -> str:
    return subprocess.check_output(_tmux_args(args), text=True, stderr=subprocess.DEVNULL)


def _run_tmux(args: list[str]) -> None:
    subprocess.run(_tmux_args(args), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def _has_nearby_match(lines: list[str], index: int, patterns: tuple[re.Pattern[str], ...]) -> bool:
    start = max(0, index - 6)
    end = min(len(lines), index + 7)
    return any(pattern.search(lines[pos]) for pos in range(start, end) for pattern in patterns)


def is_rate_limited(text: str) -> bool:
    lines = strip_ansi(text).splitlines()
    for index, line in enumerate(lines):
        if any(pattern.search(line) for pattern in LIMIT_PATTERNS):
            if _has_nearby_match(lines, index, RESET_PATTERNS):
                return True
    return False


def find_rate_limit_message(text: str) -> str:
    lines = strip_ansi(text).splitlines()
    for line in lines:
        if any(pattern.search(line) for pattern in RESET_PATTERNS):
            return line.strip()
    for line in lines:
        if any(pattern.search(line) for pattern in LIMIT_PATTERNS):
            return line.strip()
    return ""


def wait_seconds_from_message(message: str, margin_seconds: float, fallback_seconds: float) -> float:
    match = RELATIVE_WAIT_RE.search(message)
    if match:
        amount = int(match.group(1))
        unit = match.group(2).lower()
        seconds = amount * 3600 if unit.startswith(("h", "hr", "hour")) else amount * 60
        return max(1.0, seconds + margin_seconds)

    match = RESET_CLOCK_RE.search(message)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or "0")
        suffix = (match.group(3) or "").lower()
        tz_name = (match.group(4) or "").strip()
        if suffix == "pm" and hour < 12:
            hour += 12
        elif suffix == "am" and hour == 12:
            hour = 0

        tz = datetime.now().astimezone().tzinfo
        if tz_name:
            if tz_name.upper() == "UTC":
                tz = timezone.utc
            else:
                try:
                    tz = ZoneInfo(tz_name)
                except ZoneInfoNotFoundError:
                    pass
        now = datetime.now(tz)
        reset = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if reset <= now:
            reset += timedelta(days=1)
        return max(1.0, (reset - now).total_seconds() + margin_seconds)

    return fallback_seconds


def capture_pane(pane_id: str) -> str:
    return _read_tmux(["capture-pane", "-t", pane_id, "-p", "-S", "-80"])


def is_process_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def is_claude_foreground(pane_id: str, pid: int) -> bool:
    try:
        stat = subprocess.check_output(
            ["ps", "-o", "stat=", "-p", str(pid)],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if "+" in stat:
            return True
    except Exception:
        pass

    try:
        command = _read_tmux(["display-message", "-t", pane_id, "-p", "#{pane_current_command}"]).lower()
    except Exception:
        return False
    return any(name in command for name in FOREGROUND_COMMANDS)


def send_retry(pane_id: str, message: str) -> None:
    _run_tmux(["send-keys", "-t", pane_id, "-l", message])
    _run_tmux(["send-keys", "-t", pane_id, "Enter"])


def monitor(pane_id: str, pid: int) -> int:
    poll_seconds = _env_float("AMUX_AUTO_RETRY_POLL_SECONDS", 5.0)
    margin_seconds = _env_float("AMUX_AUTO_RETRY_MARGIN_SECONDS", 60.0)
    fallback_seconds = _env_float("AMUX_AUTO_RETRY_FALLBACK_SECONDS", 5 * 3600.0)
    max_attempts = _env_int("AMUX_AUTO_RETRY_MAX_ATTEMPTS", 5)
    retry_message = os.environ.get("AMUX_AUTO_RETRY_MESSAGE", "continue").strip() or "continue"

    status = "monitoring"
    wait_until = 0.0
    attempts = 0

    while is_process_alive(pid):
        try:
            text = capture_pane(pane_id)
            now = time.time()
            if status == "waiting":
                if now < wait_until:
                    time.sleep(min(poll_seconds, max(0.1, wait_until - now)))
                    continue
                if not is_rate_limited(text):
                    status = "monitoring"
                    attempts = 0
                    time.sleep(poll_seconds)
                    continue
                if attempts >= max_attempts:
                    wait_until = now + poll_seconds * 12
                    time.sleep(poll_seconds)
                    continue
                if not is_claude_foreground(pane_id, pid):
                    wait_until = now + poll_seconds * 6
                    time.sleep(poll_seconds)
                    continue
                send_retry(pane_id, retry_message)
                attempts += 1
                wait_until = now + 30.0
            elif is_rate_limited(text):
                message = find_rate_limit_message(text)
                wait_until = now + wait_seconds_from_message(
                    message,
                    margin_seconds,
                    fallback_seconds,
                )
                status = "waiting"
            time.sleep(poll_seconds)
        except Exception:
            time.sleep(poll_seconds)
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: claude_retry_monitor.py <tmux-pane-id> <claude-pid>", file=sys.stderr)
        return 2
    try:
        pid = int(argv[2])
    except ValueError:
        print("claude pid must be an integer", file=sys.stderr)
        return 2
    return monitor(argv[1], pid)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
