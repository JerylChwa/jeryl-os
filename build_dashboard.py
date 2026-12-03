"""Dashboard numbers from screentime.db + goals.json.

compute(con, start, end) returns everything the page shows, for any date range;
server.py serves it as JSON. Run directly to bake a static dashboard.html instead:
    python3 build_dashboard.py
"""
import json, os, sqlite3, datetime as dt
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("SCREENTIME_DB", os.path.join(HERE, "screentime.db"))
TZ = 8 * 3600  # Asia/Singapore
LATE_HOURS = {23, 0, 1, 2, 3}
DEFAULT_DAYS = 28

IGNORE = {"com.apple.ClockAngel", "com.apple.SleepLockScreen", "com.apple.springboard",
          "com.apple.InCallService", "com.apple.CarPlayApp", "com.apple.PosterBoard"}


def _apps_file():
    """apps.json is personal (git-ignored); falls back to the example."""
    for fn in ("apps.json", "apps.example.json"):
        p = os.path.join(HERE, fn)
        if os.path.exists(p):
            return json.load(open(p))
    return {}


def load_apps():
    """bundle id -> (name, category). Keys starting with "_" are settings, not apps."""
    return {k: tuple(v) for k, v in _apps_file().items() if not k.startswith("_")}


def load_doom():
    """Bundle IDs that count as doom scrolling ("_doom" in apps.json)."""
    return set(_apps_file().get("_doom", []))


def load_habit_config():
    return json.load(open(os.path.join(HERE, "habits.json")))


def name_cat(apps, b):
    if b in apps: return apps[b]
    return (b.split(".")[-1], "Other")


def pick_device(con):
    row = con.execute("""select e.device from events e left join devices d on d.device=e.device
                         where coalesce(d.platform,2)=2 group by e.device order by max(e.ts) desc, count(*) desc limit 1""").fetchone()
    return row[0]


def local_str(t):
    return dt.datetime.utcfromtimestamp(t + TZ).strftime("%Y-%m-%d %H:%M")


def split_by_hour(start, end):
    """Yield (local_datetime_of_hour_start, seconds) chunks."""
    t = start
    while t < end:
        local = dt.datetime.utcfromtimestamp(t + TZ)
        nxt_local = local.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1)
        nxt = (nxt_local - dt.datetime(1970, 1, 1)).total_seconds() - TZ
        chunk = min(end, nxt) - t
        yield local, chunk
        t += chunk


def day_stats(con, apps):
    """Per-day totals for the whole history. Cheap enough to recompute per request."""
    dev = pick_device(con)
    sessions = con.execute("select bundle,start,end from sessions where device=? order by start", (dev,)).fetchall()
    doom = load_doom()
    s = {"total": defaultdict(float), "late": defaultdict(float), "pickups": defaultdict(int),
         "doom": defaultdict(float), "doom_late": defaultdict(float),
         "doom_hour": defaultdict(lambda: defaultdict(float)),
         "cat": defaultdict(lambda: defaultdict(float)), "app": defaultdict(lambda: defaultdict(float)),
         "hour": defaultdict(lambda: defaultdict(float)), "data_through": 0}
    for b, st, en in sessions:
        if b in IGNORE: continue
        name, cat = name_cat(apps, b)
        s["pickups"][dt.datetime.utcfromtimestamp(st + TZ).date().isoformat()] += 1
        s["data_through"] = max(s["data_through"], en)
        for local, secs in split_by_hour(st, en):
            d = local.date().isoformat()
            s["total"][d] += secs; s["cat"][d][cat] += secs; s["app"][d][name] += secs
            s["hour"][d][local.hour] += secs
            if local.hour in LATE_HOURS: s["late"][d] += secs
            if b in doom:
                s["doom"][d] += secs; s["doom_hour"][d][local.hour] += secs
                if local.hour in LATE_HOURS: s["doom_late"][d] += secs
    return s


MERGE_GAP = 10      # minutes: sessions closer than this count as one stretch of use
SLEEP_GAP = 180     # minutes: a break this long, starting 21:00-06:00, is "phone down"


def clock(mins):
    """Minutes since 12:00 -> "H:MM" on a 24h clock."""
    t = (12 * 60 + int(round(mins))) % 1440
    return f"{t // 60}:{t % 60:02d}"


