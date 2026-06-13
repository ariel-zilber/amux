# ── Color pair IDs ────────────────────────────────────────────────────────────
COLOR_PRIMARY   = 1   # Purple  – header / prompts
COLOR_SUCCESS   = 2   # Green   – active/attached sessions
COLOR_DANGER    = 3   # Red     – kill / quit / errors
COLOR_DIM       = 4   # Grey    – idle / dividers
COLOR_AI_CLAUDE = 5   # Orange  – Claude CLI
COLOR_AI_CODEX  = 6   # Cyan    – Codex CLI
COLOR_AI_OPEN   = 7   # Magenta – OpenCode
COLOR_WARNING   = 9   # Yellow  – retry / warnings
COLOR_AI_DEVIN  = 10  # Blue    – Devin CLI
COLOR_AI_GEMINI = 11  # Sky     – Gemini CLI
COLOR_HL        = 8   # White-on-dark-grey – current session row

# ── Icons ──────────────────────────────────────────────────────────────────────
ICONS = {
    "active":    "●",
    "idle":      "○",
    "stale":     "⊙",
    "kill":      "×",
    "claude":    "✦",
    "codex":     "⎔",
    "opencode":  "⬢",
    "devin":     "◈",
    "gemini":    "✧",
    "ai":        "◌",
    "none":      "·",
    "import":    "⇄",
    "auto_retry": "↻",
    "privileged": "⚡",
}

# ── Agent registry ─────────────────────────────────────────────────────────────
AGENTS = [
    {"id": "claude",   "name": "Claude CLI",  "icon": "claude",   "color": COLOR_AI_CLAUDE, "cmd": "claude"},
    {"id": "codex",    "name": "Codex CLI",   "icon": "codex",    "color": COLOR_AI_CODEX,  "cmd": "codex"},
    {"id": "devin",    "name": "Devin CLI",   "icon": "devin",    "color": COLOR_AI_DEVIN,  "cmd": "devin"},
    {"id": "gemini",   "name": "Gemini CLI",  "icon": "gemini",   "color": COLOR_AI_GEMINI, "cmd": "gemini"},
    {"id": "opencode", "name": "OpenCode",    "icon": "opencode", "color": COLOR_AI_OPEN,   "cmd": "opencode"},
    {"id": "none",     "name": "Empty Shell", "icon": "none",     "color": COLOR_DIM,       "cmd": None},
]

# Maps lowercase keywords in process args / window names → session type
AI_KEYWORDS = {
    "claude":      "claude",
    "anthropic":   "claude",
    "codex":       "codex",
    "opencode":    "opencode",
    "devin":       "devin",
    "cognition":   "devin",
    "gemini":      "gemini",
    "google-cloud": "gemini",
}

# ── Timing ─────────────────────────────────────────────────────────────────────
REFRESH_INTERVAL   = 1.5
SLEEP_INTERVAL     = 0.05
ERROR_DISPLAY_SECS = 2.0
