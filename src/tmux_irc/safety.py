"""Agent detection and prompt-safety guardrails for tmux-irc."""

from __future__ import annotations

import os
import re
from typing import Iterable

DEFAULT_AGENTS: frozenset[str] = frozenset(
    {"agy", "claude", "codex", "opencode", "gemini", "aider"}
)

MODAL_MARKERS: tuple[str, ...] = (
    "Esc to cancel",
    "Select an option",
    "[y/N]",
    "[Y/n]",
    "Proceed?",
    "Allow once",
    "Do you want to",
)

EMPTY_PROMPT_MARKERS: tuple[str, ...] = (">", "❯", "›")

_VERSION_BIN_RE = re.compile(r"^\d+\.\d+\.\d+")


def parse_extra_agents(raw: str | None = None) -> set[str]:
    source = raw if raw is not None else os.environ.get("TMUX_IRC_AGENTS", "")
    return {tok.strip().lower() for tok in source.split(",") if tok.strip()}


def detect_agent(
    cmd: str,
    pane_pid: int = 0,
    extra_agents: Iterable[str] | None = None,
) -> str | None:
    """Return canonical agent name if cmd/process is a supported AI coding agent, else None."""
    allowed = set(DEFAULT_AGENTS)
    if extra_agents:
        allowed.update(a.strip().lower() for a in extra_agents if a.strip())

    low = (cmd or "").strip().lower()
    if low in allowed:
        return low

    # Claude Code often runs under a versioned binary name like "2.1.339"
    if _VERSION_BIN_RE.match(low):
        if pane_pid > 0:
            try:
                exe = os.readlink(f"/proc/{pane_pid}/exe").lower()
                if "/claude/" in exe or exe.endswith("/claude"):
                    return "claude"
            except OSError:
                pass
        return "claude"

    return None


def sanitize_single_line(message: str) -> str:
    """Collapse CR/LF and redundant whitespace so send-keys never triggers premature submits."""
    return " ".join(message.replace("\r", " ").replace("\n", " ").split())


def is_pane_safe_for_input(
    captured_text: str,
    in_mode: str,
    require_empty_prompt: bool = True,
) -> tuple[bool, str]:
    """Verify a pane is not in copy-mode, not showing a modal dialog, and has an empty prompt."""
    if str(in_mode) != "0":
        return False, f"pane_in_mode={in_mode}"

    non_empty = [line for line in captured_text.splitlines() if line.strip()]
    tail = non_empty[-15:]
    joined = "\n".join(tail)

    for marker in MODAL_MARKERS:
        if marker in joined:
            return False, f"modal detected ({marker})"

    if require_empty_prompt:
        has_empty_prompt = any(line.rstrip() in EMPTY_PROMPT_MARKERS for line in tail)
        if not has_empty_prompt:
            return False, "no empty prompt marker (>, ❯, ›) in bottom 15 lines"

    return True, "ok"
