# Contributing to `tmux-irc`

Contributions, bug reports, and ideas are welcome!

## Development Setup

```bash
git clone https://github.com/yazzang-homelab/tmux-irc.git
cd tmux-irc
python3 -m pip install -e . pytest
pytest -v
bash -n tmux-irc.tmux install.sh
```

## Guidelines
- Keep runtime dependencies at **zero** (Python 3.9+ standard library only).
- Preserve compatibility with both **Linux** and **macOS**.
- Add unit tests in `tests/` for any new safety rule, agent detector, or CLI subcommand.
