#!/usr/bin/env bash
# Install (or remove) jeryl-os's two LaunchAgents.
#   ./launchd/install.sh            set up venv, build helper, write + load agents
#   ./launchd/install.sh uninstall  unload and remove both agents
#
# local.jeryl-os.fetch   runs bin/jeryl-os-fetch daily (and when the dashboard asks).
#                        It only copies Biome data into raw/; it is the only thing
#                        with Full Disk Access.
# local.jeryl-os.server  keeps server.py running at http://127.0.0.1:8765
#                        (restarted if it crashes, started at login).
set -euo pipefail

LABEL=local.jeryl-os.fetch
SERVER_LABEL=local.jeryl-os.server
REPO="$(cd "$(dirname "$0")/.." && pwd)"
HELPER="$REPO/bin/jeryl-os-fetch"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SERVER_PLIST="$HOME/Library/LaunchAgents/$SERVER_LABEL.plist"
LOG="$REPO/logs/fetch.log"
DOMAIN="gui/$(id -u)"
FETCH_HOUR="${FETCH_HOUR:-12}"   # daily safety-net run; if asleep, runs on next wake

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

if [[ "${1:-}" == "uninstall" ]]; then
  for l in "$LABEL" "$SERVER_LABEL"; do launchctl bootout "$DOMAIN/$l" 2>/dev/null || true; done
  rm -f "$PLIST" "$SERVER_PLIST"
  echo "Removed $LABEL and $SERVER_LABEL. (bin/, logs/ and .venv/ left in place.)"
  exit 0
fi

# 1. Build the helper. The Full Disk Access grant is tied to this exact build,
#    so only rebuild when the source changes (and re-grant afterwards).
mkdir -p "$REPO/bin" "$REPO/logs" "$REPO/raw"
if [[ ! -x "$HELPER" || "$REPO/launchd/fetch_helper.c" -nt "$HELPER" ]]; then
  clang -O2 -Wall -Wextra -DRAW_DIR="\"$REPO/raw\"" -o "$HELPER" "$REPO/launchd/fetch_helper.c"
  echo "Built $HELPER: grant it Full Disk Access (System Settings > Privacy & Security)"
fi

# 2. Write the LaunchAgent.
mkdir -p "$(dirname "$PLIST")"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>            <string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$HELPER</string></array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>           <integer>$FETCH_HOUR</integer>
    <key>Minute</key>         <integer>0</integer>
  </dict>
  <key>ProcessType</key>      <string>Background</string>
  <key>StandardOutPath</key>  <string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
EOF
plutil -lint "$PLIST" >/dev/null

# 3. (Re)load it.
reload "$LABEL" "$PLIST"
echo "Loaded $LABEL: fetches daily at $FETCH_HOUR:00, log at $LOG"

# 4. Python environment for the server.
if [[ ! -x "$REPO/.venv/bin/python" ]]; then
  if command -v pyenv >/dev/null 2>&1; then PY="$(pyenv which python3)"; else PY="$(command -v python3)"; fi
  "$PY" -m venv "$REPO/.venv"
fi
"$REPO/.venv/bin/pip" install -q -r "$REPO/requirements.txt"

# 4b. Front end (React, frontend/): build it once; the server serves frontend/dist.
if command -v npm >/dev/null 2>&1; then
  (cd "$REPO/frontend" && npm ci --silent && npm run --silent build)
else
  echo "npm not found: install Node.js 22+, then run 'npm ci && npm run build' in frontend/"
fi

# 5. Server agent: always running, restarted if it exits. Standard priority, not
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
