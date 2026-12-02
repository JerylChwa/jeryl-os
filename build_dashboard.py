"""Build dashboard.html from screentime.db + goals.json. Usage: python3 build_dashboard.py"""
import json, os, sqlite3, datetime as dt
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("SCREENTIME_DB", os.path.join(HERE, "screentime.db"))
TZ = 8 * 3600  # Asia/Singapore
LATE_HOURS = {23, 0, 1, 2, 3}

IGNORE = {"com.apple.ClockAngel", "com.apple.SleepLockScreen", "com.apple.springboard",
          "com.apple.InCallService", "com.apple.CarPlayApp", "com.apple.PosterBoard"}
def load_apps():
    """bundle id -> (name, category). apps.json is personal (git-ignored); falls back to the example."""
    for fn in ("apps.json", "apps.example.json"):
        p = os.path.join(HERE, fn)
        if os.path.exists(p):
            return {k: tuple(v) for k, v in json.load(open(p)).items()}
    return {}

APPS = load_apps()

def name_cat(b):
    if b in APPS: return APPS[b]
    return (b.split(".")[-1], "Other")

def pick_device(con):
    row = con.execute("""select e.device from events e left join devices d on d.device=e.device
                         where coalesce(d.platform,2)=2 group by e.device order by max(e.ts) desc, count(*) desc limit 1""").fetchone()
    return row[0]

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

def main():
    con = sqlite3.connect(DB)
    dev = pick_device(con)
    goals = json.load(open(os.path.join(HERE, "goals.json")))["goals"]
    sessions = con.execute("select bundle,start,end from sessions where device=? order by start", (dev,)).fetchall()

    day_total = defaultdict(float); day_late = defaultdict(float)
    day_cat = defaultdict(lambda: defaultdict(float)); day_app = defaultdict(lambda: defaultdict(float))
    day_pickups = defaultdict(int)
    heat = defaultdict(float)  # (weekday, hour) -> secs
    for b, s, e in sessions:
        if b in IGNORE: continue
        name, cat = name_cat(b)
        day_pickups[dt.datetime.utcfromtimestamp(s + TZ).date().isoformat()] += 1
        for local, secs in split_by_hour(s, e):
            d = local.date().isoformat()
            day_total[d] += secs; day_cat[d][cat] += secs; day_app[d][name] += secs
            if local.hour in LATE_HOURS: day_late[d] += secs
            heat[(local.weekday(), local.hour)] += secs

    days = sorted(day_total)
    first, last = dt.date.fromisoformat(days[0]), dt.date.fromisoformat(days[-1])
    all_days = [(first + dt.timedelta(i)).isoformat() for i in range((last - first).days + 1)]
    # drop partial first/last days from averages
    full_days = all_days[1:-1] if len(all_days) > 2 else all_days

    def metric(d, m):
        if m == "total_min": return day_total[d] / 60
        if m == "late_min": return day_late[d] / 60
        if m.startswith("cat:"): return day_cat[d][m[4:]] / 60
        return 0

    partial = {all_days[0], all_days[-1]} if len(all_days) > 2 else set()
    daily = [{"date": d, "total": round(day_total[d]/60), "late": round(day_late[d]/60),
              "pickups": day_pickups[d], "partial": d in partial,
              "cats": {c: round(v/60) for c, v in day_cat[d].items()}} for d in all_days]

    def top_apps(ds):
        agg = defaultdict(float)
        for d in ds:
            for a, v in day_app[d].items(): agg[a] += v
        n = max(len(ds), 1)
        cats = {}
        for b, (nm, c) in APPS.items(): cats[nm] = c
        return [{"name": a, "cat": cats.get(a, "Other"), "min": round(v/60/n)}
                for a, v in sorted(agg.items(), key=lambda x: -x[1])[:10]]

    last7 = full_days[-7:]; prev7 = full_days[-14:-7]
    nweeks = max(len(full_days) / 7, 1)
    heatmap = [[round(heat[(w, h)]/60/nweeks) for h in range(24)] for w in range(7)]

    months = defaultdict(list)
    for d in full_days: months[d[:7]].append(d)
    monthly = []
    for m, ds in sorted(months.items()):
        n = len(ds)
        ta = top_apps(ds)
        monthly.append({"month": m, "days": n,
                        "avg_total": round(sum(day_total[d] for d in ds)/60/n),
                        "avg_late": round(sum(day_late[d] for d in ds)/60/n),
                        "avg_pickups": round(sum(day_pickups[d] for d in ds)/n),
                        "top_app": ta[0]["name"] if ta else "-"})

    goal_out = []
    for g in goals:
        hist = [{"date": d, "value": round(metric(d, g["metric"])), "ok": metric(d, g["metric"]) <= g["max"]} for d in full_days]
        streak = 0
        for h in reversed(hist):
            if not h["ok"]: break
            streak += 1
        goal_out.append({**g, "history": hist[-28:], "streak": streak,
                         "hit_rate_7": round(100*sum(h["ok"] for h in hist[-7:])/max(len(hist[-7:]),1))})

    local = lambda t: dt.datetime.utcfromtimestamp(t + TZ).strftime("%Y-%m-%d %H:%M")
    data_through = max(e for _, _, e in sessions)
    data = {"generated": local(dt.datetime.now(dt.timezone.utc).timestamp()),
            "data_through": local(data_through),
            "range": [all_days[0], all_days[-1]], "daily": daily,
            "avg7": round(sum(day_total[d] for d in last7)/60/max(len(last7),1)),
            "avg_prev7": round(sum(day_total[d] for d in prev7)/60/max(len(prev7),1)),
            "late7": round(sum(day_late[d] for d in last7)/60/max(len(last7),1)),
            "late_prev7": round(sum(day_late[d] for d in prev7)/60/max(len(prev7),1)),
            "pickups7": round(sum(day_pickups[d] for d in last7)/max(len(last7),1)),
            "pickups_prev7": round(sum(day_pickups[d] for d in prev7)/max(len(prev7),1)),
            "apps7": top_apps(last7), "apps_all": top_apps(full_days),
            "heatmap": heatmap, "monthly": monthly, "goals": goal_out}

    tpl = open(os.path.join(HERE, "dashboard_template.html")).read()
    out = tpl.replace("/*__DATA__*/null", json.dumps(data))
    open(os.path.join(HERE, "dashboard.html"), "w").write(out)
    print("wrote dashboard.html:", data["range"], "avg7", data["avg7"], "min/day")

if __name__ == "__main__":
    main()
