"""How each habit went: per day, per week, and over a period.

  for_week(con, monday, days)          each habit's result per day this week, and
                                        progress against its target (the week board)
  history(con, start, end, days_for)    results per day and hit rates (the progress view)

A day's result is True (done), False (not done) or None (can't tell yet):
  ticked by hand   done if ticked
  phone            slept early, straight from the phone data
  other sources    done on days with evidence (e.g. a push); not done only once
                   the source has been checked on or after that day, until then None
"""
import datetime as dt
import math

import habits
import localtime


def for_week(con, monday: dt.date, days: list[dict]) -> list[dict]:
    """`days` is metrics.week()["days"] (it supplies slept_early).

    A habit added mid-week only counts the days since it was added, and its target
    shrinks to match (4 a week, added with 3 days left: 2).
    """
    mon, sun = monday.isoformat(), (monday + dt.timedelta(days=6)).isoformat()
    ticks = _ticks(con, mon, sun)
    evidence = _evidence(con, mon, sun)
    checked = {source: localtime.date_of(ts).isoformat() for source, ts in
               con.execute("select source, checked_at from source_checks where checked_at is not null")}
    shown = con.execute("select id, label, source, created from habits where created<=? "
                        "and (archived is null or archived>?) order by position", (sun, mon)).fetchall()
    out = []
    for hid, label, source, created in shown:
        per_week = habits.target(con, hid, mon)
        results, notes, self_reported = {}, {}, []
        for day in days:
            d = day["date"]
            if d < created:
                results[d] = None                      # before the habit existed
            elif source == "phone":
                results[d] = day["slept_early"]
            elif source:
                found = evidence.get(source, {}).get(d)
                if found:
                    notes[d] = found
                results[d] = True if found else (False if d <= checked.get(source, "") else None)
                if not found and d in ticks.get(hid, ()):
                    self_reported.append(d)            # ticked by hand before the source took over
            else:
                results[d] = d in ticks.get(hid, ())
        open_days = sum(1 for day in days if day["date"] >= created)
        target = min(per_week, math.ceil(per_week * open_days / 7))
        done = sum(1 for v in results.values() if v)
        out.append({"id": hid, "label": label, "source": source, "per_week": per_week,
                    "target": target, "done": done, "hit": target > 0 and done >= target,
                    "created": created, "days": results, "notes": notes, "self_reported": self_reported})
    return out


def _ticks(con, first: str, last: str) -> dict[str, set]:
    """habit -> the days it was ticked."""
    ticks = {}
    for d, hid in con.execute("select date, habit from habit_log where done=1 and date between ? and ?",
                              (first, last)):
        ticks.setdefault(hid, set()).add(d)
    return ticks


def _evidence(con, first: str, last: str) -> dict[str, dict[str, list]]:
    """source -> day -> details, e.g. {"github": {"2026-01-05": ["owner/repo (main)"]}}."""
    found = {}
    for source, d, detail in con.execute("select source, date, detail from evidence "
                                         "where date between ? and ? order by at", (first, last)):
        details = found.setdefault(source, {}).setdefault(d, [])
        if detail not in details:
            details.append(detail)
    return found


def history(con, start: dt.date, end: dt.date, days_for) -> dict:
    """Results per day from `start` to `end`, and each habit's hit rate.

    days_for(monday) returns metrics.week()["days"] for that week. A daily habit's
    rate counts days; a weekly habit's counts weeks that reached the target (the
    current week only once it has).
    """
    first, last = start.isoformat(), end.isoformat()
    days, rates = [], {}
    monday = localtime.monday_of(start)
    while monday <= end:
        week_days = days_for(monday)
        future = {d["date"]: d["future"] for d in week_days}
        week = for_week(con, monday, week_days)
        week_over = (monday + dt.timedelta(days=6)) <= end
        for h in week:
            _add_to_rate(rates, h, [d for d, v in h["days"].items()
                                    if first <= d <= last and d >= h["created"] and not future[d]], week_over)
        for d in sorted(future):
            if first <= d <= last:
                days.append({"date": d, "future": future[d], "items": [
                    {"id": h["id"], "v": h["days"][d], "daily": h["per_week"] == 7, "source": h["source"],
                     "notes": h["notes"].get(d), "self_reported": d in h["self_reported"],
                     "week_done": h["done"], "week_target": h["target"]}
                    for h in week if d >= h["created"]]})
        monday += dt.timedelta(days=7)
    order = [h["id"] for h in habits.list_all(con, end) if h["id"] in rates]
    return {"days": days, "habits": [rates[hid] for hid in order]}


def _add_to_rate(rates: dict, h: dict, counted_days: list, week_over: bool):
    rate = rates.setdefault(h["id"], {"id": h["id"], "hit": 0, "of": 0,
                                      "unit": "days" if h["per_week"] == 7 else "weeks"})
    rate["label"], rate["per_week"] = h["label"], h["per_week"]      # the latest week's wins
    if rate["unit"] == "days":
        known = [d for d in counted_days if h["days"][d] is not None]
        rate["hit"] += sum(1 for d in known if h["days"][d])
        rate["of"] += len(known)
    elif (counted_days and week_over) or h["hit"]:
        rate["of"] += 1
        rate["hit"] += h["hit"]
