---
name: frontend-iterate
description: See and iterate on how the jeryl-os dashboard actually looks in a browser, using real screenshots at desktop and phone width. Use whenever the user asks how the dashboard (or any HTML page in this repo) looks, reports a visual problem, asks for a design/layout/styling/chart change, or when you've changed dashboard_template.html, build_dashboard.py output or other front-end code and need to check the result visually before reporting back.
---

# Front-end iteration with screenshots

Code alone doesn't tell you how a page looks. This skill closes the loop:
build → screenshot → look → change → screenshot again → compare.

## Tools

- The live dashboard is served by `server.py` at http://127.0.0.1:8765 (always running via
  launchd); screenshot that URL. It reads the template on every request, so template edits
  show up on reload with no rebuild. Restart the server after changing Python code.
- Static fallback: `./dashboard.sh --no-fetch --no-open` bakes `dashboard.html`
- Screenshot: `.claude/skills/frontend-iterate/screenshot.sh [page] [desktop|mobile|both] [label]`
  - defaults: `dashboard.html`, `desktop`, label `current`
  - writes `.screenshots/<label>-desktop.png` (1400×2000) and
    `.screenshots/<label>-mobile-1..3.png` (true 390px phone width, in 1400px sections)
  - then open each image with the Read tool to see it

## Workflow

1. **Baseline.** Rebuild, then screenshot with label `before` (or the step name). Look at
   every image before changing anything, and note what is actually wrong. The user views the
   dashboard on a laptop browser, so desktop is the default; only check phone width (`mobile`)
   when asked.
2. **Change** the template/CSS/build script. Keep changes small enough that a screenshot can
   confirm or refute each one.
3. **Verify.** Rebuild, screenshot with a new label (`after`, `after-2`, ...) and compare with
   the baseline. Check for regressions elsewhere on the page, not only the part you changed.
4. **Iterate** until it's right, up to about 3 rounds; then report back, rather than going
   around in circles on a subjective call.
5. **Report** what changed, with the screenshot paths (full absolute paths) so the user can
   open them, and anything you noticed but didn't fix.

Look for: clipped or overlapping text, unreadable small labels (e.g. SVG chart axis text), overflow past the right edge, misleading numbers or labels, empty or
broken sections, inconsistent spacing, contrast problems.

## Privacy (this repo is public)

Screenshots show real personal data. Keep them in `.screenshots/` (git-ignored, and blocked
by the pre-commit hook). Never commit them, upload them, or put them in an artifact or any
external service. See `CLAUDE.md`.

## Gotchas

- Headless Chrome won't make a window narrower than 500px. The script works around this
  with a 390px iframe; don't "simplify" it back to `--window-size=390,...`.
- `dashboard.html` is a static snapshot: rebuild it after changing the template or
  `build_dashboard.py`, or the screenshot shows the old version. Prefer the live URL.
- Requires Google Chrome in /Applications.
