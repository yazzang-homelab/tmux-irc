#!/usr/bin/env bash
set -euo pipefail

CURRENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLI_BIN="$CURRENT_DIR/bin/tmux-irc"

get_opt() {
    local opt="$1"
    local default_val="$2"
    local val
    val="$(tmux show-option -gqv "$opt" 2>/dev/null || true)"
    if [ -n "$val" ]; then
        printf '%s' "$val"
    else
        printf '%s' "$default_val"
    fi
}

POPUP_KEY="$(get_opt "@tmux_irc_popup_key" "M")"
DEFAULT_CHANNEL="$(get_opt "@tmux_irc_channel" "ops")"

if [ "$POPUP_KEY" != "off" ] && [ "$POPUP_KEY" != "none" ]; then
    tmux bind-key "$POPUP_KEY" display-popup -E -w 85% -h 75% \
        -T " tmux-irc #${DEFAULT_CHANNEL} (Ctrl+C to close) " \
        "\"$CLI_BIN\" read -c \"$DEFAULT_CHANNEL\" -n 40 -f"
fi
