"""Parse Apple Biome App.InFocus SEGB (v2) files into SQLite.

SEGB v2 layout (reverse-engineered):
  header (32B): b"SEGB", u32 entry_count, f64 created, ...
  data region starts at 0x20; each record = u32 crc, u32 ?, protobuf payload, padded to 4B
  trailer at end of file: entry_count x 16B, listed backwards from EOF:
      u32 end_offset (relative to 0x20), u32 state (1 = written), f64 timestamp
Ingest is incremental: events are kept forever (unique on device, ts, bundle, is_start);
unchanged files are skipped; sessions are rebuilt from the full event history.

Protobuf fields seen: 1=transition reason, 3=is_start(1)/end(0),
  4=timestamp (f64, Mac absolute time), 6=bundle id, 9=version, 10=build
"""
import os
import sqlite3
import struct
import time

from config import DB, RAW

MAC_EPOCH = 978307200       # 2001-01-01 (Apple's epoch) in Unix time
MAX_SESSION = 4 * 3600      # longer "sessions" are missing events, not real use


def varint(b, i):
    """Read a protobuf varint at b[i]: (value, index after it)."""
    shift = val = 0
    while True:
        x = b[i]; i += 1
        val |= (x & 0x7F) << shift
        if not x & 0x80: return val, i
        shift += 7


def parse_pb(b):
    """A protobuf message -> {field number: value}. Enough for these records only."""
    out, i = {}, 0
    while i < len(b):
        tag = b[i]
        if tag == 0: break
        key, i = varint(b, i)
        f, wt = key >> 3, key & 7
        if wt == 0: v, i = varint(b, i)
        elif wt == 1: v = struct.unpack_from("<d", b, i)[0]; i += 8
        elif wt == 5: v = struct.unpack_from("<f", b, i)[0]; i += 4
        elif wt == 2:
            n, i = varint(b, i); v = b[i:i+n]; i += n
        else: break
        out[f] = v
    return out


def parse_file(path):
    """Yield the events in one SEGB file."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"SEGB": return
    count = struct.unpack_from("<I", data, 4)[0]
    trailer = [struct.unpack_from("<IId", data, len(data) - 16*(k+1)) for k in range(count)]
    start = 0
    for end, state, _ in trailer:
        rec = data[0x20+start : 0x20+end]
        start = (end + 3) & ~3
        if state != 1 or len(rec) < 9: continue
        try: pb = parse_pb(rec[8:])
        except Exception: continue
        if 6 not in pb or 4 not in pb: continue
        yield dict(ts=pb[4] + MAC_EPOCH, bundle=pb[6].decode(errors="replace"),
                   is_start=int(pb.get(3, 0)),
                   reason=pb[1].decode(errors="replace") if 1 in pb else None)


SCHEMA = """
create table if not exists devices(device text primary key, os_build text, platform int);
create table if not exists events(device text, ts real, bundle text, is_start int, reason text);
create table if not exists files(path text primary key, size int, mtime real, n_events int, parsed_at real);
create table if not exists ingest_runs(run_at real, files_seen int, files_parsed int, new_events int);
"""


def migrate(con):
    con.executescript(SCHEMA)
    # v0.1 databases had no uniqueness: dedupe once, then enforce it
    if not con.execute("select 1 from sqlite_master where name='events_uniq'").fetchone():
        con.execute("""delete from events where rowid not in (
                         select min(rowid) from events group by device, ts, bundle, is_start)""")
        con.execute("create unique index events_uniq on events(device, ts, bundle, is_start)")
    con.execute("create index if not exists events_dev_ts on events(device, ts)")


def build_sessions(con):
    """Derived table: rebuilt from the full event history every run."""
    con.execute("drop table if exists sessions")
    con.execute("create table sessions(device text, bundle text, start real, end real, secs real)")
    for (dev,) in con.execute("select distinct device from events").fetchall():
        # ends (is_start=0) before starts at the same ts: app A closes, then app B opens.
        # ~4k ties per month; getting this wrong drops ~30% of sessions.
        open_, sess = {}, []
        for ts, b, st in con.execute("select ts,bundle,is_start from events where device=? order by ts, is_start", (dev,)):
            if st:
                open_ = {b: ts}  # only one app in focus at a time on a phone
            elif b in open_:
                s = open_.pop(b)
                if 0 < ts - s < MAX_SESSION: sess.append((dev, b, s, ts, ts - s))
        con.executemany("insert into sessions values(?,?,?,?,?)", sess)


def main():
    con = sqlite3.connect(DB)
    migrate(con)

    sdb = os.path.join(RAW, "sync.db")
    if os.path.exists(sdb):
        peers_db = sqlite3.connect(f"file:{sdb}?mode=ro", uri=True)       # Apple's file: read only
        peers = peers_db.execute("select device_identifier, model, platform from DevicePeer").fetchall()
        peers_db.close()
        con.executemany("insert or replace into devices values(?,?,?)", peers)

    known = {p: (s, m) for p, s, m in con.execute("select path, size, mtime from files")}
    rdir = os.path.join(RAW, "remote")
    seen = parsed = new = 0
    for dev in sorted(os.listdir(rdir)):
        for fn in sorted(os.listdir(os.path.join(rdir, dev))):
            p = os.path.join(rdir, dev, fn)
            if not os.path.isfile(p): continue
            seen += 1
            rel = f"{dev}/{fn}"
            st = os.stat(p)
            if known.get(rel) == (st.st_size, st.st_mtime): continue  # unchanged since last run
            rows = [(dev, e["ts"], e["bundle"], e["is_start"], e["reason"]) for e in parse_file(p)]
            before = con.total_changes
            con.executemany("insert or ignore into events values(?,?,?,?,?)", rows)
            added = con.total_changes - before
            con.execute("insert or replace into files values(?,?,?,?,?)",
                        (rel, st.st_size, st.st_mtime, len(rows), time.time()))
            parsed += 1; new += added

    build_sessions(con)
    con.execute("insert into ingest_runs values(?,?,?,?)", (time.time(), seen, parsed, new))
    con.commit()
    tot, lo, hi = con.execute("select count(*), min(ts), max(ts) from events").fetchone()
    fmt = lambda t: time.strftime("%Y-%m-%d", time.localtime(t)) if t else "-"
    print(f"files: {seen} seen, {parsed} parsed | new events: {new} | "
          f"total events: {tot} ({fmt(lo)} -> {fmt(hi)}) | "
          f"sessions: {con.execute('select count(*) from sessions').fetchone()[0]}")


if __name__ == "__main__":
    main()
