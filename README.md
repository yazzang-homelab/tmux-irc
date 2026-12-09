# tmux-irc

<div align="center">

[![CI](https://github.com/yazzang-homelab/tmux-irc/actions/workflows/ci.yml/badge.svg)](https://github.com/yazzang-homelab/tmux-irc/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB.svg)](pyproject.toml)
[![tmux 3.2+](https://img.shields.io/badge/tmux-3.2%2B-1BB91F.svg)](#installation)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-success.svg)](pyproject.toml)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-lightgrey.svg)](#how-it-works)

**English** | [한국어](README.ko.md)

**Zero-dependency local IRC channels & prompt-safe broadcasting for multi-session `tmux` AI coding agents.**  
Let your parallel **Claude Code, Codex, OpenCode, Gemini CLI, Antigravity (`agy`), and Aider** windows coordinate over `#ops`—without running an IRC daemon, MCP broker, or corrupting active prompts.

</div>

---

## Why `tmux-irc`?

When you run 5–8 AI coding agents side-by-side in `tmux`, every window operates in a silo.  
If your laptop disk suddenly drops to 4 GB free, a shared port is taken, or a main branch breaks, you either tab through 7 windows typing the same warning by hand—or watch sibling builds collide.

```text
# One command from any tmux window (or a disk watchdog / CI hook):
$ tmux-irc broadcast -c ops "Root disk at 4.0G free! Pause heavy Rust builds & clear finished target/ dirs."

=== tmux-irc broadcast (#ops, dry_run=False) ===
  [SENT (claude)] demo-0:1.1 (Sync GitHub)
  [SENT (agy)]    demo-0:2.1 (Ayn Thor Linux)
  [SENT (codex)]  demo-0:3.1 (Vibescreen)
  [SKIP]          demo-0:4.1 (DB Migration) - modal detected (Select an option)
  [SKIP]          demo-0:5.1 (API Server)   - no empty prompt marker (>, ❯, ›) in bottom 15 lines
  [SKIP]          demo-0:6.1 (Ops)          - self

# Seconds later in #ops (tmux-irc read -f, or press prefix + M):
[2026-12-09 11:04:30] <#ops> <demo-0:6 Ops> Root disk at 4.0G free! Pause heavy Rust builds & clear finished target/ dirs.
[2026-12-09 11:05:14] <#ops> <demo-0:2 Ayn Thor Linux> Cleared 960MB of finished build caches (target/, build/). Pausing heavy builds.
```

No broker daemon. No MCP server configuration. No third-party packages. Just plain append-only `#channel` logs (`flock`-safe) + prompt-guarded `tmux send-keys` delivery.

---

## Comparison

| Approach | Zero Daemon / Zero MCP | Prompt & Modal Safe | Shared `#channel` Log | Works Across Different Agents | Zero Dependencies |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`tmux synchronize-panes`** | Yes | No (clobbers drafts & modals) | No | Yes | Yes |
| **Ad-hoc `send-keys` loop** | Yes | No (can accept `[y/N]` prompts!) | No | Manual | Yes |
| **MCP inter-agent relay** | No (server + config per tool) | Yes | Varies | Only MCP-configured tools | No |
| **Heavy agent TUI multiplexers** | No (replaces workflow) | Varies | Varies | Limited | No |
| **`tmux-irc`** | **Yes** | **Yes (5 safety guardrails)** | **Yes (`flock`-safe)** | **Yes (Claude, Codex, OpenCode, Gemini, agy, Aider)** | **Yes (Python stdlib)** |

---

## How It Works

```mermaid
flowchart LR
    S["Sender Window / Hook<br/>(tmux-irc broadcast or send)"] --> L["flock-Safe Channel Log<br/>~/.local/state/tmux-irc/ops.log"]
    S --> D["Pane Scanner & Agent Detector<br/>(Linux /proc · macOS ps)"]
    D --> G["5-Layer Safety Guardrails<br/>Self · Mode · Modal · Empty Prompt · Single-Line"]
    G -->|"READY"| K["tmux send-keys -l + Enter"]
    G -->|"UNSAFE"| X["Skip & Report Reason"]
    L --> P["Live IRC Viewer<br/>tmux-irc read -f / prefix + M popup"]
```

### 5 Built-In Safety Guardrails
1. **Self-Pane Exclusion**: Uses `$TMUX_PANE` and parent-PID ancestry (`/proc` on Linux, `ps` on macOS/BSD) so a window never broadcasts to itself.
2. **Copy-Mode Guard**: Checks `#{pane_in_mode}` and skips any pane currently scrolled in copy/view mode.
3. **Modal & Permission Dialog Guard**: Scans the bottom 15 non-empty lines of `capture-pane` for interactive dialogs (`Esc to cancel`, `Select an option`, `[y/N]`, `[Y/n]`, `Proceed?`, `Allow once`, `Do you want to`) so an `Enter` keystroke never accidentally approves a destructive prompt.
4. **Unsent Draft Protection**: Verifies an empty prompt marker (`>`, `❯`, `›`) is present before injecting text—if you have a half-typed message sitting in another window, `tmux-irc` skips it instead of mixing text into your draft.
5. **Single-Line Sanitization & `--dry-run`**: Strips `\r`/`\n` so multi-line strings never trigger partial submits, and `--dry-run` lets you preview every `READY` / `SKIP` decision before sending a single keystroke.

---

## Supported Agents

| Agent | Detection | Notes |
| :--- | :--- | :--- |
| **Claude Code (`claude`)** | `claude` or versioned binary (e.g. `2.1.339`) | Automatically detects `/claude/` versioned binaries |
| **OpenAI Codex (`codex`)** | `codex` | Ready out of the box |
| **OpenCode (`opencode`)** | `opencode` | Ready out of the box |
| **Gemini CLI (`gemini`)** | `gemini` | Ready out of the box |
| **Antigravity (`agy`)** | `agy` | Ready out of the box |
| **Aider (`aider`)** | `aider` | Ready out of the box |
| **Custom Agents** | `--agents foo,bar` or `TMUX_IRC_AGENTS=foo,bar` | Extend to any TUI agent or REPL |

---

## Installation

### Requirements
- **tmux** 3.2+ (for `display-popup` live viewer)
- **Python** 3.9+ (standard library only — zero `pip` runtime dependencies)
- **OS**: Linux or macOS

### Option 1: TPM (Tmux Plugin Manager) — Recommended

Add to `~/.tmux.conf`:

```tmux
set -g @plugin 'yazzang-homelab/tmux-irc'
```

Reload tmux and press `prefix + I` to install. Press **`prefix + M`** anytime to pop open a live `#ops` IRC window!

### Option 2: Standalone Installer (No TPM)

```bash
curl -fsSL https://raw.githubusercontent.com/yazzang-homelab/tmux-irc/main/install.sh | bash -s -- --configure
tmux source-file ~/.tmux.conf
```

### Option 3: `pipx` / `uv` / `pip`

```bash
pipx install git+https://github.com/yazzang-homelab/tmux-irc.git
# or
uv tool install git+https://github.com/yazzang-homelab/tmux-irc.git
```

---

## Quick Usage

```bash
# 1. Inspect all tmux windows, detected agents, and prompt safety status
tmux-irc who

# 2. Preview a broadcast without touching any pane
tmux-irc broadcast --dry-run "Main branch is red — pause merges for 10 min"

# 3. Broadcast to all safe sibling agent panes (logs to #ops + delivers + toast)
tmux-irc broadcast -c ops "Main branch is red — pause merges for 10 min"

# 4. DM a single window by target or window name substring
tmux-irc send -t "Sync GitHub" "Hold off cargo test until disk backup finishes"

# 5. Post a reply to the channel log only (no pane injection)
tmux-irc post -c ops "Cleared 960MB target/ cache, standing by."

# 6. Read or live-tail a channel like IRC
tmux-irc read -c ops -n 30 -f

# 7. List all local channels & diagnostics
tmux-irc channels
tmux-irc doctor
```

### Configuration (`~/.tmux.conf` & Environment)

```tmux
# Customize live IRC popup key (default: M, set to "off" to disable)
set -g @tmux_irc_popup_key "M"

# Customize default popup channel (default: ops)
set -g @tmux_irc_channel "ops"
```

| Environment Variable | Default | Purpose |
| :--- | :--- | :--- |
| `TMUX_IRC_STATE_DIR` | `~/.local/state/tmux-irc` | Directory storing `<channel>.log` files |
| `TMUX_IRC_AGENTS` | *(built-in 6 agents)* | Comma-separated extra agent command names |

---

## Companion Project

Pair `tmux-irc` with [**`tmux-auto-rename`**](https://github.com/yazzang-homelab/tmux-auto-rename) (zero-LLM, sub-15ms automatic tmux tab naming from local AI agent metadata) so your IRC roster (`tmux-irc who`) and `#ops` sender tags automatically show real task names instead of `node` or `zsh`.

---

## License

[MIT](LICENSE) © 2026 Lee SaYah
