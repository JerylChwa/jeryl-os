# jeryl-os

A personal habit tracker. You tick off habits on a local web app; the Coding habit fills itself in from your GitHub pushes. It keeps everything in SQLite and shows a week board and a month or year of progress. The front end is React + TypeScript.

By default everything runs on one Mac, for one user, with nothing exposed to the network; the only outbound requests go to the GitHub API. It can also be [hosted](#hosting) on a server and reached privately from your own devices over Tailscale.

- [Architecture](#architecture)
- [Components](#components)
- [Design decisions](#design-decisions)
- [Privacy](#privacy)
- [Setup and usage](#setup-and-usage)
- [Hosting](#hosting)
- [Project layout](#project-layout)
- [Limitations](#limitations)
- [History: the iPhone data](#history-the-iphone-data)

## Architecture

```
┌─────────────────────────┐   ticks, habit edits   ┌─────────────────────────┐
│ Browser                 │ ─────────────────────▶ │ server.py (FastAPI)     │
│ http://127.0.0.1:8765   │ ◀───────────────────── │                         │
└─────────────────────────┘          JSON          └──┬───────────────┬──────┘
                                                      │               │ pushes
                                                      ▼               ▼
                              ┌─────────────────────────┐   ┌──────────────────┐
     BACKUP (daily) ◀──────── │ screentime.db (SQLite)  │   │ api.github.com   │
     iCloud Drive             └─────────────────────────┘   └──────────────────┘
```

One launchd agent (macOS's built-in service manager), `local.jeryl-os.server`, keeps `server.py` running: started at login, restarted if it exits. The server also runs an hourly loop that writes the daily backup and checks GitHub after noon.

## Components

### 1. Storage: `screentime.db` (SQLite)

All state lives in one SQLite file (the name is left over from the phone-data days):

| Table | Contents | Lifecycle |
|---|---|---|
| `habits` | habit list: name, source of an automatic habit (`github`; empty when ticked by hand), order, created, archived. (The old `kind` column is still written but no longer read.) | edited from the page |
| `habit_targets` | `(habit, week_start) → per_week`: weekly target from that week on | edited from the page |
| `habit_log` | `(date, habit, done)` habit ticks | written by the API |
| `evidence` | `(source, ref) → date, time, detail`: things that happened, e.g. a push to GitHub | append-only |
| `source_checks` | per source: last try, last successful check, last error | updated on every check |

None of this can be regenerated, which is why backups exist (see below). Databases from before 2026-12-10 also still hold the old phone tables (`events`, `sessions`, `devices`, `files`, `ingest_runs`); nothing reads them.

### 2. Server and API: `server.py`

A FastAPI application served by uvicorn on `127.0.0.1:8765`. It serves the page and a JSON API from the same process and port. `server.py` itself is only the HTTP layer (routes, input checks, security); each job has its own module:

| Module | Job |
|---|---|
| `config.py` | where files live; reading `sources.json` |
| `localtime.py` | the one time zone (UTC+8) and date helpers |
| `db.py` | opening `screentime.db`; creating the tables at startup |
| `habits.py` | habit storage and edits |
| `progress.py` | habit results per day and week, hit rates |
| `github.py` | pushes as evidence for Coding |
| `jobs.py` | the GitHub check and the hourly loop (backups, GitHub after noon) |

Routes:

| Method and path | Purpose |
|---|---|
| `GET /` | the page: progress, this week (`frontend/dist/index.html`) |
| `GET /api/week?start=` | one Monday–Sunday week: habit list, results per day, targets (`progress.for_week`) |
| `GET /api/habits` | all habits, archived included, with current targets |
| `POST /api/habits` | add a habit, body `{"label": "Read", "per_week": 7}` |
| `PATCH /api/habits/{habit}` | rename, change target, archive or restore: `{"label"?, "per_week"?, "archived"?}` |
| `POST /api/habits/order` | set display order, body `{"ids": [...]}` |
| `PUT /api/habits/{date}/{habit}` | tick or untick a habit, body `{"done": true}` |
| `GET /api/history?days=&end=` | habit results per day and per-habit hit rates, for the progress view (`progress.history`) |
| `POST /api/sources/check?force=` | ask GitHub for new pushes; skipped if today already has one or the last try was under 10 minutes ago, unless `force=true` (the refresh button) |
| `GET /docs`, `GET /redoc` | interactive API documentation (Swagger UI, ReDoc) |

The built scripts, styles and fonts are served as files under `/assets` (from `frontend/dist/assets`; names are hashed, so they can be cached).

**Habits** (`habits.py`, results in `progress.py`). Every habit has a weekly target from 1 to 7 times (7 means every day); a week is hit when ticks reach the target. Targets are stored with the week they start from, so changing one never rewrites past weeks. A habit added mid-week only counts the days since it was added, with its target scaled down to match. Archiving hides a habit from that week on and keeps its ticks. Every habit is ticked by hand except Coding, which fills itself in from GitHub pushes (below) and can't be ticked. For Coding, a day is a miss only once GitHub has been checked on or after it; before that it shows as unknown. Ticks made by hand before Coding became automatic are kept and shown as self-reported, but don't count. Re-computing on every request takes milliseconds at this data volume and avoids keeping a cache in sync.

#### Evidence sources: `github.py`

"Coding" counts a day if you pushed to GitHub that day, whenever the commits were made. Each check is one request for your repos sorted by latest push, plus one request per repo pushed since the last check, for that repo's activity log (`GET /repos/{repo}/activity`), which records every push with its time. Each push is stored once in `evidence`, keyed by its activity ID; days are local dates (a push at 00:30 counts for the new day).

Checks run when the page opens (unless today already has a push, or the last try was under 10 minutes ago), on **↻ refresh**, and once a day after noon from the server's hourly loop, so days you never open the page are still recorded. If a check fails, the next one starts from the last successful one, an hour earlier to allow for slow recording on GitHub's side.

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

### 3. Front end: `frontend/`

React 19 + TypeScript, built with Vite into `frontend/dist`, which `server.py` serves. Data comes from the API through TanStack Query (`src/api/hooks.ts`), which caches responses and reloads the affected ones after a change; the response types in `src/api/types.ts` are written by hand to match the API. React Router keeps page state in the URL. The edit-habits panel uses Radix Dialog for focus handling and keyboard access. Styles are CSS modules plus shared design tokens (`src/styles/tokens.css`); fonts are self-hosted (`src/fonts/`, SIL Open Font License).

**Same origin.** The server that provides the API also serves the app, so the browser loads both from one origin and needs no CORS:

```
Browser                                    server.py  (one process, port 8765)
   │ GET /                                      │
   │ ─────────────────────────────────────────▶ │ page()        frontend/dist/index.html
   │ GET /assets/index-….js, .css, fonts        │
   │ ─────────────────────────────────────────▶ │ /assets       frontend/dist/assets
   │                                            │
   │ fetch("/api/week?start=…")                 │
   │ ─────────────────────────────────────────▶ │ week()        progress.for_week
   │ ◀────────────────────────────────── JSON ─ │
   │                                            │
   │ PUT /api/habits/{date}/{habit} on click    │
   │ ◀────────────────────────────────────────▶ │ set_habit()   habit_log
```

**Developing.** `cd frontend && npm run dev` serves the app with live reload on http://127.0.0.1:5173 and forwards `/api` to the running server. `npm run build` (type check, then build) updates what the server serves; reload the page to see it. `npm test` runs the unit tests (Vitest).

**Look.** Paper by day, lights off (dark) automatically from 9pm to 7am; the header switch or the L key overrides it, and the choice is remembered (`?lights=on|off` forces it for one visit). Section titles are italic serif. Handwritten pen notes in the margin come from simple rules on the data, for example "best week so far" beside the progress calendar; when no rule applies there is no note, and **boring mode** hides them all. The page has no explanatory text: hovering a day or a habit's auto tag explains it.

**State in the URL.** The week (`?week=`) and the progress view (`?progress=year`) are stored in the query string, so reloads and bookmarks keep them.

**The page** (`/`), top to bottom:

**Top**: a **↻ refresh** button that checks GitHub now (the arrow spins while it runs), and **edit habits**.

**Progress**, past month (a large calendar) or past year (one column per week, full width): each day is greener the more habits were done. Full green means every daily habit was done; weekly habits add green on days they're done but don't count against other days. In the month view each day also has one dot per habit, in board order: filled for done, a ring for a missed daily habit. Hovering a day lists what was done (✓), missed (✗) or not due that day (–), with weekly progress. Beside the grid: each habit's hit rate, in days for daily habits and in weeks reaching the target for weekly ones. `?progress=year` opens the year view.

**Week board** (no title), a compact table with one column per day, Monday to Sunday:
- above it, a sentence summing up the week (nights slept early, targets hit) and ‹ › to move between weeks
- one row per habit with its weekly target; click a circle to tick (future days can't be ticked). Coding is tagged **Auto** and shows ✓ with the repo pushed to, or ✗ "no push", instead of a clickable circle. If GitHub isn't set up or a check fails, the row says so
- progress against each target

**Edit habits** (or `/#edit`): add, rename, retarget, reorder, archive and restore habits; changes save as they're made.

### 4. Backups: `backup.py`

The server runs a background thread that checks hourly whether today's backup exists and writes one if not:

```
screentime.db ──SQLite backup API──▶ snapshot ──gzip──▶ iCloud Drive/jeryl-os-backups/screentime-YYYY-MM-DD.db.gz
              (consistent while in use)                  (last 30 kept)
```

The destination can be overridden with `JERYL_OS_BACKUP_DIR`. To restore: `gunzip -c <backup> > screentime.db`. When [hosted](#hosting), these daily snapshots go to the server's volume and Litestream additionally streams every change to Cloudflare R2.

## Design decisions

| Decision | Rationale | Revisit when |
|---|---|---|
| **SQLite, not a database server** | Single user and writer, a few rows a day. SQLite handles millions with no process, credentials or migrations to manage, and backups are a file copy. Hosting keeps one writer and adds Litestream for off-box replication. | Several machines or processes need to write concurrently |
| **No Docker for local use** | On the Mac it's a venv plus launchd, which is simpler and macOS-native. [Hosting](#hosting) uses a container, since a server needs one. | n/a |
| **launchd, not cron** | launchd is the supported macOS service manager. It catches up after sleep, restarts crashed services and starts them at login. | n/a |
| **Tick by hand, not read off the phone** | The iPhone data arrived too unreliably to trust (see [History](#history-the-iphone-data)). A tick takes a second and is always right. | A reliable phone data source turns up |
| **React + TypeScript, served by the same server** | Components and types are easier to review than one large HTML file, and the design needed more structure than vanilla JS gave. Serving the build from `server.py` keeps one origin, so no CORS. | n/a |
| **Habits in SQLite, not a config file** | The page can add and edit them, they are backed up with the ticks, and target changes are kept per week so past weeks stay accurate. | n/a |
| **GitHub repo activity, not the events feed** | The events feed missed most pushes in testing. The repo activity log is complete and gives exact push times, at one request per repo pushed since the last check. | GitHub fixes the feed, or you push to many repos a day |
| **Count pushes, not commits** | A push is a clear, dated action that can't land on a past day. Commits made offline count on the day they're pushed. | n/a |
| **Compute on request, no cache** | Milliseconds at this scale, and nothing can go stale. | Responses become noticeably slow |

## Privacy

This repository is public, and the data it processes is personal. They are kept apart in two layers:

1. **Git-ignored local data:** `*.db`, `sources.json` (GitHub token), `logs/`, `.screenshots/` and `CLAUDE.local.md`; plus, from the phone-data days, `raw/`, `apps.json`, `bin/` and `dashboard.html`, which may still exist locally.
2. **Git hooks** in `.githooks/`, which block commits and pushes that would leak data:

| Hook | Checks |
|---|---|
| `pre-commit` | private paths (even with `git add -f`), binaries, files over 1 MB, and personal identifiers or GitHub tokens in added lines |
| `commit-msg` | personal identifiers in the commit message |
| `pre-push` | everything above, for every commit being pushed |

The identifiers (email addresses, the home folder path, and app names and device IDs from any old phone data still on disk) are read at check time from the git-ignored local files and git config, so the list itself is never committed. Generic false positives go in `ALLOWED_TERMS` in `.githooks/check_private.py`. The hooks must be enabled once per clone:

```bash
git config core.hooksPath .githooks
```

Contributor rules, including those for AI assistants, are in `CLAUDE.md`.

## Setup and usage

**Requirements:** macOS, Python 3.11+, Node.js 22+ (to build the front end).

**Install (one time):**

```bash
git config core.hooksPath .githooks   # enable privacy hooks
./launchd/install.sh                  # venv + dependencies, build the front end, install the agent
```

`install.sh` also removes the old phone-data fetch agent if an older install left it behind. Its Full Disk Access entry (`jeryl-os-fetch`) can then be removed in System Settings → Privacy & Security → Full Disk Access.

For the Coding habit, create a GitHub token: GitHub → Settings → Developer settings → Fine-grained tokens → Generate. Choose **All repositories** and leave the permissions at the default read-only Metadata. Then:

```bash
cp sources.example.json sources.json && chmod 600 sources.json   # paste the token into it
```

**Use:**

| Task | How |
|---|---|
| Open jeryl-os | http://127.0.0.1:8765 (bookmark it), or `./dashboard.sh` |
| Tick a habit | click its circle on the week board |
| Check GitHub now | **↻ refresh** |
| Add or change habits | **edit habits** at the top, or http://127.0.0.1:8765/#edit |
| Rebuild after front-end changes | `cd frontend && npm run build`, then reload |
| Restart after Python changes | `launchctl kickstart -k gui/$(id -u)/local.jeryl-os.server` |
| Run the tests | `.venv/bin/python -m unittest discover tests` and `cd frontend && npm test` |
| Logs | `logs/server.log` |
| Uninstall the agent | `./launchd/install.sh uninstall` |

**Environment variables:**

| Variable | Default | Purpose |
|---|---|---|
| `SCREENTIME_DB` | `./screentime.db` | database location |
| `JERYL_OS_PORT` | `8765` | server port |
| `JERYL_OS_BACKUP_DIR` | iCloud Drive/jeryl-os-backups | backup location |
| `JERYL_OS_SOURCES` | `./sources.json` | GitHub token file |
| `JERYL_OS_ALLOWED_HOST` | (unset) | extra Host/origin to trust when hosted (e.g. the Tailscale name) |
| `JERYL_OS_GITHUB_TOKEN` | (unset) | GitHub token from the environment, instead of `sources.json` |

## Hosting

jeryl-os can run on a server instead of your Mac, reachable only from your own devices over Tailscale, with the database continuously backed up to Cloudflare R2. The app is never exposed publicly, so there is no login to build. See **[DEPLOY.md](DEPLOY.md)** for the full walkthrough; in outline:

```
  your Mac / phone ──(Tailscale)──▶ Fly machine ─ uvicorn (private, 127.0.0.1)
   (Tailscale app)                    │           ─ litestream ──▶ Cloudflare R2
                                      └ volume /data (screentime.db + gz backups)
```

`Dockerfile`, `start.sh`, `fly.toml` and `litestream.yml` support this; none of them affect local use. The Tailscale node name is set with `TS_HOSTNAME` (default `jeryl-os`). Secrets (GitHub token, Tailscale key, R2 keys) are set as Fly secrets, never committed.

## Project layout

```
server.py                 FastAPI app: routes, input checks, security
config.py                 file locations, reading sources.json
localtime.py              the time zone and date helpers
db.py                     opening the database, creating tables
habits.py                 habit storage and edits
progress.py               habit results per day and week, hit rates
github.py                 Coding habit evidence: your pushes, from GitHub
jobs.py                   GitHub check, and the hourly backup and GitHub loop
backup.py                 daily gzip snapshots of screentime.db
tests/                    Python tests (unittest; made-up data, in-memory databases)
frontend/                 React + TypeScript front end (Vite), built to frontend/dist
  src/api/                typed API responses and data hooks
  src/components/         page frame and small shared components
  src/lib/                formatting, light/dark, progress levels
  src/progress/           progress section: month calendar, year grid, hit rates
  src/week/               week board: auto readouts, tick circles
  src/habits/             edit-habits panel (Radix Dialog)
  src/pages/              the page and its top bar
  src/styles/             design tokens and base styles
  src/fonts/              self-hosted fonts (SIL Open Font License)
dashboard.sh              open the page
sources.example.json      template for sources.json (GitHub token)
requirements.txt          Python dependencies (FastAPI, uvicorn)
Dockerfile                image for hosting: front end + app + Tailscale + Litestream
start.sh                  hosted entry point (Tailscale up, restore, run under Litestream)
fly.toml                  Fly.io app, volume mount, always-on machine
litestream.yml            replicate screentime.db to Cloudflare R2
DEPLOY.md                 remote hosting walkthrough
.dockerignore             keeps personal data and local files out of the image
launchd/
  install.sh              sets up venv, builds the front end, installs the server agent
.githooks/                privacy checks for commits and pushes
.claude/skills/           Claude Code skills: screenshot-driven UI work, pre-push docs check
CLAUDE.md                 rules for contributors and AI assistants
```

## Limitations

- **Self-reported.** Apart from Coding, a habit is only as honest as your ticks.
- **Coding means pushing.** Work that isn't pushed to GitHub (local-only commits, other platforms) doesn't count. Private repos owned by an organisation are only seen if the organisation allows fine-grained tokens.

## History: the iPhone data

Until 2026-12-10, jeryl-os also read iPhone Screen Time data, which macOS syncs to the Mac's Biome store (`~/Library/Biome/streams/restricted/App.InFocus`) when Screen Time → Share Across Devices is on. A copy-only helper with Full Disk Access copied the files, a parser decoded Apple's undocumented SEGB v2 + protobuf format into app sessions, and the page showed doom scrolling per day, a "last night" view, a details page, and "Slept early" worked out from when the phone went down.

It was dropped because the sync was too unreliable. The iPhone sends its data in 128 KB files, and a file sent part-way through a day was often never sent again once full, so stretches of many hours went missing and recent days arrived up to a day late. Totals were understated and gaps looked like sleep. Apple's official Screen Time API keeps the data inside a sandbox, so there was no better source. The code is in git history: the last version with it is commit `f12b7b7`.
