"""jeryl-os local server: the dashboard page plus a small JSON API over screentime.db.

    .venv/bin/python server.py          # http://127.0.0.1:8765
Kept running by launchd (see launchd/install.sh). Listens on 127.0.0.1 only.
"""
import datetime as dt, os, sqlite3, subprocess, sys, threading, time

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

import build_dashboard as bd

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("JERYL_OS_PORT", "8765"))
FETCH_JOB = f"gui/{os.getuid()}/local.jeryl-os.fetch"
LOCAL_HOSTS = ["127.0.0.1", "localhost"]

app = FastAPI(title="jeryl-os", docs_url=None, redoc_url=None, openapi_url=None)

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


def db():
    return sqlite3.connect(bd.DB, timeout=10)


def iso_date(v, name):
    if v is None: return None
    try:
        return dt.date.fromisoformat(v).isoformat()
    except ValueError:
        raise HTTPException(400, f"{name} must be YYYY-MM-DD")


@app.get("/", response_class=HTMLResponse)
def page():
    return open(os.path.join(HERE, "dashboard_template.html")).read()


@app.get("/api/summary")
def summary(start: str | None = None, end: str | None = None):
    con = db()
    try:
        return bd.compute(con, iso_date(start, "start"), iso_date(end, "end"))
    finally:
        con.close()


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
    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(409, "a refresh is already running")
    try:
        fetch = _fetch()
        parse = subprocess.run([sys.executable, os.path.join(HERE, "parse_biome.py")],
                               capture_output=True, text=True, cwd=HERE)
        return {"fetch": fetch, "parse": {"ok": parse.returncode == 0,
                                          "message": (parse.stdout or parse.stderr).strip()[-500:]}}
    finally:
        _refresh_lock.release()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
