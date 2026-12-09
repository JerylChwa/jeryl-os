# jeryl-os

A personal habit tracker built around phone use. It reads iPhone Screen Time data that macOS syncs to the Mac, stores it permanently in SQLite, and serves a local web app: a week board of doom scrolling, sleep and habits, plus a details page for deeper phone analysis. The front end is React + TypeScript.

Everything runs on one Mac, for one user. Nothing is exposed to the network; the only outbound requests go to the GitHub API, to fill in the Coding habit from your pushes.

- [Architecture](#architecture)
- [Components](#components)
- [Design decisions](#design-decisions)
- [Privacy](#privacy)
- [Setup and usage](#setup-and-usage)
- [Project layout](#project-layout)
- [Limitations](#limitations)

## Architecture

The system is a four-stage pipeline: **collect → copy → parse → serve**, plus a daily backup.

```
  iPhone                          Mac
┌──────────┐  iCloud (Apple)  ┌─────────────────────────┐
│ Screen   │ ───────────────▶ │ ~/Library/Biome         │  protected by macOS
│ Time     │                  │ (app focus events)      │
└──────────┘                  └────────────┬────────────┘
                                           │ 1. COPY     bin/jeryl-os-fetch
                                           ▼
                              ┌─────────────────────────┐
                              │ raw/                    │  copied source files
                              └────────────┬────────────┘
                                           │ 2. PARSE    parse_biome.py
                                           ▼
                              ┌─────────────────────────┐      4. BACKUP (daily)
                              │ screentime.db (SQLite)  │ ───────────────────────▶ iCloud Drive
                              └────────────┬────────────┘
                                           │ 3. SERVE    server.py (FastAPI)
                                           ▼
                              ┌─────────────────────────┐
                              │ Browser                 │  http://127.0.0.1:8765
                              │ week board + details    │
                              └─────────────────────────┘
```

Two launchd agents (macOS's built-in service manager) keep it running without manual steps:

| Agent | Runs | When |
|---|---|---|
| `local.jeryl-os.fetch` | `bin/jeryl-os-fetch` (stage 1) | Daily at 12:00, or on next wake; also on demand |
| `local.jeryl-os.server` | `server.py` (stage 3, and stages 2 and 4 on request) | Always: started at login, restarted if it exits |

Separately, the server asks GitHub for your pushes so the Coding habit fills itself in (see [Evidence sources](#evidence-sources-githubpy)).

## Components

### 1. Data source: iPhone to Mac

With **Screen Time → Share Across Devices** enabled on both devices, iOS syncs app focus events to the Mac's Biome store over iCloud:

```
~/Library/Biome/streams/restricted/App.InFocus/remote/<device-id>/<segment files>
~/Library/Biome/sync/sync.db        (maps device IDs to device types)
```

Each synced device has its own folder. The iPhone is identified through `sync.db` (`DevicePeer` table, `platform = 2`). Apple controls this sync: it is periodic, not real-time (see [Limitations](#limitations)).

### 2. Copy: `bin/jeryl-os-fetch`

`~/Library/Biome` is protected by macOS, and the only permission that can read it is Full Disk Access (FDA), which also covers Mail, Messages and other private data. To keep that exposure as small as possible, FDA is granted to a single purpose-built program and nothing else:

```
            Full Disk Access
                  │
   ┌──────────────▼───────────────┐
   │ bin/jeryl-os-fetch  (C)      │   no arguments, no config, runs no other programs
   │ source + destination paths   │   copies new/changed files only (size + mtime)
   │ fixed at compile time        │   atomic writes (temp file + rename), never deletes
   └──────────────┬───────────────┘
                  ▼
                raw/            ◀── everything downstream reads only this
```

- **Source:** `launchd/fetch_helper.c`, compiled by `launchd/install.sh`.
- **Started by launchd, not a shell.** macOS checks FDA against the program launchd starts, so the helper's own grant applies, and neither Terminal nor any interpreter needs FDA.
- **Tamper-evident.** The grant is tied to the exact binary. Modifying or rebuilding it revokes access until it is granted again.
- **Keeps expired files.** Files Biome has deleted stay in `raw/`, so data is never lost between a copy and the next parse.

### 3. Parse: `parse_biome.py`

Biome files use Apple's undocumented **SEGB v2** container, with protobuf records inside. The layout was reverse-engineered from hex dumps:

| Part | Layout |
|---|---|
| Header (0x00–0x1F) | `b"SEGB"`, `u32 entry_count`, `f64 created`, … |
| Records (from 0x20) | `u32 crc`, `u32 unknown`, protobuf payload, padded to 4 bytes |
| Trailer (end of file, read backwards) | `entry_count` × 16 B: `u32 end_offset` (from 0x20), `u32 state` (1 = written), `f64 timestamp` |

| Protobuf field | Meaning |
|---|---|
| 1 | transition reason (e.g. `…transitionReason.appswitcher`) |
| 3 | 1 = app came into focus, 0 = app left focus |
| 4 | timestamp, f64, Mac absolute time (seconds since 2001-01-01) |
| 6 | bundle ID (e.g. `com.apple.mobilesafari`) |
| 9 / 10 | app version / build |

**From events to sessions.** A phone shows one app at a time, so each focus event closes whichever app was open before it:

```
events:    09:00:00 Safari  focus
           09:04:10 Safari  unfocus ─┐  when an unfocus and a focus share a
           09:04:10 Maps    focus   ─┘  timestamp, the unfocus is applied first
           09:10:30 Maps    unfocus
sessions:  Safari 09:00:00–09:04:10 · Maps 09:04:10–09:10:30
```

Ordering ties correctly matters: these timestamp ties are common, and processing them in the wrong order silently drops about 30% of sessions. Focus events without a matching unfocus are dropped, and sessions longer than 4 hours are discarded as implausible.

**Incremental ingest.** `events` is a permanent log: rows are unique on `(device, ts, bundle, is_start)` and inserted with `INSERT OR IGNORE`, so re-parsing never duplicates. The `files` table records each source file's size and mtime, so unchanged files are skipped. `sessions` is rebuilt from the full event history on every run. Because events are never deleted, history keeps growing past Biome's ~28-day retention.

### 4. Storage: `screentime.db` (SQLite)

All state lives in one SQLite file:

| Table | Contents | Lifecycle |
|---|---|---|
| `events` | one row per app focus/unfocus | permanent, append-only |
| `sessions` | paired events: app, start, end | rebuilt on every parse |
| `devices` | device ID, OS build, platform | updated on every parse |
| `files` | source files already parsed | updated on every parse |
| `ingest_runs` | one row per parse run | append-only |
| `habits` | habit list: name, source of an automatic habit (`phone`, `github`; empty when ticked by hand), order, created, archived. (The old `kind` column is still written but no longer read.) | edited from the page; never rebuilt |
| `habit_targets` | `(habit, week_start) → per_week`: weekly target from that week on | edited from the page; never rebuilt |
| `habit_log` | `(date, habit, done)` habit ticks | written by the API; never rebuilt |
| `evidence` | `(source, ref) → date, time, detail`: things that happened, e.g. a push to GitHub | append-only |
| `source_checks` | per source: last try, last successful check, last error | updated on every check |

`events` (once Biome has expired the originals), the habit tables and `evidence` cannot be regenerated, which is why backups exist (see below).

### 5. Server and API: `server.py`

A FastAPI application served by uvicorn on `127.0.0.1:8765`. It serves the pages and a JSON API from the same process and port. `server.py` itself is only the HTTP layer (routes, input checks, security); each job has its own module:

| Module | Job |
|---|---|
| `config.py` | where files live; reading `apps.json`, `habits.json`, `sources.json` |
| `localtime.py` | the one time zone (UTC+8) and date helpers |
| `db.py` | opening `screentime.db`; creating the habit tables at startup |
| `metrics.py` | phone use per day (`load_usage`), the week's phone rows, the details summary |
| `nights.py` | one night: blocks of use, put down, picked up, slept early |
| `habits.py` | habit storage and edits |
| `progress.py` | habit results per day and week, hit rates |
| `github.py` | pushes as evidence for Coding |
| `jobs.py` | refresh (fetch, parse, GitHub) and the hourly loop (backups, GitHub after noon) |

Routes:

| Method and path | Purpose |
|---|---|
| `GET /` | the main page: progress, this week, last night (`frontend/dist/index.html`) |
| `GET /details` | the phone details page (the same `index.html`; the app's router picks the page) |
| `GET /api/week?start=` | one Monday–Sunday week: doom scrolling, sleep, habit list and ticks (`metrics.week`, `progress.for_week`) |
| `GET /api/night?date=` | one night, noon to noon: phone use, put down, picked up; last night by default (`nights.night`) |
| `GET /api/summary?start=&end=` | phone details for a date range (`metrics.summary`) |
| `GET /api/habits` | all habits, archived included, with current targets |
| `POST /api/habits` | add a habit, body `{"label": "Read", "per_week": 7}` |
| `PATCH /api/habits/{habit}` | rename, change target, archive or restore: `{"label"?, "per_week"?, "archived"?}` |
| `POST /api/habits/order` | set display order, body `{"ids": [...]}` |
| `PUT /api/habits/{date}/{habit}` | tick or untick a habit, body `{"done": true}` |
| `GET /api/history?days=&end=` | habit results per day and per-habit hit rates, for the progress view (`progress.history`) |
| `POST /api/refresh` | run the fetch agent, wait for it, then parse new files; also checks GitHub |
| `POST /api/sources/check?force=` | ask GitHub for new pushes; skipped if today already has one or the last try was under 10 minutes ago, unless `force=true` |
| `GET /docs`, `GET /redoc` | interactive API documentation (Swagger UI, ReDoc) |

The built scripts, styles and fonts are served as files under `/assets` (from `frontend/dist/assets`; names are hashed, so they can be cached).

**Computation** (`metrics.py`) works on the `sessions` table at request time. It splits sessions into hourly buckets in local time, then aggregates them per day: total time, doom scrolling (apps listed under `_doom` in `apps.json`), time between 23:00 and 04:00, app switches, categories, apps and a weekday × hour grid of doom scrolling. The first and last days of the data are partial, so they are drawn in the chart but excluded from averages.

**Nights** (`nights.py`). A night runs from 12:00 to 12:00 the next day. Sessions less than 10 minutes apart are merged into blocks. The phone-down time is the start of the longest gap of 3 hours or more that begins between 21:00 and 06:00. "Slept early" means that time is at or before `slept_early_by` in `habits.json` (default midnight).

**Habits** (`habits.py`, results in `progress.py`). Every habit has a weekly target from 1 to 7 times (7 means every day); a week is hit when ticks reach the target. Targets are stored with the week they start from, so changing one never rewrites past weeks. A habit added mid-week only counts the days since it was added, with its target scaled down to match. Archiving hides a habit from that week on and keeps its ticks. Habits with a source fill themselves in and cannot be ticked: "Slept early" from the phone data, "Coding" from GitHub pushes (below). For a GitHub habit, a day is a miss only once GitHub has been checked on or after it; before that it shows as unknown. Ticks made by hand before a habit became automatic are kept and shown as self-reported, but don't count. Re-computing on every request takes milliseconds at this data volume and avoids keeping a cache in sync.

#### Evidence sources: `github.py`

"Coding" counts a day if you pushed to GitHub that day, whenever the commits were made. Each check is one request for your repos sorted by latest push, plus one request per repo pushed since the last check, for that repo's activity log (`GET /repos/{repo}/activity`), which records every push with its time. Each push is stored once in `evidence`, keyed by its activity ID; days are local dates (a push at 00:30 counts for the new day).

Checks run when the main page opens (unless today already has a push, or the last try was under 10 minutes ago), on **refresh**, and once a day after noon from the server's hourly loop, so days you never open the page are still recorded. If a check fails, the next one starts from the last successful one, an hour earlier to allow for slow recording on GitHub's side.

The account-wide events feed (`GET /users/{user}/events`) looks like the obvious source but was tested and missed most pushes, so it isn't used.

**Security.** The server is local-only, but other websites open in the same browser can still try to reach it:

| Threat | Mitigation |
|---|---|
| Network access | binds to `127.0.0.1`, so it is unreachable from other machines |
| DNS rebinding (a website points its domain at 127.0.0.1 to read local servers) | `TrustedHostMiddleware`: only `Host: 127.0.0.1` / `localhost` is accepted |
| Cross-site writes (a website submits requests to the local API) | writes with a foreign `Origin`, or that the browser marks cross-site or same-site (`Sec-Fetch-Site`), are rejected with 403 |
| Click-jacking (a website shows the page in a frame and tricks clicks) | `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'` |
| Injected scripts | the pages' Content-Security-Policy only allows scripts, styles and fonts from this server; React escapes all text |
| SQL injection | every query uses parameters |

The GitHub token is only read from `sources.json` (git-ignored, `chmod 600`) and only sent to `api.github.com`.

### 6. Front end: `frontend/`

React 19 + TypeScript, built with Vite into `frontend/dist`, which `server.py` serves. Data comes from the API through TanStack Query (`src/api/hooks.ts`), which caches responses and reloads the affected ones after a change; the response types in `src/api/types.ts` are written by hand to match the API. Routing is React Router (`/`, `/details`). The edit-habits panel uses Radix Dialog for focus handling and keyboard access. Charts are plain SVG. Styles are CSS modules plus shared design tokens (`src/styles/tokens.css`); fonts are self-hosted (`src/fonts/`, SIL Open Font License).

**Same origin.** The server that provides the API also serves the app, so the browser loads both from one origin and needs no CORS:

```
Browser                                    server.py  (one process, port 8765)
   │ GET /                                      │
   │ ─────────────────────────────────────────▶ │ page()        frontend/dist/index.html
   │ GET /assets/index-….js, .css, fonts        │
   │ ─────────────────────────────────────────▶ │ /assets       frontend/dist/assets
   │                                            │
   │ fetch("/api/week?start=…")                 │
   │ ─────────────────────────────────────────▶ │ week()        metrics.week + progress.for_week
   │ ◀────────────────────────────────── JSON ─ │
   │                                            │
   │ PUT /api/habits/{date}/{habit} on click    │
   │ ◀────────────────────────────────────────▶ │ set_habit()   habit_log
```

**Developing.** `cd frontend && npm run dev` serves the app with live reload on http://127.0.0.1:5173 and forwards `/api` to the running server. `npm run build` (type check, then build) updates what the server serves; reload the page to see it. `npm test` runs the unit tests (Vitest).

**Look.** Paper by day, lights off (dark) automatically from 9pm to 7am; the header switch or the L key overrides it, and the choice is remembered (`?lights=on|off` forces it for one visit). Section titles are italic serif. Handwritten pen notes in the margin come from simple rules on the data, for example "oops →" beside Slept early when a night this week ended after 2am; when no rule applies there is no note, and **boring mode** hides them all.

**State in the URL.** The week (`?week=`), the progress view (`?progress=year`) and the details date range (`?start=&end=`) are stored in the query string, so reloads and bookmarks keep them.

**Main page** (`/`), top to bottom:

**Intro** with a status line: how fresh the data is, a **↻ refresh** button (the arrow spins while it runs), **edit habits** and a link to phone details.

**Progress**, past month (a large calendar) or past year (one column per week, full width): each day is greener the more habits were done. Full green means every daily habit was done; weekly habits add green on days they're done but don't count against other days. In the month view each day also has one dot per habit, in board order: filled for done, a ring for a missed daily habit. Hovering a day lists what was done (✓), missed (✗) or not due that day (–), with weekly progress. Beside the grid: each habit's hit rate, in days for daily habits and in weeks reaching the target for weekly ones. `?progress=year` opens the year view.

**Week board**, a compact table with one column per day, Monday to Sunday:
- doom scrolling per day, and after 11pm that night, as highlighter marks that get stronger with more time
- one row per habit with its weekly target; click to tick (future days can't be ticked). Automatic habits (Slept early, Coding) are tagged **Auto** and show ✓ or ✗ with a caption (phone-down time, or the repo pushed to) instead of a clickable circle. If GitHub isn't set up or a check fails, the Coding row says so
- progress against each target, weekly doom totals, and ‹ › to move between weeks
- a sentence summing up the week

**Last night**: phone-down and pick-up times, and a 6pm-to-noon strip of phone use.

**Edit habits** (or `/#edit`): add, rename, retarget, reorder, archive and restore habits; changes save as they're made.

**Phone details** (`/details`):
- last night on a 24-hour dial, with the phone-down and pick-up times
- headline figures for a date range (7, 28 or 90 days, all, or custom), compared with the preceding period
- daily screen time stacked by category
- top apps, and when you doom scroll (weekday × hour, 23:00–04:00 highlighted)
- a month-over-month table

### 7. Backups: `backup.py`

The server runs a background thread that checks hourly whether today's backup exists and writes one if not:

```
screentime.db ──SQLite backup API──▶ snapshot ──gzip──▶ iCloud Drive/jeryl-os-backups/screentime-YYYY-MM-DD.db.gz
              (consistent while in use)                  (last 30 kept)
```

The destination can be overridden with `JERYL_OS_BACKUP_DIR`. To restore: `gunzip -c <backup> > screentime.db`.

## Design decisions

| Decision | Rationale | Revisit when |
|---|---|---|
| **SQLite, not a database server** | Single user and writer, tens of thousands of rows a month. SQLite handles millions with no process, credentials or migrations to manage, and backups are a file copy. | Several machines or processes need to write concurrently (e.g. a hosted version) |
| **No Docker** | One machine. The data source (a protected macOS folder) and scheduling (launchd) are macOS-specific and not reachable from a container. | Deploying to a server |
| **launchd, not cron** | launchd is the supported macOS service manager. It catches up after sleep, restarts crashed services and starts them at login. | n/a |
| **Copy-only C helper for FDA** | Narrowest possible use of an all-or-nothing permission. Everything else runs unprivileged. | A narrower macOS permission becomes available |
| **React + TypeScript, served by the same server** | Components and types are easier to review than one large HTML file, and the design needed more structure than vanilla JS gave. Serving the build from `server.py` keeps one origin, so no CORS. | n/a |
| **Habits in SQLite, not a config file** | The page can add and edit them, they are backed up with the ticks, and target changes are kept per week so past weeks stay accurate. | n/a |
| **GitHub repo activity, not the events feed** | The events feed missed most pushes in testing. The repo activity log is complete and gives exact push times, at one request per repo pushed since the last check. | GitHub fixes the feed, or you push to many repos a day |
| **Count pushes, not commits** | A push is a clear, dated action that can't land on a past day. Commits made offline count on the day they're pushed. | n/a |
| **Compute on request, no cache** | Milliseconds at this scale, and nothing can go stale. | Responses become noticeably slow |
| **Daily fetch, not continuous** | Every fetch captures all events since the last one, so frequency only affects freshness, and Apple's sync is the bottleneck anyway. | n/a |

## Privacy

This repository is public, and the data it processes is personal. They are kept apart in two layers:

1. **Git-ignored local data:** `raw/`, `*.db`, `dashboard.html`, `apps.json` (the real app → name/category map; `apps.example.json` is the public template), `sources.json` (GitHub token), `logs/`, `bin/`, `.screenshots/` and `CLAUDE.local.md`.
2. **Git hooks** in `.githooks/`, which block commits and pushes that would leak data:

| Hook | Checks |
|---|---|
| `pre-commit` | private paths (even with `git add -f`), binaries, files over 1 MB, and personal identifiers or GitHub tokens in added lines |
| `commit-msg` | personal identifiers in the commit message |
| `pre-push` | everything above, for every commit being pushed |

The identifiers (app names and bundle IDs from `apps.json`, device IDs, email addresses, the home folder path) are read at check time from the git-ignored local files and git config, so the list itself is never committed. Generic false positives go in `ALLOWED_TERMS` in `.githooks/check_private.py`. The hooks must be enabled once per clone:

```bash
git config core.hooksPath .githooks
```

Contributor rules, including those for AI assistants, are in `CLAUDE.md`.

## Setup and usage

**Requirements:** macOS, an iPhone with Screen Time → Share Across Devices enabled, Python 3.11+, Node.js 22+ (to build the front end), the Xcode Command Line Tools (`clang`).

**Install (one time):**

```bash
cp apps.example.json apps.json        # then map your apps' bundle IDs to names/categories
git config core.hooksPath .githooks   # enable privacy hooks
./launchd/install.sh                  # venv + dependencies, build the helper, install both agents
```

Then grant Full Disk Access to `bin/jeryl-os-fetch`: System Settings → Privacy & Security → Full Disk Access → add the file and switch it on.

For the Coding habit, create a GitHub token: GitHub → Settings → Developer settings → Fine-grained tokens → Generate. Choose **All repositories** and leave the permissions at the default read-only Metadata. Then:

```bash
cp sources.example.json sources.json && chmod 600 sources.json   # paste the token into it
```

**Use:**

| Task | How |
|---|---|
| Open jeryl-os | http://127.0.0.1:8765 (bookmark it) |
| Pull in new data | **↻ refresh** button, or `./dashboard.sh` (refresh, then open) |
| Add or change habits | **edit habits** under the intro, or http://127.0.0.1:8765/#edit |
| Change the slept-early cutoff | edit `slept_early_by` in `habits.json`, then reload |
| Change which apps count as doom scrolling | edit `_doom` in `apps.json`, then reload |
| Rebuild after front-end changes | `cd frontend && npm run build`, then reload |
| Restart after Python changes | `launchctl kickstart -k gui/$(id -u)/local.jeryl-os.server` |
| Run the tests | `.venv/bin/python -m unittest discover tests` and `cd frontend && npm test` |
| Logs | `logs/fetch.log`, `logs/server.log` |
| Uninstall agents | `./launchd/install.sh uninstall` |

**Environment variables:**

| Variable | Default | Purpose |
|---|---|---|
| `SCREENTIME_DB` | `./screentime.db` | database location |
| `JERYL_OS_PORT` | `8765` | server port |
| `JERYL_OS_BACKUP_DIR` | iCloud Drive/jeryl-os-backups | backup location |
| `JERYL_OS_SOURCES` | `./sources.json` | GitHub token file |
| `FETCH_HOUR` | `12` | hour of the daily fetch (read by `install.sh`) |

## Project layout

```
server.py                 FastAPI app: routes, input checks, security
config.py                 file locations and settings files
localtime.py              the time zone and date helpers
db.py                     opening the database, creating habit tables
metrics.py                phone use per day, week rows, details summary
nights.py                 one night: put down, picked up, slept early
habits.py                 habit storage and edits
progress.py               habit results per day and week, hit rates
github.py                 Coding habit evidence: your pushes, from GitHub
jobs.py                   refresh, and the hourly backup and GitHub loop
parse_biome.py            SEGB/protobuf parser → events, sessions
backup.py                 daily gzip snapshots of screentime.db
tests/                    Python tests (unittest; made-up data, in-memory databases)
frontend/                 React + TypeScript front end (Vite), built to frontend/dist
  src/api/                typed API responses and data hooks
  src/components/         page frame and small shared components
  src/lib/                formatting, light/dark, pen-note rules
  src/progress/           progress section: month calendar, year grid, hit rates
  src/week/               week board: doom highlighter, auto readouts, tick circles
  src/night/              last night strip
  src/habits/             edit-habits panel (Radix Dialog)
  src/details/            details page: night dial, range picker, charts
  src/pages/              home and details pages
  src/styles/             design tokens and base styles
  src/fonts/              self-hosted fonts (SIL Open Font License)
dashboard.sh              refresh data, then open the page
habits.json               slept-early cutoff
apps.example.json         template for apps.json (bundle ID → name, category)
sources.example.json      template for sources.json (GitHub token)
requirements.txt          Python dependencies (FastAPI, uvicorn)
launchd/
  fetch_helper.c          source of bin/jeryl-os-fetch (the only FDA program)
  install.sh              builds the helper, sets up venv, installs both agents
.githooks/                privacy checks for commits and pushes
.claude/skills/           Claude Code skills: screenshot-driven UI work, pre-push docs check
CLAUDE.md                 rules for contributors and AI assistants
```

## Limitations

- **Sync latency and gaps.** The iPhone appears to sync Biome data in 128 KB segments, so the newest hours can arrive up to about a day late. Whole segments have also been seen missing, leaving gaps of several hours. Totals for affected days are understated. The macOS Screen Time UI reads a different, fresher store, which has not been decoded.
- **Reverse-engineered format.** One record header field is still unknown, and an iOS update could change the format without notice. Tests (`tests/test_parse_biome.py`) build files to the documented layout, so they catch regressions in the parser but not format changes on Apple's side.
- **Approximate sessions.** Validation against the Screen Time UI matched within a few minutes per hour where data was present. The pairing rules (dropping unmatched focus events, the 4-hour cap) are heuristics.
- **"App switches" are not pickups.** They count every focus change.
- **Retention.** Biome keeps about 28 days. The daily fetch covers this provided the Mac is awake and logged in at least every few weeks.
- **`raw/` only grows** (about 165 MB a month across all synced devices). Pruning parsed files is not implemented.
- **No official API.** Apple's Screen Time API (`DeviceActivityReport`) keeps usage data inside a sandboxed extension, so the Biome store is the only source of raw data.
- **Coding means pushing.** Work that isn't pushed to GitHub (local-only commits, other platforms) doesn't count. Private repos owned by an organisation are only seen if the organisation allows fine-grained tokens.
- **Categories are manual.** App names and categories come from `apps.json`; unknown apps appear under their bundle ID's last component as "Other".
