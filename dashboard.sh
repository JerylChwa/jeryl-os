#!/usr/bin/env bash
# Open the dashboard (served by server.py, kept running by launchd).
set -euo pipefail
URL=http://127.0.0.1:8765

if ! curl -fs -o /dev/null "$URL/api/week"; then
  echo "Server isn't running at $URL. Install it with ./launchd/install.sh" >&2
  echo "(log: logs/server.log)" >&2
  exit 1
fi
open "$URL"