def night(con, apps, day, data_through, dev=None):
    """The night of `day`, as a 24h window from 12:00 on `day` to 12:00 the next day.

    Minutes are offsets from the window start (12:00), for drawing on a 24h dial.
    Sessions are merged into blocks of continuous use (gaps <= MERGE_GAP).
    "Put down" is the start of the longest break of SLEEP_GAP+ minutes that
    begins between 21:00 and 06:00; "picked up" is when that break ends.
    """
    w0 = (dt.datetime.combine(day, dt.time(12)) - dt.datetime(1970, 1, 1)).total_seconds() - TZ
    w1 = w0 + 86400
    dev = dev or pick_device(con)
    rows = con.execute("select bundle,start,end from sessions where device=? and end>? and start<? order by start",
                       (dev, w0, w1)).fetchall()
    m = lambda t: (t - w0) / 60
    LATE = (11 * 60, 16 * 60)  # 23:00-04:00
    doom, doom_late, late_min = load_doom(), 0.0, 0.0
    blocks = []
    for b, st, en in rows:
        if b in IGNORE: continue
        a, z = m(max(st, w0)), m(min(en, w1))
        overlap = max(0, min(z, LATE[1]) - max(a, LATE[0]))  # totals use real sessions, not merged blocks
        late_min += overlap
        if b in doom: doom_late += overlap
        if blocks and a - blocks[-1]["e"] <= MERGE_GAP:
            blk = blocks[-1]; blk["e"] = max(blk["e"], z)
        else:
            blk = {"s": a, "e": z, "apps": defaultdict(float)}; blocks.append(blk)
        blk["apps"][name_cat(apps, b)[0]] += z - a

    complete = data_through >= w1
    end_m = m(min(data_through, w1))

    gaps = [(blocks[i]["e"], blocks[i + 1]["s"]) for i in range(len(blocks) - 1)]
    if blocks: gaps.append((blocks[-1]["e"], end_m))
    sleep = [g for g in gaps if 9 * 60 <= g[0] <= 18 * 60 and g[1] - g[0] >= SLEEP_GAP]
    sleep = max(sleep, key=lambda g: g[1] - g[0], default=None)
    put_down = sleep[0] if sleep else None
    picked_up = sleep[1] if sleep and sleep[1] < end_m else None

    night_blocks = [b for b in blocks if b["e"] > 9 * 60 and b["s"] < 20 * 60]
    longest = max(night_blocks, key=lambda b: b["e"] - b["s"], default=None)
    return {
        "date": day.isoformat(), "complete": complete, "data_end": round(end_m, 1), "has_data": bool(blocks),
        "blocks": [{"s": round(b["s"], 1), "e": round(b["e"], 1),
                    "app": max(b["apps"].items(), key=lambda kv: kv[1])[0]} for b in blocks],
        "late_min": round(late_min), "doom_late_min": round(doom_late),
        "put_down": None if put_down is None else {"m": round(put_down, 1), "t": clock(put_down)},
        "picked_up": None if picked_up is None else {"m": round(picked_up, 1), "t": clock(picked_up)},
        "longest": None if longest is None else {
            "s": clock(longest["s"]), "e": clock(longest["e"]), "min": round(longest["e"] - longest["s"]),
            "app": max(longest["apps"].items(), key=lambda kv: kv[1])[0]},
    }


def last_night_day(data_through):
    """The evening before the latest morning in the data: yesterday if data runs past 08:00."""
    local = dt.datetime.utcfromtimestamp(data_through + TZ)
    return local.date() - dt.timedelta(days=1 if local.hour >= 8 else 2)


def slept_early(n, by="00:00"):
    """True/False if the night's data says so, None if it can't tell (no or incomplete data)."""
    if not n["has_data"]: return None
    h, mi = map(int, by.split(":"))
    limit = ((h * 60 + mi) - 12 * 60) % 1440      # as minutes since 12:00
    if n["put_down"]: return n["put_down"]["m"] <= limit
    return False if n["complete"] else None


def week(con, monday):
    """One row of numbers per day for the 7 days from `monday`: doom scrolling and sleep."""
    apps, cfg = load_apps(), load_habit_config()
    s = day_stats(con, apps)
    dev = pick_device(con)
    today = dt.datetime.utcfromtimestamp(dt.datetime.now(dt.timezone.utc).timestamp() + TZ).date()
    first = min(s["total"]) if s["total"] else None
    through = dt.datetime.utcfromtimestamp(s["data_through"] + TZ).date() if s["data_through"] else None
    days = []
    for i in range(7):
        d = monday + dt.timedelta(i); iso = d.isoformat()
        covered = first is not None and first <= iso and d <= through
        n = night(con, apps, d, s["data_through"], dev) if covered else None
        days.append({
            "date": iso, "future": d > today, "has_data": covered,
            "partial": covered and (iso == first or d == through),
            "doom_min": round(s["doom"][iso] / 60) if covered else None,
            # the night of this day, 23:00-04:00; unknown until data reaches 23:00
            "doom_late_min": n["doom_late_min"] if n and n["data_end"] >= 11 * 60 else None,
            "total_min": round(s["total"][iso] / 60) if covered else None,
            "put_down": n["put_down"]["t"] if n and n["put_down"] else None,
            "slept_early": slept_early(n, cfg.get("slept_early_by", "00:00")) if n else None,
        })
    return {"start": monday.isoformat(), "today": today.isoformat(),
            "data_through": local_str(s["data_through"]) if s["data_through"] else None,
            "slept_early_by": cfg.get("slept_early_by", "00:00"), "days": days}


