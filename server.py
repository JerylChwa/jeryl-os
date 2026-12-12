"""jeryl-os local server: the web app and its JSON API, on http://127.0.0.1:8765.

    .venv/bin/python server.py

launchd keeps it running (see launchd/install.sh). The work lives elsewhere:
habits.py and progress.py (habits), github.py (pushes), jobs.py (hourly backups
and GitHub checks). This file is the HTTP
layer: routes, input checks, and the security rules below.

Interactive API docs: /docs and /redoc.
"""
import datetime as dt
import os
import sqlite3
import threading
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import config
import db
import habits
import jobs
import localtime
import progress
import github

PORT = int(os.environ.get("JERYL_OS_PORT", "8765"))
LOCAL_HOSTS = ["127.0.0.1", "localhost"]
# When hosted, the browser addresses the app by its public name (e.g. the
# Tailscale MagicDNS name), so that host and its https origin must be trusted
# too. Unset locally, so nothing changes there.
ALLOWED_HOST = os.environ.get("JERYL_OS_ALLOWED_HOST")
ALLOWED_HOSTS = LOCAL_HOSTS + ([ALLOWED_HOST] if ALLOWED_HOST else [])
OWN_ORIGINS = {f"http://{host}:{PORT}" for host in LOCAL_HOSTS}
if ALLOWED_HOST:
    OWN_ORIGINS |= {f"https://{ALLOWED_HOST}", f"http://{ALLOWED_HOST}"}
DIST = os.path.join(config.HERE, "frontend", "dist")      # the built front end (npm run build)


@asynccontextmanager
async def lifespan(app: FastAPI):
    con = db.connect()
    try:
        db.init(con)
    finally:
        con.close()
    threading.Thread(target=jobs.hourly, daemon=True).start()
    yield


app = FastAPI(title="jeryl-os", description="Local API: habits and the GitHub check.", lifespan=lifespan)


# ---- security -------------------------------------------------------------
# The server listens on 127.0.0.1 (reached directly when local, or proxied by
# Tailscale when hosted). Other websites open in your browser can still send
# requests to it. Three rules stop them doing harm:

# 1. Only answer requests addressed to this machine by a known name. Stops DNS
#    rebinding, where a website points its own domain at 127.0.0.1 to read local
#    servers. ALLOWED_HOSTS adds the public name when hosted.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)


@app.middleware("http")
async def guard(request: Request, call_next):
    # 2. Refuse changes (anything but GET) sent from another website.
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        site = request.headers.get("sec-fetch-site")
        if (origin and origin not in OWN_ORIGINS) or site in ("cross-site", "same-site"):
            return JSONResponse({"detail": "cross-origin request refused"}, status_code=403)
    response = await call_next(request)
    # 3. Never be shown inside another website's frame (stops click-jacking the
    #    tick buttons), and don't let the browser guess file types.
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# The app's own pages may only load scripts, styles and fonts from this server.
PAGE_POLICY = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
               "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


# ---- database and errors --------------------------------------------------
def open_db():
    con = db.connect()
    try:
        yield con
    finally:
        con.close()


DB = Annotated[sqlite3.Connection, Depends(open_db)]


@app.exception_handler(habits.UnknownHabit)
async def unknown_habit(request: Request, e: habits.UnknownHabit):
    return JSONResponse({"detail": f"unknown habit {e}"}, status_code=404)


@app.exception_handler(habits.NotAllowed)
async def not_allowed(request: Request, e: habits.NotAllowed):
    return JSONResponse({"detail": str(e)}, status_code=400)


def parse_date(value: str | None, name: str) -> dt.date | None:
    if value is None:
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise HTTPException(400, f"{name} must be YYYY-MM-DD")


# ---- pages ----------------------------------------------------------------
@app.get("/", include_in_schema=False)
def page():
    """The app's one page."""
    index = os.path.join(DIST, "index.html")
    if not os.path.exists(index):
        raise HTTPException(404, "front end not built: run `npm ci && npm run build` in frontend/")
    return FileResponse(index, headers={"Cache-Control": "no-cache", "Content-Security-Policy": PAGE_POLICY})


os.makedirs(os.path.join(DIST, "assets"), exist_ok=True)    # so this works before the first build
app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")


# ---- habits ---------------------------------------------------------------
@app.get("/api/week")
def week(con: DB, start: str | None = None):
    """Habits for the week (Monday to Sunday) containing `start`; this week by default."""
    today = localtime.today()
    monday = localtime.monday_of(parse_date(start, "start") or today)
    return {"start": monday.isoformat(), "today": today.isoformat(),
            "days": progress.week_days(monday, today), "habits": progress.for_week(con, monday),
            "sources": {"github": github.status(con)}}


Label = Annotated[str, Field(min_length=1, max_length=40)]
PerWeek = Annotated[int, Field(ge=1, le=7, description="times a week; 7 = every day")]


class NewHabit(BaseModel):
    label: Label
    per_week: PerWeek


class HabitChange(BaseModel):
    label: Label | None = None
    per_week: PerWeek | None = Field(None, description="applies from this week on")
    archived: bool | None = None


class Order(BaseModel):
    ids: list[Annotated[str, Field(max_length=64)]] = Field(max_length=200)


class Tick(BaseModel):
    done: bool


@app.get("/api/history")
def history(con: DB, days: int = 365, end: str | None = None):
    """Habit results per day for the `days` days up to `end` (today by default),
    and each habit's hit rate: the progress view."""
    if not 1 <= days <= 800:
        raise HTTPException(400, "days must be 1-800")
    last = parse_date(end, "end") or localtime.today()
    first = last - dt.timedelta(days=days - 1)
    out = progress.history(con, first, last)
    return {**out, "start": first.isoformat(), "end": last.isoformat(), "today": localtime.today().isoformat()}


@app.get("/api/habits")
def list_habits(con: DB):
    """Every habit, archived ones included, with this week's target."""
    return habits.list_all(con, localtime.today())


@app.post("/api/habits", status_code=201)
def add_habit(con: DB, h: NewHabit):
    """Add a habit ticked by hand. It counts from today."""
    return {"id": habits.create(con, h.label.strip(), h.per_week, localtime.today())}


@app.patch("/api/habits/{habit}")
def change_habit(con: DB, habit: str, c: HabitChange):
    """Rename, change the weekly target (from this week on), archive or restore."""
    label = c.label.strip() if c.label else None
    habits.update(con, habit, localtime.today(), label=label, per_week=c.per_week, archived=c.archived)
    return {"id": habit}


@app.post("/api/habits/order")
def reorder_habits(con: DB, o: Order):
    """Set the order habits appear in, top to bottom."""
    habits.reorder(con, o.ids)
    return {"ids": o.ids}


@app.put("/api/habits/{date}/{habit}")
def set_tick(con: DB, date: str, habit: str, tick: Tick):
    """Tick (done=true) or untick a habit for a day."""
    day = parse_date(date, "date")
    if day > localtime.today():
        raise HTTPException(400, "can't tick a future day")
    habits.set_tick(con, day.isoformat(), habit, tick.done)
    return {"date": day.isoformat(), "habit": habit, "done": tick.done}


# ---- data sources ---------------------------------------------------------
@app.post("/api/sources/check")
def check_sources(force: bool = False):
    """Ask GitHub for new pushes. Skipped when today already has one, or the last
    try was under 10 minutes ago, unless force=true. The page calls this on open,
    and with force=true from its refresh button."""
    return {"github": jobs.check_github(force)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
