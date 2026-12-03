#!/usr/bin/env bash
# Open the dashboard (served by server.py, kept running by launchd).
#   ./dashboard.sh             fetch + parse new data, then open the page
#   ./dashboard.sh --no-fetch  just open the page
# Static fallback without the server: python3 build_dashboard.py && open dashboard.html
set -euo pipefail
URL=http://127.0.0.1:8765
FETCH=1
for arg in "$@"; do
  case "$arg" in
    --no-fetch) FETCH=0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

if ! curl -fs -o /dev/null "$URL/api/habits"; then
  echo "Server isn't running at $URL. Install it with ./launchd/install.sh" >&2
  echo "(log: logs/server.log)" >&2
  exit 1
fi
if [[ $FETCH == 1 ]]; then
  curl -fs -X POST "$URL/api/refresh" | python3 -c '
import json, sys
r = json.load(sys.stdin)
for k in ("fetch", "parse"):
    print(("" if r[k]["ok"] else "WARNING: ") + r[k]["message"])'
fi
open "$URL"
