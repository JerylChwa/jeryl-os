"""Habits: what you're tracking, how often, and progress per week.

Every habit has a weekly target of 1-7 times ("every day" is 7). Habits live in
screentime.db next to their ticks, so the page can edit them and they're backed up.

Tables
  habits         id, label, kind ('manual' ticks, or 'auto' from phone data),
                 position, created (date), archived (Monday it was archived, or null)
  habit_targets  (habit, week_start) -> per_week. A target applies from week_start
                 until the next change, so editing a target never rewrites past weeks.
  habit_log      (date, habit) -> done: manual ticks
"""
import datetime as dt, math, re, time

AUTO = {"slept_early": "Slept early"}   # habits filled in from phone data, not ticks

# First run: the habits the owner chose (2026-12). Later changes happen in the page.
SEED = [("slept_early", "Slept early", "auto", 7),
        ("coding", "Coding / building", "manual", 7), ("read", "Read", "manual", 7),
        ("leetcode", "LeetCode", "manual", 4), ("gym", "Gym", "manual", 4),
        ("run", "Run", "manual", 1)]


def monday_of(d):
    return d - dt.timedelta(days=d.weekday())


def init(con, today):
    con.execute("""create table if not exists habit_log(
        date text not null, habit text not null, done int not null, updated_at real not null,
        primary key (date, habit))""")
    con.execute("""create table if not exists habits(
        id text primary key, label text not null, kind text not null default 'manual',
        position int not null, created text not null, archived text)""")
    con.execute("""create table if not exists habit_targets(
        habit text not null references habits(id), week_start text not null,
        per_week int not null check (per_week between 1 and 7), primary key (habit, week_start))""")
    if not con.execute("select 1 from habits").fetchone():
        start = monday_of(today).isoformat()
        for i, (hid, label, kind, n) in enumerate(SEED):
            # slept early is worked out from phone data, so it has history from the start
            created = "2000-01-03" if kind == "auto" else start
            con.execute("insert into habits values (?,?,?,?,?,null)", (hid, label, kind, i, created))
            con.execute("insert into habit_targets values (?,?,?)", (hid, created, n))
    con.commit()


def _target(con, hid, monday):
    row = con.execute("select per_week from habit_targets where habit=? and week_start<=? "
                      "order by week_start desc limit 1", (hid, monday)).fetchone()
    return row[0] if row else 7


def list_all(con, today):
    """Every habit, archived included, with its current target (for the edit panel)."""
    mon = monday_of(today).isoformat()
    rows = con.execute("select id, label, kind, position, created, archived from habits "
                       "order by archived is not null, position").fetchall()
    return [{"id": i, "label": l, "kind": k, "position": p, "created": c, "archived": a,
             "per_week": _target(con, i, mon)} for i, l, k, p, c, a in rows]


def for_week(con, monday, week_days):
    """Habits shown in this week, each with per-day status and progress against its target.

    week_days: metrics.week()["days"]; supplies slept_early for the auto habit.
    A habit added mid-week only counts the days since it was added, and its target
    shrinks to match (e.g. 4 a week, added with 4 days left: 3).
    """
    mon, sun = monday.isoformat(), (monday + dt.timedelta(6)).isoformat()
    ticks = {}
    for d, h in con.execute("select date, habit from habit_log where done=1 and date between ? and ?", (mon, sun)):
        ticks.setdefault(h, set()).add(d)
    out = []
    for hid, label, kind, created, archived in con.execute(
            "select id, label, kind, created, archived from habits where created<=? and "
            "(archived is null or archived>?) order by position", (sun, mon)).fetchall():
        per_week = _target(con, hid, mon)
        days, open_days = {}, 0
        for d in week_days:
            iso = d["date"]
            if iso < created:
                days[iso] = None                                  # before the habit existed
                continue
            open_days += 1
            if kind == "auto":
                days[iso] = AUTO_VALUE[hid](d)
            else:
                days[iso] = iso in ticks.get(hid, ())
        target = min(per_week, math.ceil(per_week * open_days / 7)) if open_days else 0
        done = sum(1 for v in days.values() if v)
        out.append({"id": hid, "label": label, "kind": kind, "per_week": per_week,
                    "target": target, "done": done, "hit": target > 0 and done >= target,
                    "created": created, "days": days})
    return out


