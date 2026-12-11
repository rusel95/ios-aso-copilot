#!/bin/bash
# <xbar.title>iOS ASO Copilot</xbar.title>
# <xbar.version>v1.0</xbar.version>
# <xbar.desc>Menu-bar view of the ios-aso-copilot stores: hypotheses due, last rank sweep, collect, page and publish. Reads files only; the actions open Terminal.</xbar.desc>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
#
# Stores to show: one path per line in ~/.config/ios-aso-copilot/stores (override with ASO_STORES).
# A store is <app repo>/marketing of the app's main checkout. Setup: install.sh next to this file.

HERE=$(cd "$(dirname "$(readlink "$0" || echo "$0")")" && pwd -P)
. "$HERE/common.sh"
RUN="$HERE/aso-run.sh"
CONF="${ASO_STORES:-$HOME/.config/ios-aso-copilot/stores}"
TODAY=$(date +%F)

# A heartbeat, so "is SwiftBar running the plugin?" has an answer without looking at the menu bar.
mkdir -p "$HOME/.cache/ios-aso-copilot" && date +%FT%T > "$HOME/.cache/ios-aso-copilot/swiftbar-last-run"

stores=()
if [ -f "$CONF" ]; then
  while IFS= read -r line || [ -n "$line" ]; do         # a last line with no newline is a store too
    line="${line%%#*}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    [ -n "$line" ] && stores+=("${line/#\~/$HOME}")
  done < "$CONF"
fi
if [ ${#stores[@]} -eq 0 ]; then
  echo "ASO ?"
  echo "---"
  echo "No stores yet: add one path per line to $CONF"
  exit 0
fi

# One sweep at a time per machine: Apple's search limit is shared by every app and project.
RUNNING=$(sweep_pid)

total_due=0
unread=0              # a store that could not be read leaves the title unknown, never all clear
body=""
add() { body+="$1"$'\n'; }

for S in "${stores[@]}"; do
  name=$(basename "$(dirname "$S")")
  if [ ! -d "$S" ]; then
    unread=1
    add "$name: store not found | color=red"
    add "--$S"
    continue
  fi

  summary=$("$PY" "$COPILOT" ledger --store "$S" report --as-of "$TODAY" 2>/dev/null | grep -m1 -E '^[0-9]+ judged')
  due=$(sed -n 's/.* \([0-9][0-9]*\) due.*/\1/p' <<<"$summary")
  notshipped=$(sed -n 's/.* \([0-9][0-9]*\) not shipped.*/\1/p' <<<"$summary")
  [ -n "$due" ] || unread=1
  total_due=$((total_due + ${due:-0}))

  # The newest day a sweep read something: a failed request is not a read (the ledger report counts the same way).
  last=$(awk -F, 'NR>1 { sub(/\r$/, "") } NR>1 && $1 ~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/ && $NF != "error" && $1 > m { m = $1 }
                  END { print m }' "$S/metrics/ranks.csv" 2>/dev/null)
  age=""
  if [ -n "$last" ]; then
    then_s=$(date -j -f %F "$last" +%s 2>/dev/null) && age=" ($(( ($(date +%s) - then_s) / 86400 )) d ago)"
  fi

  # The published page as `publish` itself names it, then the local page and the folder as file URLs (a space encoded).
  { read -r url; read -r page; read -r folder; } < <("$PY" - "$S" "$SKILL_DIR/scripts" 2>/dev/null <<'EOF'
import sys, types
from pathlib import Path
sys.path.insert(0, sys.argv[2])
from aso.commands.ads_actions import pages_target, pages_url
store = Path(sys.argv[1]).resolve()
remote, _, path = pages_target(store, types.SimpleNamespace(remote=None, branch=None, path=None))
page = store / "public" / "index.html"
print(pages_url(remote, path) or "")
print(page.as_uri() if page.is_file() else "")
print(store.as_uri())
EOF
)

  add "$name · ${due:-?} due · ${notshipped:-?} not shipped"
  add "--Last rank sweep: ${last:-never}${age}"
  [ -n "$url" ] && add "--Open dashboard | href=$url"
  [ -n "$page" ] && add "--Open local page | href=$page"
  [ -n "$folder" ] && add "--Open store folder | href=$folder"
  add "-----"
  if [ -n "$RUNNING" ]; then
    add "--Rank sweep running (pid $RUNNING) | color=orange"
  else
    add "--Collect + rank sweep (about an hour) | bash=\"$RUN\" param1=collect param2=\"$S\" terminal=true refresh=true"
  fi
  add "--Export + build page | bash=\"$RUN\" param1=page param2=\"$S\" terminal=true refresh=true"
  add "--Export, build, publish | bash=\"$RUN\" param1=publish param2=\"$S\" terminal=true refresh=true"
done

if [ -n "$RUNNING" ]; then
  echo "ASO ⟳"
elif [ "$total_due" -gt 0 ]; then
  echo "ASO $total_due"
elif [ "$unread" -eq 1 ]; then
  echo "ASO ?"
else
  echo "ASO ✓"
fi
echo "---"
printf '%s' "$body"
