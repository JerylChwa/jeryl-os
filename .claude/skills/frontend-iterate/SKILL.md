---
name: frontend-iterate
description: See and iterate on how the jeryl-os pages actually look in a browser, using real screenshots at desktop and phone width. Use whenever the user asks how the main page, details page or any page in this repo looks, reports a visual problem, asks for a design/layout/styling/chart change, or when you've changed frontend/, metrics.py output or other front-end code and need to check the result visually before reporting back.
---

# Front-end iteration with screenshots

Code alone doesn't tell you how a page looks. This skill closes the loop:
build → screenshot → look → change → screenshot again → compare.

## Tools

- The pages are served by `server.py` (always running via launchd):
  - http://127.0.0.1:8765/ main page; `?week=YYYY-MM-DD` for another week, `?progress=year`, `#edit` opens the habits panel
  - http://127.0.0.1:8765/details phone details; `?start=&end=` for a range
  - any page: `?lights=on|off` forces paper or dark, `?boring` hides pen notes
  The app is React in `frontend/`: run `cd frontend && npm run build` after a change, then reload.
  Restart the server after changing Python code:
  `launchctl kickstart -k gui/$(id -u)/local.jeryl-os.server`
- Screenshot: `.claude/skills/frontend-iterate/screenshot.sh [url] [desktop|mobile|both] [label]`
  - defaults: http://127.0.0.1:8765/, `desktop`, label `current`
  - writes `.screenshots/<label>-desktop.png` (1400×2000) and
    `.screenshots/<label>-mobile-1..3.png` (true 390px phone width, in 1400px sections)
  - then open each image with the Read tool to see it
- Hover: `node .claude/skills/frontend-iterate/hover.mjs <url> '<selector>' .screenshots/<name>.png ['<tooltip selector>']`
- Console errors: `node .claude/skills/frontend-iterate/console.mjs <url>` (exit 1 on errors). Run it whenever a page renders blank.
  moves the mouse onto an element and screenshots the tooltip it opens, e.g.
  a day on the progress calendar, with `'[role=tooltip]'` as the tooltip. Prints the tooltip text.
- Test data: to see states your real data doesn't have yet, copy `screentime.db` to the
  scratchpad, change the copy, and run a second server on it:
  `SCREENTIME_DB=<copy> JERYL_OS_PORT=8799 .venv/bin/python server.py &`

## Workflow

1. **Baseline.** Screenshot with label `before` (or the step name). Look at
   every image before changing anything, and note what is actually wrong. The user views the
   dashboard on a laptop browser, so desktop is the default; only check phone width (`mobile`)
   when asked.
2. **Change** the components, CSS modules or `metrics.py`, and run `npm run build` in `frontend/`. Keep changes small enough that a screenshot can
   confirm or refute each one.
3. **Verify.** Screenshot with a new label (`after`, `after-2`, ...) and compare with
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
- To see a ticked habit, tick it through the API (`PUT /api/habits/{date}/{habit}`) and
  untick or delete it afterwards: ticks are the owner's real data.
- Requires Google Chrome in /Applications.