AUTO_VALUE = {"slept_early": lambda day: day["slept_early"]}   # True / False / None (no data)


def history(con, start, end, week_days_for):
    """Per-day habit results from start to end (dates), for the month/year view.

    week_days_for(monday) -> metrics.week()["days"]. Each day lists the habits that
    existed then, with v = True (done) / False (not done) / None (no phone data),
    and that habit's progress for its week. Per habit: how often it was hit
    (days for daily habits, weeks reaching the target for weekly ones).
    """
    days, per = [], {}
    mon = monday_of(start)
    while mon <= end:
        wdays = week_days_for(mon)
        future = {d["date"]: d["future"] for d in wdays}
        hs = for_week(con, mon, wdays)
        for h in hs:
            p = per.setdefault(h["id"], {"id": h["id"], "label": h["label"], "per_week": h["per_week"],
                                         "hit": 0, "of": 0, "unit": "days" if h["per_week"] == 7 else "weeks"})
            p["label"], p["per_week"] = h["label"], h["per_week"]   # latest wins
            in_range = [d for d, v in h["days"].items()
                        if start.isoformat() <= d <= end.isoformat() and d >= h["created"] and not future[d]]
            if p["unit"] == "days":
                known = [d for d in in_range if h["days"][d] is not None]
                p["hit"] += sum(1 for d in known if h["days"][d]); p["of"] += len(known)
            elif in_range and (mon + dt.timedelta(6)).isoformat() <= end.isoformat() or h["hit"]:
                p["of"] += 1; p["hit"] += h["hit"]        # whole weeks, or this week once hit
        for i in range(7):
            d = (mon + dt.timedelta(i)).isoformat()
            if not (start.isoformat() <= d <= end.isoformat()): continue
            items = [{"id": h["id"], "v": h["days"][d], "daily": h["per_week"] == 7,
                      "week_done": h["done"], "week_target": h["target"]}
                     for h in hs if d >= h["created"]]
            days.append({"date": d, "future": future[d], "items": items})
        mon += dt.timedelta(7)
    order = [h for h in list_all(con, end) if h["id"] in per]
    return {"days": days, "habits": [per[h["id"]] for h in order]}


def _slug(con, label):
    base = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:30] or "habit"
    hid, n = base, 2
    while con.execute("select 1 from habits where id=?", (hid,)).fetchone():
        hid, n = f"{base}_{n}", n + 1
    return hid


def create(con, label, per_week, today):
    hid = _slug(con, label)
    pos = con.execute("select coalesce(max(position), -1) + 1 from habits").fetchone()[0]
    con.execute("insert into habits values (?,?,'manual',?,?,null)", (hid, label, pos, today.isoformat()))
    con.execute("insert into habit_targets values (?,?,?)", (hid, monday_of(today).isoformat(), per_week))
    con.commit()
    return hid


def update(con, hid, today, label=None, per_week=None, archived=None):
    """Rename, change the target (from this week on), archive or restore."""
    if not con.execute("select 1 from habits where id=?", (hid,)).fetchone():
        raise KeyError(hid)
    mon = monday_of(today).isoformat()
    if label is not None:
        con.execute("update habits set label=? where id=?", (label, hid))
    if per_week is not None:
        con.execute("insert into habit_targets values (?,?,?) on conflict(habit, week_start) "
                    "do update set per_week=excluded.per_week", (hid, mon, per_week))
    if archived is not None:   # archived habits disappear from this week on; ticks are kept
        con.execute("update habits set archived=? where id=?", (mon if archived else None, hid))
    con.commit()


def reorder(con, ids):
    for i, hid in enumerate(ids):
        con.execute("update habits set position=? where id=?", (i, hid))
    con.commit()


def set_tick(con, date, hid, done):
    row = con.execute("select kind, created, archived from habits where id=?", (hid,)).fetchone()
    if not row:
        raise KeyError(hid)
    kind, created, archived = row
    if kind != "manual":
        raise ValueError(f"{hid!r} is filled in from phone data and can't be ticked")
    if date < created:
        raise ValueError(f"{hid!r} was added on {created}")
    con.execute("insert into habit_log values (?,?,?,?) on conflict(date, habit) do update "
                "set done=excluded.done, updated_at=excluded.updated_at", (date, hid, int(done), time.time()))
    con.commit()
