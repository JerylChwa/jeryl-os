# jeryl-os

A personal operating system for tracking phone usage, habits and goals over time. It starts with iPhone Screen Time, which is the part that works today.

## How it works today

```
iPhone ──(iCloud, automatic, periodic)──▶ Mac Biome store
   ~/Library/Biome/streams/restricted/App.InFocus/remote/<device-uuid>/
                │
                │  bin/jeryl-os-fetch — copies new/changed files only
                │  (launchd: daily at 12:00 + on demand from dashboard.sh;
                │   the ONLY program with Full Disk Access)
                ▼
          raw/remote/…  + raw/sync.db
                │
                │  parse_biome.py — decode SEGB + protobuf
                ▼
          screentime.db  (SQLite: devices, events, sessions)
                │
                │  server.py (FastAPI, always running via launchd)
                │  build_dashboard.compute() for any date range + habit API
                ▼
          http://127.0.0.1:8765  (dashboard in the browser)
```

### 1. iPhone → Mac (Apple)
With **Screen Time → Share Across Devices** turned on for both the iPhone and the Mac, iOS syncs app-focus events to the Mac's Biome store over iCloud. Each synced device has its own folder named by UUID. The iPhone's folder is identified using `sync.db` (`DevicePeer` table, `platform = 2`). Syncing happens periodically rather than in real time, so the Mac may be hours behind the phone.

### 2. Biome → `raw/` (automatic: daily + on demand)
`~/Library/Biome` is protected, and macOS has no permission narrower than Full Disk Access (FDA) that can read it. To keep FDA as small as possible, it is granted to one tiny C program, `bin/jeryl-os-fetch` (source: `launchd/fetch_helper.c`), which:
- takes no arguments or config and runs no other programs; its source and destination paths are fixed at compile time
- copies only `App.InFocus/remote/` and `sync/sync.db` into `raw/`, and only files that are new or changed (size/mtime), each via temp file + rename
- never deletes from `raw/`, so files Biome has expired are kept until they are parsed

A launchd LaunchAgent (`local.jeryl-os.fetch`, installed by `launchd/install.sh`) runs it **once a day at 12:00** (or on next wake) as a safety net against Biome's ~28-day retention, and `dashboard.sh` triggers it on demand. Because launchd starts the helper directly, the helper's own FDA grant applies, so Terminal doesn't need FDA. The grant is tied to this exact binary: rebuilding it (only when the `.c` file changes) means granting it again. Parsing and building need no special permissions.

### 3. Parsing (`parse_biome.py`)
The Biome files use Apple's undocumented **SEGB v2** container. The layout below was worked out from hex dumps:

| Part | Layout |
|---|---|
| Header (0x00–0x1F) | `b"SEGB"`, `u32 entry_count`, `f64 created`, … |
| Records (from 0x20) | `u32 crc`, `u32 ?`, protobuf payload, padded to 4 bytes |
| Trailer (end of file, read backwards) | `entry_count` × 16 B: `u32 end_offset` (relative to 0x20), `u32 state` (1 = written), `f64 timestamp` |

Protobuf fields observed in the payload:

| Field | Meaning |
|---|---|
| 1 | transition reason (e.g. `…transitionReason.appswitcher`) |
| 3 | 1 = app came into focus, 0 = app left focus |
| 4 | timestamp, f64, Mac absolute time (seconds since 2001-01-01) |
| 6 | bundle ID (e.g. `com.apple.mobilesafari` = Safari) |
| 9 / 10 | app version / build |

Events are paired (focus → unfocus) into **sessions**. Because a phone shows one app at a time, a new focus event replaces whichever app was open before. When an unfocus and a focus share the same timestamp (about 4k times a month), the unfocus is processed first; getting this order wrong silently drops about 30% of sessions.

Ingest is **incremental**: `events` is permanent and unique on `(device, ts, bundle, is_start)` (`INSERT OR IGNORE`), `files` records each source file's size/mtime so unchanged files are skipped, `ingest_runs` logs every run, and `sessions` is rebuilt from the full event history each time. A v0.1 database is migrated automatically.

### 4. Dashboard (`server.py` + `build_dashboard.py`)
`server.py` is a small FastAPI app that launchd keeps running at http://127.0.0.1:8765. It serves `dashboard_template.html`, which loads its numbers from the API:
- `GET /api/summary?start=&end=`: everything on the page for a date range (`build_dashboard.compute`)
- `GET /api/habits`, `PUT /api/habits/<date>/<habit>`: habit ticks, stored in `screentime.db` (`habit_log`); the list is in `habits.json`
- `POST /api/refresh`: run the fetch job, then parse

Interactive API docs (Swagger UI) are at http://127.0.0.1:8765/docs, ReDoc at `/redoc`.

