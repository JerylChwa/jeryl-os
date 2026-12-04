"""Work the server does besides answering the page.

  refresh()         copy new phone data, parse it, check GitHub (the page's refresh link)
  check_github()    ask GitHub for new pushes, unless there's nothing to gain
  hourly()          runs for as long as the server does: a backup once a day, and a
                    GitHub check after noon, so days you never open the page still count
"""
import os
import subprocess
import sys
import threading
import time

import backup
import config
import db
import github
import localtime

FETCH_JOB = f"gui/{os.getuid()}/local.jeryl-os.fetch"
FETCH_TIMEOUT = 120            # seconds
_one_refresh = threading.Lock()


class Busy(Exception):
    pass


def refresh() -> dict:
    if not _one_refresh.acquire(blocking=False):
        raise Busy("a refresh is already running")
    try:
        return {"fetch": _fetch(), "parse": _parse(), "github": check_github(force=True)}
    finally:
        _one_refresh.release()


def check_github(force: bool = False) -> dict:
    con = db.connect()
    try:
        if not force and not github.due(con):
            return {"skipped": True}
        return github.check(con)
    finally:
        con.close()


def _fetch() -> dict:
    """Run the fetch agent and wait for it. It is the only program with Full Disk
    Access (see launchd/fetch_helper.c), so the server asks launchd to run it."""
    if _job("state") is None:
        return {"ok": False, "message": "fetch job not installed (run ./launchd/install.sh)"}
    runs_before = int(_job("runs") or 0)
    subprocess.run(["launchctl", "kickstart", FETCH_JOB], check=False)
    deadline = time.time() + FETCH_TIMEOUT
    while time.time() < deadline:
        if int(_job("runs") or 0) > runs_before and _job("state") == "not running":
            break
        time.sleep(0.2)
    return {"ok": _job("last exit code") == "0", "message": _last_line(os.path.join(config.LOGS, "fetch.log"))}


def _job(field: str) -> str | None:
    """A field of `launchctl print` for the fetch agent, e.g. "state"; None if it isn't loaded."""
    out = subprocess.run(["launchctl", "print", FETCH_JOB], capture_output=True, text=True).stdout
    for line in out.splitlines():
        key, _, value = line.strip().partition(" = ")
        if key == field:
            return value
    return None


def _parse() -> dict:
    done = subprocess.run([sys.executable, os.path.join(config.HERE, "parse_biome.py")],
                          capture_output=True, text=True, cwd=config.HERE)
    return {"ok": done.returncode == 0, "message": (done.stdout or done.stderr).strip()[-500:]}


def _last_line(path: str) -> str:
    if not os.path.exists(path):
        return ""
    with open(path) as f:
        lines = f.read().strip().splitlines()
    return lines[-1] if lines else ""


def hourly():
    while True:
        _log_errors("GitHub check", _github_after_noon)   # a failure in one must not stop the other
        _log_errors("backup", _backup)
        time.sleep(3600)


def _github_after_noon():
    if localtime.local(time.time()).hour < 12:
        return
    con = db.connect()
    try:
        if github.tried_today(con):
            return
    finally:
        con.close()
    result = check_github()
    if result.get("error"):
        _log(result["error"])


def _backup():
    path = backup.backup_if_due()
    if path:
        _log(f"backup written: {path}")


def _log_errors(what: str, task):
    try:
        task()
    except Exception as e:                         # keep the loop (and the server) alive
        _log(f"{what} FAILED: {e}")


def _log(message: str):
    print(f"{localtime.stamp(time.time())} {message}", flush=True)
