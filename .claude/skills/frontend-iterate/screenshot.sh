#!/usr/bin/env bash
# Screenshot a local HTML page with headless Chrome, at desktop and/or phone width.
#   screenshot.sh [page.html|http://url] [desktop|mobile|both] [label]
# Defaults: http://127.0.0.1:8765/, desktop, "current". Writes .screenshots/<label>-desktop.png
# and <label>-mobile-1..3.png
# (git-ignored: screenshots show personal data) and prints the paths.
set -euo pipefail
REPO="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
PAGE="${1:-http://127.0.0.1:8765/}"
WHICH="${2:-desktop}"
LABEL="${3:-current}"
OUT="$REPO/.screenshots"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

[[ -x "$CHROME" ]] || { echo "Google Chrome not found at $CHROME" >&2; exit 1; }
if [[ "$PAGE" == http://* || "$PAGE" == https://* ]]; then
  URL="$PAGE"
else
  [[ -f "$PAGE" ]] || { echo "No such page: $PAGE" >&2; exit 1; }
  URL="file://$(cd "$(dirname "$PAGE")" && pwd)/$(basename "$PAGE")"
fi
mkdir -p "$OUT"

shot() {  # name width height
  local f="$OUT/$LABEL-$1.png"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
    --window-size="$2,$3" --virtual-time-budget=5000 --screenshot="$f" "$URL" 2>/dev/null
  echo "$f"
}

# Headless Chrome won't make a window narrower than 500px, so for phone width
# load the page in a 390px iframe (a true 390px viewport) centred in a 600px
# window, then centre-crop to 390. A phone page is tall, so it is shot in
# 1400px sections (scrolling the iframe up each time) to stay readable.
shot_mobile() {
  local wrap="$OUT/.mobile-frame.html" tile=1400 tiles=3 i f
  for ((i = 0; i < tiles; i++)); do
    f="$OUT/$LABEL-mobile-$((i + 1)).png"
    printf '<html><body style="margin:0;background:#000"><div style="width:390px;height:%dpx;overflow:hidden;margin-left:105px"><iframe src="%s" style="border:0;width:390px;height:%dpx;margin-top:-%dpx"></iframe></div></body></html>' \
      "$tile" "$URL" "$((tile * tiles))" "$((tile * i))" > "$wrap"
    "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
      --window-size="600,$tile" --virtual-time-budget=5000 --screenshot="$f" "file://$wrap" 2>/dev/null
    sips --cropToHeightWidth "$tile" 390 "$f" >/dev/null   # centre crop = the iframe
    echo "$f"
  done
  rm -f "$wrap"
}

case "$WHICH" in
  desktop) shot desktop 1400 2000 ;;
  mobile)  shot_mobile ;;
  both)    shot desktop 1400 2000; shot_mobile ;;
  *) echo "second argument must be desktop, mobile or both" >&2; exit 2 ;;
esac
