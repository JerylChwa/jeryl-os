#!/usr/bin/env bash
# Snapshot iPhone Screen Time data from the Mac's Biome store, then parse + rebuild the dashboard.
# Run from macOS Terminal (needs Full Disk Access to read ~/Library/Biome).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p raw
cp -R ~/Library/Biome/streams/restricted/App.InFocus/remote raw/
cp ~/Library/Biome/sync/sync.db raw/ 2>/dev/null || true
python3 parse_biome.py
python3 build_dashboard.py
echo "Done. Open dashboard.html"
