"""Phone-use numbers for the pages, worked out from the sessions table.

  load_usage(con)               phone use per day, for the whole history (the base for the rest)
  week(con, monday, usage)      the phone rows of the week board: doom scrolling and sleep per day
  summary(con, start, end)      the phone details page, for a date range

Nights (phone down, picked up) are worked out in nights.py. Everything is
recomputed per request: it takes milliseconds at this data size.
"""
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass, field

import config
import localtime
import nights

LATE_HOURS = {23, 0, 1, 2, 3}     # "after 11pm" means 23:00-04:00
DEFAULT_DAYS = 28                 # the details page's range when none is given


def _per_day(make=float):
    return field(default_factory=lambda: defaultdict(make))


def _per_day_and_key():
    return field(default_factory=lambda: defaultdict(lambda: defaultdict(float)))


@dataclass
class Usage:
    """Phone use per local day ("YYYY-MM-DD"), in seconds."""
    device: str | None                # Biome's id for the iPhone
    apps: dict                        # from apps.json
    doom_apps: set
    through: float = 0                # Unix time the data runs up to
    total: dict = _per_day()
    late: dict = _per_day()           # 23:00-04:00
    doom: dict = _per_day()
    switches: dict = _per_day(int)    # app switches: sessions started that day
    doom_by_hour: dict = _per_day_and_key()    # day -> hour -> seconds
    by_category: dict = _per_day_and_key()     # day -> category -> seconds
    by_app: dict = _per_day_and_key()          # day -> app name -> seconds


def load_usage(con) -> Usage:
    usage = Usage(device=main_device(con), apps=config.apps(), doom_apps=config.doom_apps())
    rows = con.execute("select bundle, start, end from sessions where device=? order by start", (usage.device,))
    for bundle, start, end in rows:
        if bundle in config.IGNORED_APPS:
            continue
        name, category = config.app_name(usage.apps, bundle)
        is_doom = bundle in usage.doom_apps
        usage.switches[localtime.date_of(start).isoformat()] += 1
        usage.through = max(usage.through, end)
        for when, secs in _split_by_hour(start, end):
            day = when.date().isoformat()
            usage.total[day] += secs
            usage.by_category[day][category] += secs
            usage.by_app[day][name] += secs
            if when.hour in LATE_HOURS:
                usage.late[day] += secs
            if is_doom:
                usage.doom[day] += secs
                usage.doom_by_hour[day][when.hour] += secs
    return usage


def main_device(con) -> str | None:
    """The iPhone (platform 2 in Biome's device list; devices it doesn't list are
    taken to be phones). With several, the one with the latest data."""
    row = con.execute("""select e.device from events e left join devices d on d.device = e.device
                         where coalesce(d.platform, 2) = 2
                         group by e.device order by max(e.ts) desc, count(*) desc limit 1""").fetchone()
    return row[0] if row else None


def _split_by_hour(start: float, end: float):
    """Cut [start, end) at each local hour: yields (local time the piece starts, seconds)."""
    t = start
    while t < end:
        when = localtime.local(t)
        next_hour = localtime.to_ts(when.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1))
        piece = min(end, next_hour) - t
        yield when, piece
        t += piece


def week(con, monday: dt.date, usage: Usage | None = None) -> dict:
    """Doom scrolling and sleep for the 7 days from `monday`. Pass `usage` to reuse
    it across many weeks (the progress view does)."""
    usage = usage or load_usage(con)
    by = config.slept_early_by()
    today = localtime.today()
    first = min(usage.total, default=None)                     # first day with data
    last = localtime.date_of(usage.through) if usage.through else None
    days = []
    for i in range(7):
        day = monday + dt.timedelta(days=i)
        iso = day.isoformat()
        has_data = first is not None and first <= iso and day <= last
        night = nights.night(con, usage, day) if has_data else None
        days.append({
            "date": iso,
            "future": day > today,
            "partial": has_data and (iso == first or day == last),   # data starts or ends mid-day
            "doom_min": round(usage.doom[iso] / 60) if has_data else None,
            # this day's night, 23:00-04:00; unknown until the data reaches 23:00
            "doom_late_min": night["doom_late_min"] if night and night["data_end"] >= nights.LATE[0] else None,
            "put_down": night["put_down"]["t"] if night and night["put_down"] else None,
            "slept_early": nights.slept_early(night, by) if night else None,
        })
    return {"start": monday.isoformat(), "today": today.isoformat(),
            "data_through": localtime.stamp(usage.through) if usage.through else None,
            "slept_early_by": by, "days": days}


