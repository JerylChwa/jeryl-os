"""Evidence for the Coding habit: a day counts if you pushed to GitHub that day.

Each check asks for your repos sorted by latest push and then, only for repos
pushed since the last check, reads that repo's activity log
(GET /repos/{repo}/activity), which records every push with the time it reached
GitHub. So a quiet day costs one request. (The account-wide events feed was
tried first: it silently missed most pushes.)

The token comes from sources.json: {"github": {"token": "..."}}. A fine-grained
token with read-only access to all your repos is enough.

    .venv/bin/python github.py          # check now and print the latest pushes
"""
import datetime as dt
import json
import threading
import time
import urllib.error
import urllib.request

import config
import localtime

SOURCE = "github"
API = "https://api.github.com"
RECHECK_AFTER = 600        # seconds: when the page opens, don't ask again sooner than this
MARGIN = 3600              # re-read an hour before the last check, in case GitHub was slow to record
PUSHES = {"push", "force_push", "branch_creation"}   # a branch's first push is a "creation"
_one_at_a_time = threading.Lock()


def token() -> str | None:
    return config.secret(SOURCE, "token")


def status(con) -> dict:
    """For the page: is a token set up, and did the last check fail."""
    _, _, error, _ = _last_check(con)
    return {"configured": token() is not None, "error": error}


def due(con, now: float | None = None) -> bool:
    """Worth asking? Not if today already has a push, or we asked a moment ago."""
    now = now or time.time()
    today = localtime.date_of(now).isoformat()
    if con.execute("select 1 from evidence where source=? and date=?", (SOURCE, today)).fetchone():
        return False
    tried = _last_check(con)[0]
    return tried is None or now - tried > RECHECK_AFTER


def tried_today(con) -> bool:
    tried = _last_check(con)[0]
    return tried is not None and localtime.date_of(tried) == localtime.today()


def check(con) -> dict:
    """Store new pushes as evidence. Returns {"new": n}, or {"error": "..."}."""
    if not _one_at_a_time.acquire(blocking=False):
        return {"new": 0, "busy": True}
    try:
        now = time.time()
        _, checked, _, state = _last_check(con)
        tok = token()
        if not tok:
            return _failed(con, now, checked, state, "no GitHub token: add one to sources.json "
                                                     "(see sources.example.json)")
        since = checked - MARGIN if checked else _first_day(con)
        try:
            pushes = _pushes_since(tok, since, state)
        except (OSError, ValueError, KeyError, TypeError) as e:   # network errors are OSErrors
            return _failed(con, now, checked, state, f"GitHub check failed: {e}")
        new = sum(_store(con, repo, push) for repo, push in pushes)
        _save(con, now, now, None, state)
        return {"new": new}
    finally:
        _one_at_a_time.release()


def _first_day(con) -> float:
    """First ever check: go back to the day the first GitHub habit started."""
    first = con.execute("select min(created) from habits where source=?", (SOURCE,)).fetchone()[0]
    day = dt.date.fromisoformat(first) if first else localtime.today()
    return localtime.to_ts(dt.datetime.combine(day, dt.time()))


def _pushes_since(tok: str, since: float, state: dict) -> list[tuple[str, dict]]:
    """[(repo, activity)] for your pushes since `since`. Remembers your login in `state`."""
    if not state.get("login"):
        state["login"] = _get("/user", tok)["login"]
    pushes = []
    for repo in _get("/user/repos?sort=pushed&per_page=100", tok):
        if not repo.get("pushed_at") or _ts(repo["pushed_at"]) < since:
            break                                  # sorted by latest push: the rest are older
        name = repo["full_name"]
        activity = _get(f"/repos/{name}/activity?actor={state['login']}&per_page=100", tok)
        pushes += [(name, a) for a in activity
                   if a["activity_type"] in PUSHES and _ts(a["timestamp"]) >= since]
    return pushes


def _store(con, repo: str, push: dict) -> int:
    """Save one push (once: it's keyed by its activity id). Returns 1 if it was new."""
    at = _ts(push["timestamp"])
    branch = (push.get("ref") or "").removeprefix("refs/heads/")
    detail = f"{repo} ({branch})" if branch else repo
    return con.execute("insert or ignore into evidence values (?,?,?,?,?)",
                       (SOURCE, str(push["id"]), localtime.date_of(at).isoformat(), at, detail)).rowcount


def _get(path: str, tok: str):
    request = urllib.request.Request(API + path, headers={
        "Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "jeryl-os"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        raise OSError(f"HTTP {e.code} for {path.split('?')[0]}") from None


def _ts(iso: str) -> float:
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def _last_check(con) -> tuple:
    """(tried_at, checked_at, error, state): checked_at is the last check that worked."""
    row = con.execute("select tried_at, checked_at, error, state from source_checks where source=?",
                      (SOURCE,)).fetchone()
    tried, checked, error, state = row or (None, None, None, None)
    return tried, checked, error, json.loads(state or "{}")


def _failed(con, now, checked, state, error) -> dict:
    _save(con, now, checked, error, state)
    return {"error": error}


def _save(con, tried, checked, error, state):
    con.execute("insert into source_checks values (?,?,?,?,?) on conflict(source) do update set "
                "tried_at=excluded.tried_at, checked_at=excluded.checked_at, error=excluded.error, "
                "state=excluded.state", (SOURCE, tried, checked, error, json.dumps(state)))
    con.commit()


if __name__ == "__main__":
    import db
    con = db.connect()
    db.init(con)
    print(check(con))
    for row in con.execute("select date, detail from evidence where source=? order by at desc limit 10", (SOURCE,)):
        print(*row)
