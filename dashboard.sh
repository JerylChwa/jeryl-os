#!/usr/bin/env bash
# Fetch the latest Screen Time data, rebuild the dashboard, and open it.
#   ./dashboard.sh            fetch + parse + build + open
#   ./dashboard.sh --no-fetch  skip the fetch (use what's already in raw/)
#   ./dashboard.sh --no-open   don't open the browser
#
# The fetch is done by the launchd job (bin/jeryl-os-fetch, the only thing with
# Full Disk Access), so this script itself needs no special permissions.
set -euo pipefail
cd "$(dirname "$0")"

LABEL=local.jeryl-os.fetch
TARGET="gui/$(id -u)/$LABEL"
FETCH=1; OPEN=1
for arg in "$@"; do
  case "$arg" in
    --no-fetch) FETCH=0 ;;
    --no-open)  OPEN=0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

if command -v pyenv >/dev/null 2>&1; then PYTHON="$(pyenv which python3)"; else PYTHON=python3; fi

job_field() { launchctl print "$TARGET" 2>/dev/null | awk -F' = ' -v k="$1" '$1 ~ "^[[:space:]]*"k"$" {print $2; exit}'; }

if [[ $FETCH == 1 ]]; then
  if ! launchctl print "$TARGET" >/dev/null 2>&1; then
    echo "Fetch job not installed; run ./launchd/install.sh first (or use --no-fetch)." >&2
    exit 1
  fi
  runs_before="$(job_field runs)"; runs_before="${runs_before:-0}"
  launchctl kickstart "$TARGET"
  # Wait for the run to start and finish (kickstart returns immediately).
  for _ in $(seq 1 600); do
    runs="$(job_field runs)"; state="$(job_field state)"
    [[ "${runs:-0}" -gt "$runs_before" && "$state" == "not running" ]] && break
    sleep 0.2
  done
  tail -n 1 logs/fetch.log
  if [[ "$(job_field 'last exit code')" != "0" ]]; then
    echo "WARNING: fetch failed (see logs/fetch.log); building from existing data." >&2
  fi
fi

"$PYTHON" parse_biome.py
"$PYTHON" build_dashboard.py
[[ $OPEN == 1 ]] && open dashboard.html
exit 0
