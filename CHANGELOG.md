# Changelog

All notable changes to `tmux-irc` will be documented in this file.

## [0.1.0] - 2026-12-09

### Added
- Zero-dependency local IRC-style `#channel` logs (`~/.local/state/tmux-irc/<channel>.log`) with `flock`-safe concurrent appends.
- Prompt-safe broadcasting (`tmux-irc broadcast`) and targeted DMs (`tmux-irc send -t`) across sibling tmux AI coding agent panes (`Claude Code`, `Codex`, `OpenCode`, `Gemini CLI`, `Antigravity agy`, `Aider`, plus custom `--agents`).
- Multi-layer input safety guardrails: copy-mode guard, permission/modal dialog guard, unsent-draft guard, strict self-pane exclusion, single-line newline sanitization, and `--dry-run` preview.
- Live IRC channel reader (`tmux-irc read -f`), roster (`tmux-irc who`), channel list (`tmux-irc channels`), log-only posting (`tmux-irc post`), and diagnostics (`tmux-irc doctor`).
- TPM plugin loader (`tmux-irc.tmux`) with `prefix + M` live popup viewer (`display-popup`) and standalone installer (`install.sh`).
