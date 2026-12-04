"""The SEGB reader, on a small file built here to the documented layout."""
import os, struct, tempfile, unittest

import parse_biome


def varint(n):
    out = b""
    while True:
        byte, n = n & 0x7F, n >> 7
        out += bytes([byte | (0x80 if n else 0)])
        if not n:
            return out


def record(bundle, ts, is_start):
    """crc, unknown u32, then protobuf: 3 = is_start, 4 = timestamp (double), 6 = bundle id."""
    pb = varint(3 << 3) + varint(is_start) + varint(4 << 3 | 1) + struct.pack("<d", ts) \
        + varint(6 << 3 | 2) + varint(len(bundle)) + bundle
    return struct.pack("<II", 0, 0) + pb


def segb(records, states):
    data, trailer, offset = b"", [], 0
    for rec, state in zip(records, states):
        data += rec + b"\0" * (-len(rec) % 4)
        trailer.insert(0, struct.pack("<IId", offset + len(rec), state, 0.0))   # listed backwards from EOF
        offset = len(data)
    header = b"SEGB" + struct.pack("<Id", len(records), 0.0) + b"\0" * 16
    return header + data + b"".join(trailer)


class ParseTest(unittest.TestCase):
    def test_reads_written_records_and_skips_others(self):
        recs = [record(b"com.example.app", 100.0, 1), record(b"com.example.app", 160.0, 0),
                record(b"com.example.deleted", 200.0, 1)]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "file")
            with open(path, "wb") as f:
                f.write(segb(recs, [1, 1, 3]))                   # state 3: not written
            events = list(parse_biome.parse_file(path))
        self.assertEqual([(e["bundle"], e["is_start"]) for e in events],
                         [("com.example.app", 1), ("com.example.app", 0)])
        self.assertEqual(events[0]["ts"], 100.0 + parse_biome.MAC_EPOCH)

    def test_not_a_segb_file(self):
        with tempfile.NamedTemporaryFile() as f:
            f.write(b"nope"); f.flush()
            self.assertEqual(list(parse_biome.parse_file(f.name)), [])


class SessionTest(unittest.TestCase):
    def test_app_switch_at_the_same_instant(self):
        """A closes and B opens at the same timestamp: both sessions must survive
        (getting this order wrong silently drops ~30% of sessions)."""
        import sqlite3
        con = sqlite3.connect(":memory:")
        parse_biome.migrate(con)
        con.executemany("insert into events values ('phone', ?, ?, ?, null)", [
            (100.0, "com.example.b", 1),     # stored start-first, the order that broke it
            (100.0, "com.example.a", 0),
            (0.0, "com.example.a", 1),
            (160.0, "com.example.b", 0)])
        parse_biome.build_sessions(con)
        sessions = con.execute("select bundle, start, end from sessions order by start").fetchall()
        self.assertEqual(sessions, [("com.example.a", 0.0, 100.0), ("com.example.b", 100.0, 160.0)])


if __name__ == "__main__":
    unittest.main()
