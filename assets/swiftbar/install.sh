#!/bin/bash
# One-time SwiftBar setup for this skill. usage: install.sh [STORE ...]
# STORE = <app repo>/marketing of the app's main checkout; each one is added to ~/.config/ios-aso-copilot/stores,
# as an absolute path. Needs SwiftBar (brew install --cask swiftbar). Safe to run again: it repoints the link and
# adds only new stores. A plugin folder SwiftBar already uses is kept, unless SWIFTBAR_PLUGINS names another.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd -P)
CURRENT=$(defaults read com.ameba.SwiftBar PluginDirectory 2>/dev/null || true)
PLUG="${SWIFTBAR_PLUGINS:-${CURRENT:-$HOME/.config/swiftbar}}"
CONF="${ASO_STORES:-$HOME/.config/ios-aso-copilot/stores}"

for arg in "$@"; do
  [ -d "$arg" ] || { echo "No store at: $arg" >&2; exit 2; }
done
chmod +x "$HERE/ios-aso-copilot.5m.sh" "$HERE/aso-run.sh"
mkdir -p "$PLUG" "$(dirname "$CONF")"
ln -sfn "$HERE/ios-aso-copilot.5m.sh" "$PLUG/ios-aso-copilot.5m.sh"
touch "$CONF"
for arg in "$@"; do
  store=$(cd "$arg" && pwd -P)
  grep -qxF -- "$store" "$CONF" || echo "$store" >> "$CONF"
done
[ "$PLUG" = "$CURRENT" ] || defaults write com.ameba.SwiftBar PluginDirectory -string "$PLUG"

if pgrep -x SwiftBar > /dev/null; then
  osascript -e 'quit app "SwiftBar"' || true
  sleep 1
fi
open -a SwiftBar || echo "SwiftBar is not installed: brew install --cask swiftbar"

echo "Plugin: $PLUG/ios-aso-copilot.5m.sh -> $HERE/ios-aso-copilot.5m.sh"
echo "Stores ($CONF):"
sed 's/^/  /' "$CONF"
