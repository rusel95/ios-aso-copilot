#!/bin/bash
# One skill action for one store, run in the Terminal window SwiftBar opens.
# usage: aso-run.sh collect|page|publish STORE
#   collect  collect --ranks (the Top-200 sweep, about an hour); refused while another sweep runs
#   page     export + build + check
#   publish  export + build + check + publish (the owner's standing go is in the store's config.md)

HERE=$(cd "$(dirname "$(readlink "$0" || echo "$0")")" && pwd -P)
. "$HERE/common.sh"
ACTION="${1:-}"
STORE="${2:-}"
DAY=$(date +%F)

# The menu refreshes when Terminal opens, not when the action ends: ask for it again, then wait for a key.
finish() {
  pgrep -x SwiftBar > /dev/null && open -g "swiftbar://refreshallplugins" 2>/dev/null
  echo; read -n 1 -s -r -p "Done ($1). Press any key to close."; echo; exit "$1"
}
step() { echo; echo "▶ $*"; "$@"; }

STORE=$(cd "$STORE" 2>/dev/null && pwd -P) || { echo "No store at: ${2:-}"; finish 2; }

case "$ACTION" in
  collect)
    pid=$(sweep_pid)
    if [ -n "$pid" ]; then
      echo "A sweep is already running (pid $pid). Apple allows one at a time per machine."
      finish 3
    fi
    cd "$(dirname "$STORE")" || finish 2       # the app repository: the GA4 stage finds the project's .venv from here
    step "$PY" "$COPILOT" collect --ranks --store "$STORE" || finish $?
    ;;
  page | publish)
    step "$PY" "$COPILOT" export --store "$STORE" --as-of "$DAY" || finish $?
    step "$PY" "$COPILOT" build --store "$STORE" || finish $?
    step "$PY" "$COPILOT" check --store "$STORE" || finish $?
    if [ "$ACTION" = publish ]; then
      step "$PY" "$COPILOT" publish --store "$STORE" || finish $?
    fi
    ;;
  *)
    echo "usage: aso-run.sh collect|page|publish STORE"
    finish 2
    ;;
esac
finish 0
