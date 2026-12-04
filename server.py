"""jeryl-os local server: the dashboard page plus a small JSON API over screentime.db.

    .venv/bin/python server.py          # http://127.0.0.1:8765
Kept running by launchd (see launchd/install.sh). Listens on 127.0.0.1 only.
"""
import datetime as dt, os, sqlite3, subprocess, sys, threading, time

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import backup
import github
import habits
import metrics as bd

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("JERYL_OS_PORT", "8765"))
FETCH_JOB = f"gui/{os.getuid()}/local.jeryl-os.fetch"
LOCAL_HOSTS = ["127.0.0.1", "localhost"]

# API docs: Swagger UI at /docs, ReDoc at /redoc (local only, like everything else).
app = FastAPI(title="jeryl-os", description="Local API over screentime.db: dashboard numbers, habits, refresh.")

# Only answer requests addressed to this machine by name. Blocks DNS-rebinding,
# where a website points its own domain at 127.0.0.1 to read local servers.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)


@app.middleware("http")
async def same_origin_writes(request: Request, call_next):
    """Refuse changes (POST/PUT/DELETE) sent by other websites in your browser."""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and origin not in {f"http://{h}:{PORT}" for h in LOCAL_HOSTS}:
            return JSONResponse({"detail": "cross-origin request refused"}, status_code=403)
    return await call_next(request)


# Fonts and other static assets used by the page.
app.mount("/static", StaticFiles(directory=os.path.join(HERE, "static")), name="static")


def db():
    return sqlite3.connect(bd.DB, timeout=10)


def today():
    return dt.datetime.utcfromtimestamp(time.time() + bd.TZ).date().isoformat()


def init_db():
    """Habits and ticks live next to the screen time data. Unlike the Biome-derived
    tables they can't be regenerated, so they're never dropped or rebuilt."""
    con = db()
    try:
        habits.init(con, dt.date.fromisoformat(today()))
    finally:
        con.close()


init_db()


def iso_date(v, name):
    if v is None: return None
    try:
        return dt.date.fromisoformat(v).isoformat()
    except ValueError:
        raise HTTPException(400, f"{name} must be YYYY-MM-DD")


WEB = os.path.join(HERE, "web")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def board_page():
    """Main page: this week's habits and doom scrolling."""
    p = os.path.join(WEB, "index.html")
    return open(p if os.path.exists(p) else os.path.join(WEB, "details.html")).read()


@app.get("/details", response_class=HTMLResponse, include_in_schema=False)
def details_page():
    """Phone details: last night, when you doom scroll, daily chart, apps, months."""
    return open(os.path.join(WEB, "details.html")).read()


# ---- new front end (React, frontend/): built to frontend/dist, served at /next ----
DIST = os.path.join(HERE, "frontend", "dist")


@app.get("/next", include_in_schema=False)
@app.get("/next/{path:path}", include_in_schema=False)
def next_app(path: str = ""):
    """Built files as they are; any other path is a page of the app, so it gets
    index.html and the app's router picks the page."""
    f = os.path.normpath(os.path.join(DIST, path))
    if path and f.startswith(DIST + os.sep) and os.path.isfile(f):
        return FileResponse(f)
    index = os.path.join(DIST, "index.html")
    if not os.path.exists(index):
        raise HTTPException(404, "front end not built: run `npm run build` in frontend/")
    return FileResponse(index)


@app.get("/api/summary")
def summary(start: str | None = None, end: str | None = None):
    """Everything the dashboard shows for [start, end] (YYYY-MM-DD, inclusive).
    Defaults to the last 28 full days."""
    con = db()
    try:
        return bd.compute(con, iso_date(start, "start"), iso_date(end, "end"))
    finally:
        con.close()


@app.get("/api/week")
def week(start: str | None = None):
    """Doom scrolling, sleep and habit ticks for the week (Mon-Sun) containing `start`.
    Defaults to the current week."""
    d = dt.date.fromisoformat(iso_date(start, "start") or today())
    monday = d - dt.timedelta(days=d.weekday())
    con = db()
    try:
        out = bd.week(con, monday)
        out["habits"] = habits.for_week(con, monday, out["days"])
        out["sources"] = {"github": github.status(con)}
    finally:
        con.close()
    return out


@app.get("/api/history")
def history(days: int = 365, end: str | None = None):
    """Habit results per day for the `days` days up to `end` (default today),
    for the month/year view."""
    if not 1 <= days <= 800:
        raise HTTPException(400, "days must be 1-800")
    last = dt.date.fromisoformat(iso_date(end, "end") or today())
    first = last - dt.timedelta(days=days - 1)
    con = db()
    try:
        stats = bd.day_stats(con, bd.load_apps())
        out = habits.history(con, first, last, lambda mon: bd.week(con, mon, stats)["days"])
    finally:
        con.close()
    out.update(start=first.isoformat(), end=last.isoformat(), today=today())
    return out


# ---- habits ----
class Tick(BaseModel):
    done: bool


