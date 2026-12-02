# personal-tracker

A personal dashboard for tracking phone usage, habits and goals over time. It starts with iPhone Screen Time, which is the part that works today.

## How it works today

```
iPhone ──(iCloud, automatic, periodic)──▶ Mac Biome store
   ~/Library/Biome/streams/restricted/App.InFocus/remote/<device-uuid>/
                │
                │  sync.sh — MANUAL copy (needs Terminal Full Disk Access)
                ▼
          raw/remote/…  + raw/sync.db
                │
                │  parse_biome.py — decode SEGB + protobuf
                ▼
          screentime.db  (SQLite: devices, events, sessions)
                │
                │  build_dashboard.py — aggregate + bake JSON into HTML
                ▼
          dashboard.html  (static, open locally in a browser)
```

### 1. iPhone → Mac (Apple)
With **Screen Time → Share Across Devices** turned on for both the iPhone and the Mac, iOS syncs app-focus events to the Mac's Biome store over iCloud. Each synced device has its own folder named by UUID. The iPhone's folder is identified using `sync.db` (`DevicePeer` table, `platform = 2`). Syncing happens periodically rather than in real time, so the Mac may be hours behind the phone.

### 2. Biome → `raw/` (manual)
`~/Library/Biome` is a protected location. Rather than giving tools Full Disk Access, `sync.sh` (run from Terminal, which has Full Disk Access) copies a snapshot into `raw/`. **Right now this step only runs when it's triggered by hand.**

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

### 4. Dashboard (`build_dashboard.py`)
This step reads `screentime.db` and `goals.json`, then fills `dashboard_template.html` with a JSON blob to produce `dashboard.html`. The dashboard shows:
- 7-day KPIs compared with the week before (screen time, after-11pm time, app switches)
- daily screen time split by category, with a goal line
- top apps (last 7 days / all data)
- a weekday × hour heatmap, with 11pm–4am highlighted
- goals with streaks and 28-day hit/miss history (targets set in `goals.json`)
- month-over-month table
- a placeholder for manual habits (not wired up yet)

### Run it
```bash
./sync.sh            # copy → parse → build
open dashboard.html
```

## Constraints and known issues

- **Manual sync.** Nothing runs on a schedule yet.
- **About 4 weeks of retention.** iOS/Biome only keeps roughly 28 days. Any history not snapshotted in time is lost, so automating the sync is urgent.
- **Reverse-engineered format.** One header field is still unknown, and an iOS update could change the format without warning. There are no tests yet.
- **Approximate sessions.** A focus event with no matching unfocus is dropped, and any session over 4 hours is discarded. Totals haven't been checked against Settings → Screen Time yet.
- **"App switches" is not the same as phone pickups.** It counts every focus change.
- **No official API.** Apple's Screen Time API (`DeviceActivityReport`) keeps usage data inside a sandboxed extension that can't export it outside the EU, so the Mac Biome route is the only way to get raw data.
- **SQLite on the Cowork mount** fails with a disk I/O error. Writing the DB elsewhere works (`SCREENTIME_DB=/path/to/db`).
- **Static dashboard.** There's no server, no interactivity beyond hover and tabs, and nothing on mobile yet.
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
