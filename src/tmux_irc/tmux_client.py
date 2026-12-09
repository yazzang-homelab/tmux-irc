"""Thin subprocess wrapper around the tmux CLI with Linux & macOS self-pane detection."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any


def run_tmux(*args: str, socket_name: str | None = None, timeout: float = 3.0) -> str:
    cmd = ["tmux"]
    if socket_name:
        cmd.extend(["-L", socket_name])
    cmd.extend(args)
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"tmux {' '.join(args)} failed (rc={res.returncode})")
    return res.stdout


def ancestor_pids(pid: int) -> set[int]:
    """Walk parent PIDs using Linux /proc fast path with POSIX ps fallback (macOS/BSD)."""
    anc = {pid}
    cur = pid
    for _ in range(32):
        ppid = _get_ppid(cur)
        if ppid <= 1 or ppid in anc:
            break
        anc.add(ppid)
        cur = ppid
    return anc


def _get_ppid(pid: int) -> int:
    stat_path = Path(f"/proc/{pid}/stat")
    if stat_path.exists():
        try:
            stat = stat_path.read_text(encoding="utf-8", errors="replace")
            after = stat[stat.rfind(")") + 2 :].split()
            return int(after[1])
        except Exception:
            return 0
    try:
        out = subprocess.check_output(
            ["ps", "-o", "ppid=", "-p", str(pid)],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2.0,
        ).strip()
        return int(out) if out.isdigit() else 0
    except Exception:
        return 0


def list_panes(socket_name: str | None = None) -> list[dict[str, Any]]:
    fmt = (
        "#{pane_id}\t#{session_name}:#{window_index}.#{pane_index}\t"
        "#{session_name}\t#{session_name}:#{window_index}\t"
        "#{window_name}\t#{pane_current_command}\t#{pane_in_mode}\t"
        "#{pane_pid}\t#{pane_current_path}"
    )
    out = run_tmux("list-panes", "-a", "-F", fmt, socket_name=socket_name)
    my_pane_id = os.environ.get("TMUX_PANE", "")
    my_anc = ancestor_pids(os.getpid())
    panes: list[dict[str, Any]] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 9:
            continue
        pane_id, target, session, win_ref, win_name, cmd, in_mode, pane_pid_s, pane_path = parts
        pane_pid = int(pane_pid_s) if pane_pid_s.isdigit() else 0
        is_self = (bool(my_pane_id) and pane_id == my_pane_id) or (pane_pid in my_anc)
        panes.append(
            {
                "pane_id": pane_id,
                "target": target,
                "session": session,
                "win_ref": win_ref,
                "win_name": win_name,
                "cmd": cmd,
                "in_mode": in_mode,
                "pane_pid": pane_pid,
                "pane_path": pane_path,
                "is_self": is_self,
            }
        )
    return panes


def capture_pane(target: str, socket_name: str | None = None) -> str:
    return run_tmux("capture-pane", "-p", "-t", target, socket_name=socket_name)


def send_text_and_enter(
    target: str,
    text: str,
    delay: float = 0.2,
    socket_name: str | None = None,
) -> None:
    run_tmux("send-keys", "-t", target, "-l", text, socket_name=socket_name)
    if delay > 0:
        time.sleep(delay)
    run_tmux("send-keys", "-t", target, "Enter", socket_name=socket_name)


def display_toast(message: str, duration_ms: int = 4000, socket_name: str | None = None) -> None:
    try:
        run_tmux("display-message", "-d", str(duration_ms), message, socket_name=socket_name)
    except Exception:
        pass
