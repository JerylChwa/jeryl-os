#!/usr/bin/env bash
# Install (or remove) jeryl-os's LaunchAgent.
#   ./launchd/install.sh            set up venv, build the front end, write + load the agent
#   ./launchd/install.sh uninstall  unload and remove it
#
# local.jeryl-os.server  keeps server.py running at http://127.0.0.1:8765
#                        (restarted if it crashes, started at login).
#
# Older installs also had local.jeryl-os.fetch, which copied iPhone Screen Time
# data with Full Disk Access. That's gone: both commands remove it if present.
set -euo pipefail

OLD_FETCH_LABEL=local.jeryl-os.fetch
SERVER_LABEL=local.jeryl-os.server
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SERVER_PLIST="$HOME/Library/LaunchAgents/$SERVER_LABEL.plist"
DOMAIN="gui/$(id -u)"

# (Re)load an agent. Right after bootout, launchd can briefly refuse the
# bootstrap ("Input/output error"), so try a few times.
reload() {
  launchctl bootout "$DOMAIN/$1" 2>/dev/null || true
  for _ in 1 2 3 4 5; do
    launchctl bootstrap "$DOMAIN" "$2" 2>/dev/null && return 0
    sleep 1
  done
  echo "Could not load $1; try: launchctl bootstrap $DOMAIN $2" >&2
  return 1
}

# The old fetch agent and its Full Disk Access helper.
launchctl bootout "$DOMAIN/$OLD_FETCH_LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$OLD_FETCH_LABEL.plist" "$REPO/bin/jeryl-os-fetch"

if [[ "${1:-}" == "uninstall" ]]; then
  launchctl bootout "$DOMAIN/$SERVER_LABEL" 2>/dev/null || true
  rm -f "$SERVER_PLIST"
  echo "Removed $SERVER_LABEL. (logs/ and .venv/ left in place.)"
  exit 0
fi
mkdir -p "$REPO/logs"

# 1. Python environment for the server.
if [[ ! -x "$REPO/.venv/bin/python" ]]; then
  if command -v pyenv >/dev/null 2>&1; then PY="$(pyenv which python3)"; else PY="$(command -v python3)"; fi
  "$PY" -m venv "$REPO/.venv"
fi
"$REPO/.venv/bin/pip" install -q -r "$REPO/requirements.txt"

# 2. Front end (React, frontend/): build it once; the server serves frontend/dist.
if command -v npm >/dev/null 2>&1; then
  (cd "$REPO/frontend" && npm ci --silent && npm run --silent build)
else
  echo "npm not found: install Node.js 22+, then run 'npm ci && npm run build' in frontend/"
fi

# 3. Server agent: always running, restarted if it exits. Standard priority, not
#    Background: macOS throttles Background jobs, which made every page 3-5x slower.
cat > "$SERVER_PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>            <string>$SERVER_LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$REPO/.venv/bin/python</string><string>$REPO/server.py</string></array>
  <key>WorkingDirectory</key> <string>$REPO</string>
  <key>RunAtLoad</key>        <true/>
  <key>KeepAlive</key>        <true/>
  <key>ThrottleInterval</key> <integer>10</integer>
  <key>ProcessType</key>      <string>Standard</string>
  <key>StandardOutPath</key>  <string>$REPO/logs/server.log</string>
  <key>StandardErrorPath</key><string>$REPO/logs/server.log</string>
</dict>
</plist>
EOF
plutil -lint "$SERVER_PLIST" >/dev/null
reload "$SERVER_LABEL" "$SERVER_PLIST"
echo "Loaded $SERVER_LABEL: http://127.0.0.1:8765, log at $REPO/logs/server.log"
