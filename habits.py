"""Habits: what you track, and the edits the page can make.

Each habit has a weekly target of 1-7 times (7 means every day). A habit is either
ticked by hand, or filled in automatically from a source:
  "github"  Coding, from your pushes (github.py)
Results per day and per week are worked out in progress.py.

Tables (kept in screentime.db, so they're backed up with everything else):
  habits         id, label, source (null when ticked by hand), position, created (date),
                 archived (the Monday it was archived from, or null)
  habit_targets  (habit, week_start) -> per_week. A target applies from its week until
                 the next change, so changing one never rewrites past weeks.
  habit_log      (date, habit) -> done: hand ticks
  evidence       (source, ref) -> date, at, detail: things that happened, e.g. a push.
                 An automatic habit is done on days with evidence.
  source_checks  source -> when it was last tried and last checked, last error, state
"""
import datetime as dt
import re
import time

from localtime import monday_of

# The first time the database is created: the habits the owner chose (2026-12).
# (id, label, source, times a week)
STARTING_HABITS = [
    ("slept_early", "Slept early", None, 7),
    ("coding", "Coding / building", "github", 7),
    ("read", "Read", None, 7),
    ("leetcode", "LeetCode", None, 4),
    ("gym", "Gym", None, 4),
    ("run", "Run", None, 1),
]

SCHEMA = """
create table if not exists habits(
    id text primary key, label text not null, kind text not null default 'manual',
    position int not null, created text not null, archived text, source text);
create table if not exists habit_targets(
    habit text not null references habits(id), week_start text not null,
    per_week int not null check (per_week between 1 and 7), primary key (habit, week_start));
create table if not exists habit_log(
    date text not null, habit text not null, done int not null, updated_at real not null,
    primary key (date, habit));
create table if not exists evidence(
    source text not null, ref text not null, date text not null, at real not null,
    detail text, primary key (source, ref));
create index if not exists evidence_date on evidence(source, date);
create table if not exists source_checks(
    source text primary key, tried_at real, checked_at real, error text, state text);
"""
# (habits.kind is older than habits.source and no longer read: a habit is
# automatic exactly when it has a source. It's still written, for old copies.)


class UnknownHabit(LookupError):
    pass


class NotAllowed(ValueError):
    pass


def init(con, today: dt.date):
    """Create the tables if needed, and the starting habits in a new database."""
    con.executescript(SCHEMA)
    _add_sources_column(con)
    _phone_to_manual(con, today)
    if not con.execute("select 1 from habits").fetchone():
        created = monday_of(today).isoformat()
        for position, (hid, label, source, per_week) in enumerate(STARTING_HABITS):
            con.execute("insert into habits (id, label, kind, position, created, source) values (?,?,?,?,?,?)",
                        (hid, label, "auto" if source else "manual", position, created, source))
            con.execute("insert into habit_targets values (?,?,?)", (hid, created, per_week))
    con.commit()


def _add_sources_column(con):
    """Databases from before sources: slept early was the only automatic habit, and
    coding moves from hand ticks to GitHub pushes (old ticks stay, as self-reported)."""
    if "source" in [row[1] for row in con.execute("pragma table_info(habits)")]:
        return
    con.execute("alter table habits add column source text")
    con.execute("update habits set source='phone' where kind='auto'")
    con.execute("update habits set kind='auto', source='github' where id='coding'")


def _phone_to_manual(con, today: dt.date):
    """Databases from before 2026-12-10: slept early was read off the phone. It is
    now ticked by hand, counting from when the other habits started (it used to
    start in 2000, which would count every day since as a miss)."""
    if not con.execute("select 1 from habits where source='phone'").fetchone():
        return
    start = con.execute("select min(created) from habits where source is not 'phone'").fetchone()[0]
    start = start or today.isoformat()
    week = monday_of(dt.date.fromisoformat(start)).isoformat()
    for (hid,) in con.execute("select id from habits where source='phone'").fetchall():
        con.execute("update habits set source=null, kind='manual', created=? where id=?", (start, hid))
        # the target in force that week moves up to it; older ones go
        con.execute("insert or ignore into habit_targets values (?,?,?)", (hid, week, target(con, hid, week)))
        con.execute("delete from habit_targets where habit=? and week_start<?", (hid, week))


def target(con, hid: str, monday: str) -> int:
    """Times a week, for the week starting `monday`."""
    row = con.execute("select per_week from habit_targets where habit=? and week_start<=? "
                      "order by week_start desc limit 1", (hid, monday)).fetchone()
    return row[0] if row else 7


def list_all(con, today: dt.date) -> list[dict]:
    """Every habit, archived last, with this week's target (for the edit panel)."""
    monday = monday_of(today).isoformat()
    rows = con.execute("select id, label, source, created, archived from habits "
                       "order by archived is not null, position").fetchall()
    return [{"id": hid, "label": label, "source": source, "created": created, "archived": archived,
             "per_week": target(con, hid, monday)}
            for hid, label, source, created, archived in rows]


def create(con, label: str, per_week: int, today: dt.date) -> str:
    """Add a habit ticked by hand, counting from today. Returns its id."""
    hid = _new_id(con, label)
    position = con.execute("select coalesce(max(position), -1) + 1 from habits").fetchone()[0]
    con.execute("insert into habits (id, label, kind, position, created) values (?,?,'manual',?,?)",
                (hid, label, position, today.isoformat()))
    con.execute("insert into habit_targets values (?,?,?)", (hid, monday_of(today).isoformat(), per_week))
    con.commit()
    return hid


def _new_id(con, label: str) -> str:
    """"Morning run" -> "morning_run", or "morning_run_2" if that's taken."""
    base = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:30] or "habit"
    hid, n = base, 2
    while con.execute("select 1 from habits where id=?", (hid,)).fetchone():
        hid, n = f"{base}_{n}", n + 1
    return hid


def update(con, hid: str, today: dt.date, label=None, per_week=None, archived=None):
    """Rename; change the target from this week on; archive (hidden from this week
    on, ticks kept) or restore. Arguments left as None stay as they are."""
    _source(con, hid)                                    # raises if it doesn't exist
    monday = monday_of(today).isoformat()
    if label is not None:
        con.execute("update habits set label=? where id=?", (label, hid))
    if per_week is not None:
        con.execute("insert into habit_targets values (?,?,?) on conflict(habit, week_start) "
                    "do update set per_week=excluded.per_week", (hid, monday, per_week))
    if archived is not None:
        con.execute("update habits set archived=? where id=?", (monday if archived else None, hid))
    con.commit()


def reorder(con, ids: list[str]):
    """Set the order habits are shown in, top to bottom. Unknown ids are ignored."""
    for position, hid in enumerate(ids):
        con.execute("update habits set position=? where id=?", (position, hid))
    con.commit()


def set_tick(con, date: str, hid: str, done: bool):
    """Tick or untick a habit for a day. Only habits without a source can be ticked."""
    source = _source(con, hid)
    if source:
        raise NotAllowed(f"{hid!r} is filled in automatically (from {source}) and can't be ticked")
    created = con.execute("select created from habits where id=?", (hid,)).fetchone()[0]
    if date < created:
        raise NotAllowed(f"{hid!r} was added on {created}")
    con.execute("insert into habit_log values (?,?,?,?) on conflict(date, habit) do update "
                "set done=excluded.done, updated_at=excluded.updated_at", (date, hid, int(done), time.time()))
    con.commit()


def _source(con, hid: str) -> str | None:
    row = con.execute("select source from habits where id=?", (hid,)).fetchone()
    if not row:
        raise UnknownHabit(hid)
    return row[0]
