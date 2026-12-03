"""Evidence for the Coding habit: a day counts if you pushed to GitHub that day.

Each check asks for your repos sorted by latest push, then, only for repos pushed
since the last check, that repo's activity log (GET /repos/{repo}/activity), which
records every push with the time it reached GitHub. So a quiet day costs one
request. (The account-wide events feed was tried first: it silently missed most
pushes, so it isn't used.)

The token lives in the git-ignored sources.json: {"github": {"token": "..."}}.
A fine-grained token with read-only access to all your repos is enough; with it,
pushes to private repos count too.

    .venv/bin/python github.py          # check now and print what was found
"""
import datetime as dt, json, os, sqlite3, threading, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.environ.get("JERYL_OS_SOURCES", os.path.join(HERE, "sources.json"))
API = "https://api.github.com"
SOURCE = "github"
RECHECK_AFTER = 600          # seconds: when the page opens, don't ask again sooner than this
_lock = threading.Lock()


def token():
    try:
        return (json.load(open(CONFIG)).get(SOURCE) or {}).get("token") or None
    except (OSError, ValueError):
        return None


def _get(path, tok):
    req = urllib.request.Request(API + path, headers={
        "Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "jeryl-os"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise OSError(f"HTTP {e.code} for {path.split('?')[0]}") from None


def _state(con):
    row = con.execute("select tried_at, checked_at, error, state from source_checks where source=?",
                      (SOURCE,)).fetchone()
    tried, checked, error, state = row or (None, None, None, None)
    return tried, checked, error, json.loads(state or "{}")


def status(con):
    """For the page: is a token set up, when was GitHub last checked, and did it fail."""
    _, checked, error, _ = _state(con)
    return {"configured": token() is not None, "checked_at": checked, "error": error}


def due(con, today, now=None):
    """Worth asking GitHub? Not if today already has a push, or we asked a moment ago."""
    now = now or time.time()
    if con.execute("select 1 from evidence where source=? and date=?", (SOURCE, today)).fetchone():
        return False
    tried = _state(con)[0]
    return tried is None or now - tried > RECHECK_AFTER


PUSHES = {"push", "force_push", "branch_creation"}   # the first push of a branch is a creation
MARGIN = 3600   # re-read an hour before the last check, in case GitHub was slow to record a push


def check(con, tz):
    """Fetch new pushes into the evidence table. Returns {"new": n} or {"error": ...}."""
    if not _lock.acquire(blocking=False):
        return {"new": 0, "busy": True}
    try:
        tok = token()
        now = time.time()
        _, checked, _, state = _state(con)
        if not tok:
            err = "no GitHub token: add one to sources.json (see sources.example.json)"
            _save(con, now, checked, err, state)
            return {"error": err}
        # first run: back to when the first GitHub-based habit started
        first = con.execute("select min(created) from habits where source=?", (SOURCE,)).fetchone()[0]
        since = checked - MARGIN if checked else \
            dt.datetime.fromisoformat(first or dt.date.today().isoformat()).timestamp() - tz
        ts = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
        try:
            if not state.get("login"):
                state["login"] = _get("/user", tok)["login"]
            repos = _get("/user/repos?sort=pushed&per_page=100", tok)
            found = []
            for r in repos:
                if not r.get("pushed_at") or ts(r["pushed_at"]) < since:
                    break                         # sorted by latest push, so the rest are older
                acts = _get(f"/repos/{r['full_name']}/activity?actor={state['login']}&per_page=100", tok)
                found += [(r["full_name"], a) for a in acts
                          if a["activity_type"] in PUSHES and ts(a["timestamp"]) >= since]
        except (OSError, ValueError, KeyError, TypeError) as e:   # URLError/HTTPError are OSErrors
            err = f"GitHub check failed: {e}"
            _save(con, now, checked, err, state)
            return {"error": err}
        new = 0
        for repo, a in found:
            at = ts(a["timestamp"])
            day = dt.datetime.utcfromtimestamp(at + tz).date().isoformat()
            branch = (a.get("ref") or "").removeprefix("refs/heads/")
            new += con.execute("insert or ignore into evidence values (?,?,?,?,?)",
                               (SOURCE, str(a["id"]), day, at,
                                f"{repo} ({branch})" if branch else repo)).rowcount
        _save(con, now, now, None, state)
        return {"new": new}
    finally:
        _lock.release()


def _save(con, tried, checked, error, state):
    con.execute("insert into source_checks values (?,?,?,?,?) on conflict(source) do update set "
                "tried_at=excluded.tried_at, checked_at=excluded.checked_at, error=excluded.error, "
                "state=excluded.state", (SOURCE, tried, checked, error, json.dumps(state)))
    con.commit()


if __name__ == "__main__":
    import habits, metrics as bd
    con = sqlite3.connect(bd.DB, timeout=10)
    habits.init(con, dt.date.today())
    print(check(con, bd.TZ))
    for row in con.execute("select date, detail from evidence where source=? order by at desc limit 10", (SOURCE,)):
        print(*row)
