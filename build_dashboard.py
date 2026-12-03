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


def load_apps():
    """bundle id -> (name, category). apps.json is personal (git-ignored); falls back to the example."""
    for fn in ("apps.json", "apps.example.json"):
        p = os.path.join(HERE, fn)
        if os.path.exists(p):
            return {k: tuple(v) for k, v in json.load(open(p)).items()}
    return {}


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
    s = {"total": defaultdict(float), "late": defaultdict(float), "pickups": defaultdict(int),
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
    return s


def last_night(con, apps, data_through, goals):
    """The most recent complete night, as a 24h window from 12:00 to 12:00.

    "Last night" is the evening before the latest morning in the data: if data
    runs past 08:00 today, it's yesterday evening, otherwise the evening before.
    Minutes are offsets from the window start (12:00), for drawing on a 24h dial.
    """
    local = dt.datetime.utcfromtimestamp(data_through + TZ)
    day = local.date() - dt.timedelta(days=1 if local.hour >= 8 else 2)
    w0 = (dt.datetime.combine(day, dt.time(12)) - dt.datetime(1970, 1, 1)).total_seconds() - TZ
    w1 = w0 + 86400
    dev = pick_device(con)
    rows = con.execute("select bundle,start,end from sessions where device=? and end>? and start<? order by start",
                       (dev, w0, w1)).fetchall()
    m = lambda t: (t - w0) / 60  # minutes since 12:00
    sess = []
    for b, st, en in rows:
        if b in IGNORE: continue
        name, cat = name_cat(apps, b)
        sess.append({"s": round(m(max(st, w0)), 1), "e": round(m(min(en, w1)), 1), "app": name, "cat": cat})

    LATE = (11 * 60, 16 * 60)          # 23:00-04:00
    NIGHT = (9 * 60, 20 * 60)          # 21:00-08:00: where "put down" is looked for
    late_min = sum(max(0, min(x["e"], LATE[1]) - max(x["s"], LATE[0])) for x in sess)

    # merge sessions separated by <= 5 min into blocks of continuous use
    blocks = []
    for x in sess:
        if blocks and x["s"] - blocks[-1]["e"] <= 5:
            blk = blocks[-1]; blk["e"] = max(blk["e"], x["e"])
        else:
            blk = {"s": x["s"], "e": x["e"], "apps": defaultdict(float)}; blocks.append(blk)
        blk["apps"][x["app"]] += x["e"] - x["s"]

    def clock(mins):
        t = (12 * 60 + int(round(mins))) % 1440
        return f"{t // 60}:{t % 60:02d}"

    # put down = end of the first block (ending in the night window) followed by a gap of 3h+
    end_m = m(min(data_through, w1))
    put_down = picked_up = None
    for i, blk in enumerate(blocks):
        if not (NIGHT[0] <= blk["e"] <= NIGHT[1]): continue
        nxt = blocks[i + 1]["s"] if i + 1 < len(blocks) else None
        if (nxt if nxt is not None else end_m) - blk["e"] >= 180:
            put_down, picked_up = blk["e"], nxt
            break

    night_blocks = [b for b in blocks if b["e"] > NIGHT[0] and b["s"] < NIGHT[1]]
    longest = max(night_blocks, key=lambda b: b["e"] - b["s"], default=None)
    late_goal = next((g["max"] for g in goals if g["metric"] == "late_min"), None)
    return {
        "date": day.isoformat(), "complete": data_through >= w1, "data_end": round(end_m, 1),
        "sessions": sess, "late_min": round(late_min), "late_goal": late_goal,
        "total_min": round(sum(x["e"] - x["s"] for x in sess)),
        "put_down": None if put_down is None else {"m": put_down, "t": clock(put_down)},
        "picked_up": None if picked_up is None else {"m": picked_up, "t": clock(picked_up)},
        "longest": None if longest is None else {
            "s": clock(longest["s"]), "e": clock(longest["e"]), "min": round(longest["e"] - longest["s"]),
            "app": max(longest["apps"].items(), key=lambda kv: kv[1])[0]},
    }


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

    heat = [[0.0] * 24 for _ in range(7)]
    for d in sel:
        w = dt.date.fromisoformat(d).weekday()
        for h, v in s["hour"][d].items(): heat[w][h] += v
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
        "late": avg("late", sel), "late_prev": avg("late", prev),
        "pickups": avg("pickups", sel, 1), "pickups_prev": avg("pickups", prev, 1),
        "apps": top_apps(sel), "heatmap": heatmap, "monthly": monthly, "goals": goal_out,
        "night": last_night(con, apps, s["data_through"], goals),
    }


def main():
    con = sqlite3.connect(DB)
    data = compute(con)
    tpl = open(os.path.join(HERE, "dashboard_template.html")).read()
    out = tpl.replace("/*__DATA__*/null", json.dumps(data))
    open(os.path.join(HERE, "dashboard.html"), "w").write(out)
    print("wrote dashboard.html:", data["range"], "avg", data["avg"], "min/day")


if __name__ == "__main__":
    main()