def compute(con, start=None, end=None):
    """Everything the dashboard shows for [start, end] (ISO dates, inclusive).

    Defaults to the last 28 full days. The first and last days of the data are
    partial (data starts/ends mid-day): they're shown in the chart but left out
    of every average, goal and comparison.
    """
    apps = load_apps()
    goals = json.load(open(os.path.join(HERE, "goals.json")))["goals"]
    s = day_stats(con, apps)
    if not s["total"]:
        return {"empty": True}

    days = sorted(s["total"])
    first, last = dt.date.fromisoformat(days[0]), dt.date.fromisoformat(days[-1])
    all_days = [(first + dt.timedelta(i)).isoformat() for i in range((last - first).days + 1)]
    partial = {all_days[0], all_days[-1]} if len(all_days) > 2 else set()
    full_days = [d for d in all_days if d not in partial]
    last_full = full_days[-1] if full_days else all_days[-1]

    end = min(end or last_full, all_days[-1])
    start = start or (dt.date.fromisoformat(end) - dt.timedelta(DEFAULT_DAYS - 1)).isoformat()
    start = max(start, all_days[0])
    if start > end: start = end
    sel = [d for d in full_days if start <= d <= end]
    # chart shows the range, plus the partial last day if the range runs up to it
    chart_end = all_days[-1] if end >= last_full else end
    chart = [d for d in all_days if start <= d <= chart_end]
    n = len(sel)
    prev_start = (dt.date.fromisoformat(start) - dt.timedelta(n or 1)).isoformat()
    prev = [d for d in full_days if prev_start <= d < start]

    def avg(key, ds, scale=60):
        return round(sum(s[key][d] for d in ds) / scale / len(ds)) if ds else None

    def metric(d, m):
        if m == "total_min": return s["total"][d] / 60
        if m == "late_min": return s["late"][d] / 60
        if m.startswith("cat:"): return s["cat"][d][m[4:]] / 60
        return 0

    def top_apps(ds, k=10):
        agg = defaultdict(float)
        for d in ds:
            for a, v in s["app"][d].items(): agg[a] += v
        cats = {nm: c for nm, c in apps.values()}
        return [{"name": a, "cat": cats.get(a, "Other"), "min": round(v / 60 / max(len(ds), 1))}
                for a, v in sorted(agg.items(), key=lambda x: -x[1])[:k]]

    heat = [[0.0] * 24 for _ in range(7)]      # doom scrolling only
    for d in sel:
        w = dt.date.fromisoformat(d).weekday()
        for h, v in s["doom_hour"][d].items(): heat[w][h] += v
    weeks = max(n / 7, 1)
    heatmap = [[round(v / 60 / weeks) for v in row] for row in heat]

    goal_out = []
    for g in goals:
        ok = lambda d: metric(d, g["metric"]) <= g["max"]
        streak = 0
        for d in reversed([d for d in full_days if d <= end]):
            if not ok(d): break
            streak += 1
        hist = [{"date": d, "value": round(metric(d, g["metric"])), "ok": ok(d)} for d in sel]
        goal_out.append({**g, "history": hist[-56:], "streak": streak,
                         "hit_rate": round(100 * sum(h["ok"] for h in hist) / n) if n else None})

    months = defaultdict(list)
    for d in full_days: months[d[:7]].append(d)
    monthly = [{"month": m, "days": len(ds), "avg_total": avg("total", ds), "avg_late": avg("late", ds),
                "avg_pickups": avg("pickups", ds, 1), "top_app": (top_apps(ds, 1) or [{"name": "-"}])[0]["name"]}
               for m, ds in sorted(months.items())]

    return {
        "generated": local_str(dt.datetime.now(dt.timezone.utc).timestamp()),
        "data_through": local_str(s["data_through"]),
        "available": [all_days[0], all_days[-1]], "last_full": last_full,
        "range": [start, end], "days": n,
        "daily": [{"date": d, "total": round(s["total"][d] / 60), "late": round(s["late"][d] / 60),
                   "pickups": s["pickups"][d], "partial": d in partial,
                   "cats": {c: round(v / 60) for c, v in s["cat"][d].items()}} for d in chart],
        "avg": avg("total", sel), "avg_prev": avg("total", prev),
        "doom": avg("doom", sel), "doom_prev": avg("doom", prev),
        "late": avg("late", sel), "late_prev": avg("late", prev),
        "pickups": avg("pickups", sel, 1), "pickups_prev": avg("pickups", prev, 1),
        "apps": top_apps(sel), "heatmap": heatmap, "monthly": monthly, "goals": goal_out,
        "night": night(con, apps, last_night_day(s["data_through"]), s["data_through"]),
    }


def main():
    con = sqlite3.connect(DB)
    data = compute(con)
    tpl = open(os.path.join(HERE, "web", "details.html")).read()
    out = tpl.replace("/*__DATA__*/null", json.dumps(data))
    open(os.path.join(HERE, "dashboard.html"), "w").write(out)
    print("wrote dashboard.html:", data["range"], "avg", data["avg"], "min/day")


if __name__ == "__main__":
    main()
