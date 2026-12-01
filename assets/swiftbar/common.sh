# Sourced by ios-aso-copilot.5m.sh and aso-run.sh once they have set HERE, their own folder with the link resolved.

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"       # Homebrew first; the inherited PATH kept for asc, bq and the rest
PY=$(command -v python3)
SKILL_DIR="${ASO_SKILL_DIR:-$(cd "$HERE/../.." && pwd)}"
COPILOT="$SKILL_DIR/scripts/copilot.py"

# The pid of a running pass or rank sweep, or nothing. The brackets keep pgrep from matching a shell that runs this line.
# The refusal that holds is the lock in `ledger.py refresh`; this one lets the menu say so before Terminal opens.
sweep_pid() { pgrep -f '[c]opilot\.py (collect|cycle)|[l]edger\.py.* refresh|[r]ank_audit\.py' | head -1; }
