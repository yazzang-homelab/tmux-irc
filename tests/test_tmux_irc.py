"""Unit & isolated-socket integration tests for tmux-irc."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from tmux_irc.channel import (
    append_message,
    clear_channel,
    list_channels,
    read_messages,
    sanitize_channel,
)
from tmux_irc.cli import main, resolve_target_pane
from tmux_irc.safety import (
    detect_agent,
    is_pane_safe_for_input,
    sanitize_single_line,
)


def test_sanitize_channel():
    assert sanitize_channel("ops") == "ops"
    assert sanitize_channel("#build-alerts_1.0") == "build-alerts_1.0"
    with pytest.raises(ValueError):
        sanitize_channel("../etc/passwd")
    with pytest.raises(ValueError):
        sanitize_channel("bad channel")


def test_channel_append_read_list_clear(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("TMUX_IRC_STATE_DIR", str(tmp_path))
    line1 = append_message("ops", "demo:1 A", "disk at 4G")
    line2 = append_message("#ops", "demo:2 B", "cleaned 960MB")
    assert "<#ops>" in line1 and "disk at 4G" in line1
    assert read_messages("ops", limit=10) == [line1, line2]
    assert read_messages("ops", limit=1) == [line2]

    channels = list_channels()
    assert len(channels) == 1
    assert channels[0][0] == "ops"
    assert channels[0][1] == 2

    assert clear_channel("ops") is True
    assert clear_channel("ops") is False
    assert read_messages("ops") == []


def test_detect_agent():
    assert detect_agent("claude") == "claude"
    assert detect_agent("agy") == "agy"
    assert detect_agent("codex") == "codex"
    assert detect_agent("opencode") == "opencode"
    assert detect_agent("gemini") == "gemini"
    assert detect_agent("aider") == "aider"
    assert detect_agent("2.1.339") == "claude"
    assert detect_agent("bash") is None
    assert detect_agent("my-custom-agent", extra_agents=["my-custom-agent"]) == "my-custom-agent"


def test_sanitize_single_line():
    assert sanitize_single_line("hello\nworld\r\n  again  ") == "hello world again"


def test_safety_guardrails():
    # Empty prompt markers pass
    for marker in (">", "❯", "›"):
        ok, reason = is_pane_safe_for_input(f"Some output\n---\n{marker}\n---", "0")
        assert ok is True, reason

    # Copy-mode blocked
    ok, reason = is_pane_safe_for_input(">\n", "1")
    assert ok is False and "pane_in_mode" in reason

    # Modal dialogs blocked even with empty prompt
    for modal in ("Esc to cancel", "Select an option", "Continue? [y/N]", "Proceed?"):
        ok, reason = is_pane_safe_for_input(f"{modal}\n>\n", "0")
        assert ok is False and "modal" in reason

    # Unsent user draft blocked
    ok, reason = is_pane_safe_for_input("Output\n> half typed user prompt\n", "0")
    assert ok is False and "no empty prompt" in reason

    # --force skips empty prompt check but STILL blocks modals and copy-mode
    ok, _ = is_pane_safe_for_input("Output\n> half typed\n", "0", require_empty_prompt=False)
    assert ok is True
    ok, _ = is_pane_safe_for_input("Select an option\n", "0", require_empty_prompt=False)
    assert ok is False
    ok, _ = is_pane_safe_for_input("Output\n", "1", require_empty_prompt=False)
    assert ok is False


def test_resolve_target_pane():
    panes = [
        {"pane_id": "%1", "target": "work:1.1", "win_ref": "work:1", "win_name": "Backend API"},
        {"pane_id": "%2", "target": "work:2.1", "win_ref": "work:2", "win_name": "Frontend UI"},
        {"pane_id": "%3", "target": "work:3.1", "win_ref": "work:3", "win_name": "Backend Worker"},
    ]
    assert resolve_target_pane(panes, "work:2.1")["pane_id"] == "%2"
    assert resolve_target_pane(panes, "%1")["pane_id"] == "%1"
    assert resolve_target_pane(panes, "frontend")["pane_id"] == "%2"
    with pytest.raises(ValueError, match="Ambiguous"):
        resolve_target_pane(panes, "backend")
    with pytest.raises(ValueError, match="No tmux pane"):
        resolve_target_pane(panes, "nonexistent")


@pytest.mark.skipif(shutil.which("tmux") is None, reason="tmux not installed")
def test_live_isolated_tmux_socket(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.setenv("TMUX_IRC_STATE_DIR", str(tmp_path))
    monkeypatch.delenv("TMUX_PANE", raising=False)
    sock = f"tmux-irc-test-{os.getpid()}"
    try:
        subprocess.run(
            ["tmux", "-L", sock, "new-session", "-d", "-s", "demo", "-n", "worker"],
            check=True,
        )
        time.sleep(0.2)
        rc = main(["-L", sock, "doctor"])
        assert rc == 0
        out = capsys.readouterr().out
        assert "tmux-irc" in out

        rc = main(["-L", sock, "post", "-c", "ops", "hello from integration test"])
        assert rc == 0
        assert "hello from integration test" in read_messages("ops")[0]
    finally:
        subprocess.run(
            ["tmux", "-L", sock, "kill-server"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