The server also writes a daily compressed backup of `screentime.db` (`backup.py`) to iCloud Drive → `jeryl-os-backups/` (override with `JERYL_OS_BACKUP_DIR`), keeping the last 30. Restore with `gunzip -c <backup> > screentime.db`. Data stays in the one SQLite file: no Docker or database server needed for a single-user local app. The server listens on 127.0.0.1 only, rejects requests for other hostnames (DNS rebinding) and refuses cross-site writes. `python3 build_dashboard.py` still bakes a static `dashboard.html` without the server. The dashboard shows:
- a date range picker (7/28/90 days, all, or custom; kept in the URL)
- KPIs for the range compared with the period before (screen time, after-11pm time, app switches)
- daily screen time split by category, with a goal line
- top apps
- a weekday × hour heatmap, with 11pm–4am highlighted
- goals with streaks and hit/miss history (targets set in `goals.json`)
- habits you tick off per day, with the last 14 days
- month-over-month table

### Run it
One-time setup:
```bash
./launchd/install.sh   # venv, build bin/jeryl-os-fetch, install fetch job + server
# then: System Settings → Privacy & Security → Full Disk Access → add bin/jeryl-os-fetch
```
Day to day:
```bash
open http://127.0.0.1:8765   # or bookmark it; "Refresh data" fetches new data
./dashboard.sh              # same, from the terminal: refresh then open
./launchd/install.sh uninstall
```
Logs: `logs/fetch.log`, `logs/server.log`. After changing Python code, restart the server: `launchctl kickstart -k gui/$(id -u)/local.jeryl-os.server`.

## Keeping personal data out of this public repo
All personal data (`raw/`, `screentime.db`, `dashboard.html`, `apps.json`, `logs/`) stays local and is git-ignored. Git hooks in `.githooks/` add a second layer: they block commits or pushes that force-add private files, add binaries or files over 1 MB, or contain personal identifiers (your app names, device IDs, email, home path) in code or commit messages. The identifier list is built from your local private files when the hooks run, so it is never committed. Enable the hooks once per clone:
```bash
git config core.hooksPath .githooks
```
Rules for contributors (and Claude) are in `CLAUDE.md`.

## Constraints and known issues

- **About 4 weeks of retention.** iOS/Biome only keeps roughly 28 days. The daily fetch covers this as long as the Mac is awake and logged in at least once every few weeks.
- **`raw/` only grows.** It keeps expired Biome files on purpose (about 165 MB per month, mostly other devices). Pruning already-parsed files is a later task.
- **Reverse-engineered format.** One header field is still unknown, and an iOS update could change the format without warning. There are no tests yet.
- **Approximate sessions.** A focus event with no matching unfocus is dropped, and any session over 4 hours is discarded. A first check against Screen Time (one day, hour by hour, plus per-app totals) matched within a few minutes per hour.
- **Up to about a day behind.** The iPhone appears to sync Biome data to the Mac in 128 KB chunks, only once each chunk is full, so the newest hours arrive late. The dashboard fades the incomplete last day and leaves it out of averages. Screen Time on the Mac reads a fresher source; switching to it was considered and deferred, since trends matter more than same-day numbers.
- **"App switches" is not the same as phone pickups.** It counts every focus change.
- **No official API.** Apple's Screen Time API (`DeviceActivityReport`) keeps usage data inside a sandboxed extension that can't export it outside the EU, so the Mac Biome route is the only way to get raw data.
- **SQLite on the Cowork mount** fails with a disk I/O error. Writing the DB elsewhere works (`SCREENTIME_DB=/path/to/db`).
- **App names and categories** come from a hand-written `apps.json` (git-ignored, since it reveals which apps you use; copy `apps.example.json` to start). Unknown apps fall into "Other".

## Next steps

1. ~~Incremental ingest~~ (done in v0.2)
2. **Automate.** A launchd job that runs `sync.sh` hourly.
3. **Validate.** Compare daily totals with Settings → Screen Time, tune the session-pairing rules, and add parser tests using a small fixture file.
4. **API and frontend.** A local server (FastAPI/Express) serving JSON from SQLite, plus a proper frontend with date-range selection.
5. **Manual habits.** Tick off gym, reading and so on, stored in SQLite and shown next to screen time.
6. **Interventions.** Add friction after 11pm (iOS Shortcuts automation on app open, or the Screen Time API's threshold and shield features).
7. **Later.** Host it so it can be viewed from the phone.

## Files

| File | Purpose |
|---|---|
| `sync.sh` | Snapshot Biome → `raw/`, then parse and build |
| `parse_biome.py` | SEGB/protobuf parser → `screentime.db` |
| `build_dashboard.py` | Aggregations → `dashboard.html` |
| `dashboard_template.html` | Dashboard UI (vanilla JS + SVG, no dependencies) |
| `goals.json` | Daily goal targets |
| `apps.example.json` | Template for `apps.json`: bundle ID → (name, category) |

`raw/`, `*.db`, `dashboard.html` and `apps.json` contain personal data and are git-ignored.
