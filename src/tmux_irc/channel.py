"""Local IRC-style append-only channel log storage with flock concurrency safety."""

from __future__ import annotations

import fcntl
import os
import re
import time
from pathlib import Path

_CHANNEL_RE = re.compile(r"^[a-zA-Z0-9._-]+$")


def get_state_dir() -> Path:
    override = os.environ.get("TMUX_IRC_STATE_DIR")
    if override:
        return Path(override).expanduser()
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg:
        return Path(xdg).expanduser() / "tmux-irc"
    return Path.home() / ".local" / "state" / "tmux-irc"


def sanitize_channel(name: str) -> str:
    clean = name.strip().lstrip("#")
    if not clean or not _CHANNEL_RE.match(clean):
        raise ValueError(f"Invalid channel name: {name!r} (use letters, digits, ., _, -)")
    return clean


def channel_path(channel: str) -> Path:
    return get_state_dir() / f"{sanitize_channel(channel)}.log"


def append_message(channel: str, sender: str, message: str) -> str:
    clean_ch = sanitize_channel(channel)
    path = channel_path(clean_ch)
    path.parent.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] <#{clean_ch}> <{sender}> {message}"
    with open(path, "a", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.write(line + "\n")
            fh.flush()
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    return line


def read_messages(channel: str, limit: int = 20) -> list[str]:
    path = channel_path(channel)
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if limit <= 0:
        return lines
    return lines[-limit:]


def list_channels() -> list[tuple[str, int, float]]:
    state_dir = get_state_dir()
    if not state_dir.is_dir():
        return []
    out: list[tuple[str, int, float]] = []
    for entry in sorted(state_dir.glob("*.log")):
        try:
            st = entry.stat()
            count = sum(1 for _ in entry.open("r", encoding="utf-8", errors="replace"))
            out.append((entry.stem, count, st.st_mtime))
        except OSError:
            continue
    out.sort(key=lambda item: item[2], reverse=True)
    return out


def clear_channel(channel: str) -> bool:
    path = channel_path(channel)
    if not path.exists():
        return False
    path.unlink()
    return True