class NewHabit(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    per_week: int = Field(ge=1, le=7, description="times a week; 7 = every day")


class HabitChange(BaseModel):
    label: str | None = Field(None, min_length=1, max_length=40)
    per_week: int | None = Field(None, ge=1, le=7, description="applies from this week on")
    archived: bool | None = None


class Order(BaseModel):
    ids: list[str]


@app.get("/api/habits")
def list_habits():
    """Every habit, archived ones included, with its current weekly target."""
    con = db()
    try:
        return habits.list_all(con, dt.date.fromisoformat(today()))
    finally:
        con.close()


@app.post("/api/habits", status_code=201)
def add_habit(h: NewHabit):
    """Add a habit you tick by hand. It counts from today."""
    con = db()
    try:
        return {"id": habits.create(con, h.label.strip(), h.per_week, dt.date.fromisoformat(today()))}
    finally:
        con.close()


@app.patch("/api/habits/{habit}")
def change_habit(habit: str, c: HabitChange):
    """Rename, change the weekly target (from this week on), archive or restore.
    Archiving hides the habit from this week on; its ticks are kept."""
    con = db()
    try:
        habits.update(con, habit, dt.date.fromisoformat(today()),
                      label=c.label.strip() if c.label else None, per_week=c.per_week, archived=c.archived)
    except KeyError:
        raise HTTPException(404, f"unknown habit {habit!r}")
    finally:
        con.close()
    return {"id": habit}


@app.post("/api/habits/order")
def reorder_habits(o: Order):
    """Set the order habits appear in, top to bottom."""
    con = db()
    try:
        habits.reorder(con, o.ids)
    finally:
        con.close()
    return {"ids": o.ids}


@app.put("/api/habits/{date}/{habit}")
def set_habit(date: str, habit: str, tick: Tick):
    """Tick (done=true) or untick a habit for a day."""
    date = iso_date(date, "date")
    if date > today():
        raise HTTPException(400, "can't tick a future day")
    con = db()
    try:
        habits.set_tick(con, date, habit, tick.done)
    except KeyError:
        raise HTTPException(404, f"unknown habit {habit!r}")
    except ValueError as e:
        raise HTTPException(400, str(e))
    finally:
        con.close()
    return {"date": date, "habit": habit, "done": tick.done}


# ---- sources: evidence for auto habits (GitHub pushes for Coding) ----
def check_github(force=False):
    con = db()
    try:
        if not force and not github.due(con, today()):
            return {"skipped": True}
        return github.check(con, bd.TZ)
    finally:
        con.close()


@app.post("/api/sources/check")
def check_sources(force: bool = False):
    """Ask GitHub for new pushes. Skipped when today already has one or the last
    try was under 10 minutes ago, unless force=true. The page calls this on open."""
    return {"github": check_github(force)}


# ---- refresh: fetch new Biome files (via the launchd job), then parse ----
_refresh_lock = threading.Lock()


def _job_field(name):
    out = subprocess.run(["launchctl", "print", FETCH_JOB], capture_output=True, text=True).stdout
    for line in out.splitlines():
        k, _, v = line.strip().partition(" = ")
        if k == name: return v
    return None


def _fetch():
    """Run the fetch job (the only thing with Full Disk Access) and wait for it."""
    if _job_field("state") is None:
        return {"ok": False, "message": "fetch job not installed (run ./launchd/install.sh)"}
    before = int(_job_field("runs") or 0)
    subprocess.run(["launchctl", "kickstart", FETCH_JOB], check=False)
    deadline = time.time() + 120
    while time.time() < deadline:
        if int(_job_field("runs") or 0) > before and _job_field("state") == "not running":
            break
        time.sleep(0.2)
    log = os.path.join(HERE, "logs", "fetch.log")
    last = open(log).read().strip().splitlines()[-1] if os.path.exists(log) else ""
    return {"ok": _job_field("last exit code") == "0", "message": last}


@app.post("/api/refresh")
def refresh():
    """Copy new Biome files via the fetch job, then parse them into screentime.db."""
    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(409, "a refresh is already running")
    try:
        fetch = _fetch()
        parse = subprocess.run([sys.executable, os.path.join(HERE, "parse_biome.py")],
                               capture_output=True, text=True, cwd=HERE)
        return {"fetch": fetch, "parse": {"ok": parse.returncode == 0,
                                          "message": (parse.stdout or parse.stderr).strip()[-500:]},
                "github": check_github(force=True)}
    finally:
        _refresh_lock.release()


# ---- once a day, checked at startup and hourly: backups, and GitHub after noon ----
# (so days you never open the page still get their pushes recorded)
def _daily_loop():
    while True:
        now = dt.datetime.utcfromtimestamp(time.time() + bd.TZ)
        try:
            if now.hour >= 12:
                con = db()
                try:
                    tried = github._state(con)[0]
                finally:
                    con.close()
                if not tried or dt.datetime.utcfromtimestamp(tried + bd.TZ).date() < now.date():
                    r = check_github()
                    if r.get("error"): print(f"{now:%Y-%m-%d %H:%M} {r['error']}", flush=True)
        except Exception as e:  # same: a GitHub problem must not stop backups
            print(f"{now:%Y-%m-%d %H:%M} GitHub check FAILED: {e}", flush=True)
        try:
            path = backup.backup_if_due()
            if path: print(f"{dt.datetime.now():%Y-%m-%d %H:%M} backup written: {path}", flush=True)
        except Exception as e:  # never let a backup problem take the server down
            print(f"{dt.datetime.now():%Y-%m-%d %H:%M} backup FAILED: {e}", flush=True)
        time.sleep(3600)


if __name__ == "__main__":
    import uvicorn
    threading.Thread(target=_daily_loop, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