def summary(con, start: str | None = None, end: str | None = None) -> dict:
    """The phone details page for [start, end] (ISO dates, inclusive), compared with
    the same number of days before it. Defaults to the last 28 full days.

    The first and last days of the data are partial (they start or end mid-day):
    they're drawn in the chart but left out of every average.
    """
    usage = load_usage(con)
    if not usage.total:
        return {"empty": True}

    all_days = _days_between(min(usage.total), max(usage.total))
    partial = {all_days[0], all_days[-1]} if len(all_days) > 2 else set()
    full_days = [d for d in all_days if d not in partial]
    last_full = full_days[-1] if full_days else all_days[-1]

    end = min(end or last_full, all_days[-1])
    start = max(start or _shift(end, -(DEFAULT_DAYS - 1)), all_days[0])
    start = min(start, end)
    chosen = [d for d in full_days if start <= d <= end]
    before = [d for d in full_days if _shift(start, -(len(chosen) or 1)) <= d < start]
    # the chart also shows the partial last day when the range runs up to it
    chart_end = all_days[-1] if end >= last_full else end

    def avg(values: dict, days: list, unit=60):
        return round(sum(values[d] for d in days) / unit / len(days)) if days else None

    by_month = defaultdict(list)
    for d in full_days:
        by_month[d[:7]].append(d)

    return {
        "data_through": localtime.stamp(usage.through),
        "available": [all_days[0], all_days[-1]],
        "last_full": last_full,
        "range": [start, end],
        "days": len(chosen),
        "daily": [{"date": d, "total": round(usage.total[d] / 60), "late": round(usage.late[d] / 60),
                   "pickups": usage.switches[d], "partial": d in partial,
                   "cats": {c: round(v / 60) for c, v in usage.by_category[d].items()}}
                  for d in all_days if start <= d <= chart_end],
        "avg": avg(usage.total, chosen), "avg_prev": avg(usage.total, before),
        "doom": avg(usage.doom, chosen), "doom_prev": avg(usage.doom, before),
        "late": avg(usage.late, chosen), "late_prev": avg(usage.late, before),
        "pickups": avg(usage.switches, chosen, unit=1),
        "apps": _top_apps(usage, chosen),
        "heatmap": _doom_heatmap(usage, chosen),
        "monthly": [{"month": m, "days": len(ds), "avg_total": avg(usage.total, ds),
                     "avg_late": avg(usage.late, ds), "avg_pickups": avg(usage.switches, ds, unit=1),
                     "top_app": (_top_apps(usage, ds, 1) or [{"name": "-"}])[0]["name"]}
                    for m, ds in sorted(by_month.items())],
    }


def _top_apps(usage: Usage, days: list, n=10) -> list:
    """The n apps with the most time, as average minutes a day."""
    seconds = defaultdict(float)
    for d in days:
        for name, v in usage.by_app[d].items():
            seconds[name] += v
    category = {name: cat for name, cat in usage.apps.values()}
    top = sorted(seconds.items(), key=lambda kv: -kv[1])[:n]
    return [{"name": name, "cat": category.get(name, "Other"), "min": round(v / 60 / max(len(days), 1))}
            for name, v in top]


def _doom_heatmap(usage: Usage, days: list) -> list:
    """[weekday Mon-Sun][hour 0-23]: average minutes of doom scrolling a week."""
    grid = [[0.0] * 24 for _ in range(7)]
    for d in days:
        weekday = dt.date.fromisoformat(d).weekday()
        for hour, v in usage.doom_by_hour[d].items():
            grid[weekday][hour] += v
    weeks = max(len(days) / 7, 1)
    return [[round(v / 60 / weeks) for v in row] for row in grid]


def _shift(iso: str, days: int) -> str:
    return (dt.date.fromisoformat(iso) + dt.timedelta(days=days)).isoformat()


def _days_between(first: str, last: str) -> list[str]:
    a, b = dt.date.fromisoformat(first), dt.date.fromisoformat(last)
    return [(a + dt.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]
