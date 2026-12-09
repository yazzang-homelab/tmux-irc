"""CLI entry point for tmux-irc."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

from . import __version__
from .channel import (
    append_message,
    channel_path,
    clear_channel,
    get_state_dir,
    list_channels,
    read_messages,
    sanitize_channel,
)
from .safety import (
    detect_agent,
    is_pane_safe_for_input,
    parse_extra_agents,
    sanitize_single_line,
)
from .tmux_client import (
    capture_pane,
    display_toast,
    list_panes,
    run_tmux,
    send_text_and_enter,
)


def _sender_label(panes: list[dict[str, Any]]) -> str:
    for p in panes:
        if p["is_self"]:
            return f"{p['win_ref']} {p['win_name']}".strip()
    return "tmux-irc"


def resolve_target_pane(panes: list[dict[str, Any]], query: str) -> dict[str, Any]:
    q = query.strip()
    exact = [p for p in panes if q in (p["target"], p["win_ref"], p["pane_id"])]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        names = ", ".join(f"{p['target']}({p['win_name']})" for p in exact)
        raise ValueError(f"Ambiguous target {query!r}: matches {names}")

    low = q.lower()
    fuzzy = [p for p in panes if low in p["win_name"].lower()]
    if len(fuzzy) == 1:
        return fuzzy[0]
    if len(fuzzy) > 1:
        names = ", ".join(f"{p['target']}({p['win_name']})" for p in fuzzy)
        raise ValueError(f"Ambiguous window name {query!r}: matches {names}")
    raise ValueError(f"No tmux pane matched target {query!r}")


def cmd_who(args: argparse.Namespace) -> int:
    panes = list_panes(socket_name=args.socket)
    extra = parse_extra_agents(args.agents)
    rows = []
    for p in panes:
        agent = detect_agent(p["cmd"], p["pane_pid"], extra)
        safe, reason = (False, "self") if p["is_self"] else (True, "ok")
        if not p["is_self"] and agent:
            try:
                cap = capture_pane(p["target"], socket_name=args.socket)
                safe, reason = is_pane_safe_for_input(cap, p["in_mode"])
            except Exception as exc:
                safe, reason = False, str(exc)
        elif not p["is_self"]:
            safe, reason = False, f"non-agent ({p['cmd']})"
        rows.append({**p, "agent": agent, "safe": safe, "reason": reason})

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    for r in rows:
        mark = " (SELF)" if r["is_self"] else ""
        ag = r["agent"] or "-"
        status = "READY" if r["safe"] else f"SKIP:{r['reason']}"
        print(
            f"{r['target']:12s}  agent={ag:9s}  cmd={r['cmd']:10s}  "
            f"status={status:24s}  win={r['win_name']}{mark}"
        )
    return 0


def cmd_channels(_args: argparse.Namespace) -> int:
    items = list_channels()
    if not items:
        print(f"(no channels yet in {get_state_dir()})")
        return 0
    for name, count, mtime in items:
        ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mtime))
        print(f"#{name:16s}  messages={count:<5d}  updated={ts}")
    return 0


def cmd_post(args: argparse.Namespace) -> int:
    try:
        panes = list_panes(socket_name=args.socket)
        sender = _sender_label(panes)
    except Exception:
        sender = "cli"
    clean = sanitize_single_line(args.message)
    line = append_message(args.channel, sender, clean)
    print(f"POSTED: {line}")
    return 0


def cmd_read(args: argparse.Namespace) -> int:
    ch = sanitize_channel(args.channel)
    lines = read_messages(ch, limit=args.lines)
    if not lines and not args.follow:
        print(f"(channel #{ch} is empty)")
        return 0
    for line in lines:
        print(line, flush=True)
    if not args.follow:
        return 0

    path = channel_path(ch)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            fh.seek(0, 2)
            while True:
                line = fh.readline()
                if line:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                else:
                    time.sleep(0.3)
    except KeyboardInterrupt:
        return 0


def cmd_clear(args: argparse.Namespace) -> int:
    ch = sanitize_channel(args.channel)
    removed = clear_channel(ch)
    print(f"Cleared #{ch}" if removed else f"Channel #{ch} did not exist")
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    panes = list_panes(socket_name=args.socket)
    sender = _sender_label(panes)
    target_pane = resolve_target_pane(panes, args.target)
    if target_pane["is_self"]:
        print("Refusing to send to self pane.", file=sys.stderr)
        return 2

    ch = sanitize_channel(args.channel)
    clean = sanitize_single_line(args.message)
    irc_line = f"[#{ch} IRC DM | from {sender}] {clean}"

    cap = capture_pane(target_pane["target"], socket_name=args.socket)
    ok, reason = is_pane_safe_for_input(
        cap, target_pane["in_mode"], require_empty_prompt=not args.force
    )
    if not ok:
        print(f"[SKIP] {target_pane['target']} ({target_pane['win_name']}) - {reason}")
        return 1

    if args.dry_run:
        print(f"[DRY-RUN OK] {target_pane['target']} ({target_pane['win_name']}): {irc_line}")
        return 0

    append_message(ch, sender, f"@{target_pane['win_name']} {clean}")
    send_text_and_enter(target_pane["target"], irc_line, socket_name=args.socket)
    print(f"[SENT] {target_pane['target']} ({target_pane['win_name']})")
    return 0


def cmd_broadcast(args: argparse.Namespace) -> int:
    panes = list_panes(socket_name=args.socket)
    sender = _sender_label(panes)
    extra = parse_extra_agents(args.agents)
    ch = sanitize_channel(args.channel)
    clean = sanitize_single_line(args.message)
    irc_line = f"[#{ch} IRC | from {sender}] {clean}"

    if not args.dry_run:
        append_message(ch, sender, clean)

    sent: list[tuple[str, str, str]] = []
    skipped: list[tuple[str, str, str]] = []
    for p in panes:
        if args.session and p["session"] != args.session:
            continue
        if p["is_self"]:
            skipped.append((p["target"], p["win_name"], "self"))
            continue
        agent = detect_agent(p["cmd"], p["pane_pid"], extra)
        if not agent:
            skipped.append((p["target"], p["win_name"], f"non-agent cmd={p['cmd']}"))
            continue
        try:
            cap = capture_pane(p["target"], socket_name=args.socket)
            ok, reason = is_pane_safe_for_input(
                cap, p["in_mode"], require_empty_prompt=not args.force
            )
        except Exception as exc:
            ok, reason = False, str(exc)
        if not ok:
            skipped.append((p["target"], p["win_name"], reason))
            continue
        if args.dry_run:
            sent.append((p["target"], p["win_name"], f"DRY-RUN OK ({agent})"))
        else:
            send_text_and_enter(p["target"], irc_line, socket_name=args.socket)
            sent.append((p["target"], p["win_name"], f"SENT ({agent})"))

    if not args.dry_run and not args.no_toast and sent:
        display_toast(f"[#{ch} IRC] Broadcast sent to {len(sent)} pane(s)", socket_name=args.socket)

    print(f"=== tmux-irc broadcast (#{ch}, dry_run={args.dry_run}) ===")
    for target, win_name, status in sent:
        print(f"  [{status}] {target} ({win_name})")
    for target, win_name, reason in skipped:
        print(f"  [SKIP] {target} ({win_name}) - {reason}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    print(f"tmux-irc : {__version__}")
    print(f"Python   : {sys.version.split()[0]}")
    try:
        tmux_ver = run_tmux("-V", socket_name=args.socket).strip()
        print(f"tmux     : {tmux_ver}")
    except Exception as exc:
        print(f"tmux     : ERROR ({exc})")
        return 1
    print(f"State dir: {get_state_dir()}")
    try:
        panes = list_panes(socket_name=args.socket)
        extra = parse_extra_agents(args.agents)
        agents = [
            f"{p['target']}({detect_agent(p['cmd'], p['pane_pid'], extra)})"
            for p in panes
            if detect_agent(p["cmd"], p["pane_pid"], extra)
        ]
        print(f"Panes    : {len(panes)} total, {len(agents)} agent pane(s): {', '.join(agents) or 'none'}")
    except Exception as exc:
        print(f"Panes    : not in active tmux server ({exc})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tmux-irc",
        description="Zero-dependency local IRC channels & prompt-safe broadcast for tmux AI agents.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-L", "--socket", default=None, help="Optional tmux socket name")
    parser.add_argument(
        "--agents",
        default=None,
        help="Comma-separated extra agent command names (or set TMUX_IRC_AGENTS)",
    )
    sub = parser.add_subparsers(dest="subcmd", required=True)

    p_who = sub.add_parser("who", help="List tmux panes and agent readiness")
    p_who.add_argument("--json", action="store_true", help="Output JSON")

    sub.add_parser("channels", help="List local #channels")

    p_post = sub.add_parser("post", help="Append message to channel log only")
    p_post.add_argument("-c", "--channel", default="ops")
    p_post.add_argument("message")

    p_read = sub.add_parser("read", help="Read or follow a local #channel")
    p_read.add_argument("-c", "--channel", default="ops")
    p_read.add_argument("-n", "--lines", type=int, default=20)
    p_read.add_argument("-f", "--follow", action="store_true", help="Live-tail new messages")

    p_clear = sub.add_parser("clear", help="Clear a local #channel log")
    p_clear.add_argument("-c", "--channel", default="ops")

    p_send = sub.add_parser("send", help="DM a specific tmux pane/window with safety checks")
    p_send.add_argument("-c", "--channel", default="ops")
    p_send.add_argument("-t", "--target", required=True, help="Pane target (e.g. demo-0:2 or window name)")
    p_send.add_argument("--dry-run", action="store_true")
    p_send.add_argument("--force", action="store_true", help="Skip empty-prompt check (still blocks copy-mode/modals)")
    p_send.add_argument("message")

    p_bc = sub.add_parser("broadcast", help="Log and safely broadcast to sibling agent panes")
    p_bc.add_argument("-c", "--channel", default="ops")
    p_bc.add_argument("--session", default=None, help="Limit broadcast to a single tmux session")
    p_bc.add_argument("--dry-run", action="store_true")
    p_bc.add_argument("--force", action="store_true", help="Skip empty-prompt check (still blocks copy-mode/modals)")
    p_bc.add_argument("--no-toast", action="store_true", help="Suppress tmux status toast")
    p_bc.add_argument("message")

    sub.add_parser("doctor", help="Check tmux, Python, state directory, and detected agents")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "who": cmd_who,
        "channels": cmd_channels,
        "post": cmd_post,
        "read": cmd_read,
        "clear": cmd_clear,
        "send": cmd_send,
        "broadcast": cmd_broadcast,
        "doctor": cmd_doctor,
    }
    try:
        return dispatch[args.subcmd](args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"tmux error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
