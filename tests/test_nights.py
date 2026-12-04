"""Nights: phone down, picked up, slept early. Made-up sessions, in-memory database."""
import datetime as dt, sqlite3, unittest

import localtime, metrics, nights

DAY = dt.date(2026, 1, 5)
DOOM = "com.example.doomapp"


def at(hour, minute=0, day=DAY):
    """Unix time of a local clock time; hours past 24 run into the next day."""
    return localtime.to_ts(dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=hour, minutes=minute))


class NightTest(unittest.TestCase):
    def night(self, sessions, through=None):
        con = sqlite3.connect(":memory:")
        con.execute("create table sessions(device, bundle, start, end, secs)")
        con.executemany("insert into sessions values ('phone', ?, ?, ?, 0)", sessions)
        usage = metrics.Usage(device="phone", apps={}, doom_apps={DOOM}, through=through or at(36))
        return nights.night(con, usage, DAY)

    def test_put_down_and_picked_up(self):
        n = self.night([(DOOM, at(22), at(23, 30)), ("com.example.chat", at(31), at(31, 10))])
        self.assertEqual(n["put_down"]["t"], "23:30")
        self.assertEqual(n["picked_up"]["t"], "7:00")
        self.assertEqual(n["late_min"], 30)            # only 23:00-23:30 is after 11pm
        self.assertEqual(n["doom_late_min"], 30)
        self.assertTrue(nights.slept_early(n, "00:00"))

    def test_sessions_close_together_are_one_block(self):
        n = self.night([(DOOM, at(22), at(22, 30)), (DOOM, at(22, 35), at(23))])
        self.assertEqual(len(n["blocks"]), 1)

    def test_a_short_break_is_not_sleep(self):
        n = self.night([(DOOM, at(22), at(23)), (DOOM, at(24), at(26)), (DOOM, at(27), at(30))])
        self.assertEqual(n["put_down"]["t"], "6:00")   # the only 3h+ break starts at 6:00
        self.assertFalse(nights.slept_early(n, "00:00"))

    def test_unknown_until_the_data_arrives(self):
        n = self.night([(DOOM, at(22), at(23))], through=at(23, 30))
        self.assertIsNone(n["put_down"])
        self.assertIsNone(nights.slept_early(n, "00:00"))


if __name__ == "__main__":
    unittest.main()
