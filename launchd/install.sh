#!/usr/bin/env bash
# Install (or remove) the jeryl-os fetch job.
#   ./launchd/install.sh            build helper, write LaunchAgent, load it
#   ./launchd/install.sh uninstall  unload and remove the LaunchAgent
#
# The job runs bin/jeryl-os-fetch once a day (and whenever ./dashboard.sh asks).
# It only copies Biome data into raw/; parsing happens in dashboard.sh, which
# needs no special permissions.
set -euo pipefail

LABEL=local.jeryl-os.fetch
REPO="$(cd "$(dirname "$0")/.." && pwd)"
HELPER="$REPO/bin/jeryl-os-fetch"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$REPO/logs/fetch.log"
DOMAIN="gui/$(id -u)"
FETCH_HOUR="${FETCH_HOUR:-12}"   # daily safety-net run; if asleep, runs on next wake

if [[ "${1:-}" == "uninstall" ]]; then
  launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
  rm -f "$PLIST"
  echo "Removed $LABEL. (bin/ and logs/ left in place.)"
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
launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$PLIST"
echo "Loaded $LABEL: fetches daily at $FETCH_HOUR:00, log at $LOG"
