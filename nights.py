"""One night of phone use: when the phone went down, when it came back up.

A night runs for 24 hours from 12:00 noon on its day. Times within a night are
minutes after that noon (720 = midnight, 960 = 4am), so the whole night is one
unbroken range to measure and draw.

  blocks     stretches of use: sessions less than MERGE_GAP minutes apart, joined up
  put down   the start of the longest break of at least SLEEP_GAP minutes that
             begins between 21:00 and 06:00
  picked up  when that break ends
"""
import datetime as dt
from collections import defaultdict

import config
import localtime

MERGE_GAP = 10                   # minutes
SLEEP_GAP = 180                  # minutes
LATE = (11 * 60, 16 * 60)        # 23:00-04:00, "after 11pm"
BREAK_STARTS = (9 * 60, 18 * 60)  # 21:00-06:00, when a "put down" break may begin
NIGHT_HOURS = (9 * 60, 20 * 60)   # 21:00-08:00, where the longest stretch is looked for


def clock(minutes: float) -> str:
    """Minutes after noon -> "H:MM" on a 24-hour clock."""
    t = (12 * 60 + int(round(minutes))) % 1440
    return f"{t // 60}:{t % 60:02d}"


def night(con, usage, day: dt.date) -> dict:
    """The night of `day`. `usage` is metrics.load_usage(): which phone, apps, and
    how far the data goes."""
    noon = localtime.to_ts(dt.datetime.combine(day, dt.time(12)))
    window_end = noon + 86400

    def minute(ts):
        return (ts - noon) / 60

    rows = con.execute("select bundle, start, end from sessions where device=? and end>? and start<? "
                       "order by start", (usage.device, noon, window_end)).fetchall()
    blocks, late_min, doom_late_min = [], 0.0, 0.0
    for bundle, start, end in rows:
        if bundle in config.IGNORED_APPS:
            continue
        a, z = minute(max(start, noon)), minute(min(end, window_end))
        late = max(0, min(z, LATE[1]) - max(a, LATE[0]))   # totals use sessions, not blocks
        late_min += late
        if bundle in usage.doom_apps:
            doom_late_min += late
        if blocks and a - blocks[-1]["e"] <= MERGE_GAP:
            block = blocks[-1]
            block["e"] = max(block["e"], z)
        else:
            block = {"s": a, "e": z, "apps": defaultdict(float)}
            blocks.append(block)
        block["apps"][config.app_name(usage.apps, bundle)[0]] += z - a

    data_end = minute(min(usage.through, window_end))
    put_down, picked_up = _sleep(blocks, data_end)
    longest = max((b for b in blocks if b["e"] > NIGHT_HOURS[0] and b["s"] < NIGHT_HOURS[1]),
                  key=lambda b: b["e"] - b["s"], default=None)
    return {
        "date": day.isoformat(),
        "complete": usage.through >= window_end,
        "data_end": round(data_end, 1),
        "has_data": bool(blocks),
        "blocks": [{"s": round(b["s"], 1), "e": round(b["e"], 1), "app": _main_app(b)} for b in blocks],
        "late_min": round(late_min),
        "doom_late_min": round(doom_late_min),
        "put_down": _moment(put_down),
        "picked_up": _moment(picked_up),
        "longest": None if longest is None else {
            "s": clock(longest["s"]), "e": clock(longest["e"]),
            "min": round(longest["e"] - longest["s"]), "app": _main_app(longest)},
    }


def _sleep(blocks: list, data_end: float) -> tuple[float | None, float | None]:
    """(put down, picked up) in minutes after noon; None where there isn't one."""
    breaks = [(a["e"], b["s"]) for a, b in zip(blocks, blocks[1:])]
    if blocks:
        breaks.append((blocks[-1]["e"], data_end))      # the break still going when data ends
    sleeps = [g for g in breaks if BREAK_STARTS[0] <= g[0] <= BREAK_STARTS[1] and g[1] - g[0] >= SLEEP_GAP]
    sleep = max(sleeps, key=lambda g: g[1] - g[0], default=None)
    if sleep is None:
        return None, None
    return sleep[0], (sleep[1] if sleep[1] < data_end else None)


def _main_app(block: dict) -> str:
    return max(block["apps"].items(), key=lambda kv: kv[1])[0]


def _moment(minutes: float | None) -> dict | None:
    return None if minutes is None else {"m": round(minutes, 1), "t": clock(minutes)}


def last_night(through: float) -> dt.date:
    """The most recent night with a morning in the data: yesterday's once data
    reaches 08:00 today, otherwise the night before."""
    now = localtime.local(through)
    return now.date() - dt.timedelta(days=1 if now.hour >= 8 else 2)


def slept_early(night: dict, by: str) -> bool | None:
    """Was the phone down by `by` ("HH:MM")? None when the data can't tell yet."""
    if not night["has_data"]:
        return None
    h, m = map(int, by.split(":"))
    limit = (h * 60 + m - 12 * 60) % 1440                # as minutes after noon
    if night["put_down"]:
        return night["put_down"]["m"] <= limit
    return False if night["complete"] else None
