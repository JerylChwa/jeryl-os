"""Parse Apple Biome App.InFocus SEGB (v2) files into SQLite.

SEGB v2 layout (reverse-engineered):
  header (32B): b"SEGB", u32 entry_count, f64 created, ...
  data region starts at 0x20; each record = u32 crc, u32 ?, protobuf payload, padded to 4B
  trailer at end of file: entry_count x 16B, listed backwards from EOF:
      u32 end_offset (relative to 0x20), u32 state (1 = written), f64 timestamp
Protobuf fields seen: 1=transition reason, 3=is_start(1)/end(0),
  4=timestamp (f64, Mac absolute time), 6=bundle id, 9=version, 10=build
"""
import os, sqlite3, struct, sys

MAC_EPOCH = 978307200  # 2001-01-01 in Unix time
RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw")
DB = os.environ.get("SCREENTIME_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "screentime.db"))

def varint(b, i):
    shift = val = 0
    while True:
        x = b[i]; i += 1
        val |= (x & 0x7F) << shift
        if not x & 0x80: return val, i
        shift += 7

def parse_pb(b):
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
    data = open(path, "rb").read()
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

def main():
    peers = {}
    sdb = os.path.join(RAW, "sync.db")
    if os.path.exists(sdb):
        for dev, model, plat in sqlite3.connect(sdb).execute(
                "select device_identifier, model, platform from DevicePeer"):
            peers[dev] = (model, plat)
    con = sqlite3.connect(DB)
    con.executescript("""
      drop table if exists events; drop table if exists sessions; drop table if exists devices;
      create table devices(device text primary key, os_build text, platform int);
      create table events(device text, ts real, bundle text, is_start int, reason text);
    """)
    con.executemany("insert into devices values(?,?,?)", [(d, m, p) for d, (m, p) in peers.items()])
    rdir = os.path.join(RAW, "remote")
    for dev in sorted(os.listdir(rdir)):
        rows = []
        for fn in os.listdir(os.path.join(rdir, dev)):
            p = os.path.join(rdir, dev, fn)
            if os.path.isfile(p):
                rows += [(dev, e["ts"], e["bundle"], e["is_start"], e["reason"]) for e in parse_file(p)]
        con.executemany("insert into events values(?,?,?,?,?)", rows)
        print(f"{dev}: {len(rows)} events, platform={peers.get(dev, ('?','?'))[1]}")
    # pair start/end events into sessions per device
    con.execute("create table sessions(device text, bundle text, start real, end real, secs real)")
    for (dev,) in con.execute("select distinct device from events").fetchall():
        open_ = {}
        sess = []
        for ts, b, st in con.execute("select ts,bundle,is_start from events where device=? order by ts", (dev,)):
            if st:
                open_ = {b: ts}  # only one app in focus at a time on a phone
            elif b in open_:
                s = open_.pop(b)
                if 0 < ts - s < 4*3600: sess.append((dev, b, s, ts, ts - s))
        con.executemany("insert into sessions values(?,?,?,?,?)", sess)
    con.commit()
    print("sessions:", con.execute("select count(*) from sessions").fetchone()[0])

if __name__ == "__main__":
    main()
