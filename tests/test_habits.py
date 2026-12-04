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


if __name__ == "__main__":
    unittest.main()
