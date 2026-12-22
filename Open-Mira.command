#!/bin/sh
py="$HOME/.mira-paw/runtime/bin/python3"
player="$HOME/.gemini/config/plugins/mira-paw/scripts/control.py"
if [ ! -x "$py" ] || [ ! -f "$player" ]; then
    echo "Run Install-macOS.command once before opening Mira."
    exit 1
fi
exec "$py" -B -E -s "$player"
