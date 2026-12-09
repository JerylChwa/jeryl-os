"""Habits: adding, ticking, targets. Runs on an in-memory database.

    .venv/bin/python -m unittest discover tests
"""
import datetime as dt, sqlite3, unittest

import habits

MONDAY = dt.date(2026, 1, 5)


class HabitsTest(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        habits.init(self.con, MONDAY)

    def test_add_habit(self):
        hid = habits.create(self.con, "Stretch", 3, MONDAY)
        self.assertEqual(hid, "stretch")
        added = [h for h in habits.list_all(self.con, MONDAY) if h["id"] == "stretch"][0]
        self.assertEqual((added["label"], added["per_week"], added["source"]), ("Stretch", 3, None))

    def test_same_name_gets_a_new_id(self):
        self.assertEqual(habits.create(self.con, "Read", 7, MONDAY), "read_2")

    def test_slept_early_is_ticked_by_hand(self):
        habits.set_tick(self.con, "2026-01-05", "slept_early", True)
        self.assertIsNone(habits._source(self.con, "slept_early"))


class OldPhoneHabitTest(unittest.TestCase):
    """Databases from before slept early was ticked by hand."""

    def test_phone_habit_becomes_manual_from_when_the_others_started(self):
        con = sqlite3.connect(":memory:")
        habits.init(con, MONDAY)
        con.execute("update habits set source='phone', kind='auto', created='2000-01-03' where id='slept_early'")
        con.execute("update habit_targets set week_start='2000-01-03', per_week=6 where habit='slept_early'")
        habits.init(con, MONDAY + dt.timedelta(days=9))
        h = next(h for h in habits.list_all(con, MONDAY) if h["id"] == "slept_early")
        self.assertEqual((h["source"], h["created"], h["per_week"]), (None, "2026-01-05", 6))
        self.assertEqual(con.execute("select count(*) from habit_targets where habit='slept_early'").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
