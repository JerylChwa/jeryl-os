"""Work the server does besides answering the page.

  check_github()    ask GitHub for new pushes, unless there's nothing to gain
  hourly()          runs for as long as the server does: a backup once a day, and a
                    GitHub check after noon, so days you never open the page still count
"""
import time

import backup
import db
import github
import localtime


def check_github(force: bool = False) -> dict:
    con = db.connect()
    try:
        if not force and not github.due(con):
            return {"skipped": True}
        return github.check(con)
    finally:
        con.close()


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
