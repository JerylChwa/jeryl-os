"""Weekly results: targets, ticks, evidence. In-memory database."""
import datetime as dt, sqlite3, unittest

import habits, progress

MONDAY = dt.date(2026, 1, 5)


def week_days(slept_early=None):
    return [{"date": (MONDAY + dt.timedelta(i)).isoformat(), "slept_early": slept_early} for i in range(7)]


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        habits.init(self.con, MONDAY)

    def habit(self, hid):
        return next(h for h in progress.for_week(self.con, MONDAY, week_days()) if h["id"] == hid)

    def test_ticks_count_towards_the_target(self):
        for d in ("2026-01-05", "2026-01-07"):
            habits.set_tick(self.con, d, "gym", True)
        gym = self.habit("gym")
        self.assertEqual((gym["done"], gym["target"], gym["hit"]), (2, 4, False))

    def test_added_mid_week_target_shrinks(self):
        habits.create(self.con, "Stretch", 4, MONDAY + dt.timedelta(days=4))   # Friday: 3 days left
        self.assertEqual(self.habit("stretch")["target"], 2)                    # ceil(4 * 3 / 7)

    def test_target_change_applies_from_this_week_on(self):
        habits.update(self.con, "gym", MONDAY + dt.timedelta(days=7), per_week=2)
        self.assertEqual(self.habit("gym")["per_week"], 4)                      # this week keeps 4

    def test_automatic_habits_cant_be_ticked(self):
        with self.assertRaises(habits.NotAllowed):
            habits.set_tick(self.con, "2026-01-05", "coding", True)

    def test_a_push_is_done_and_no_push_is_unknown_until_checked(self):
        self.con.execute("insert into evidence values ('github', '1', '2026-01-05', 0, 'me/repo (main)')")
        coding = self.habit("coding")
        self.assertTrue(coding["days"]["2026-01-05"])
        self.assertEqual(coding["notes"]["2026-01-05"], ["me/repo (main)"])
        self.assertIsNone(coding["days"]["2026-01-06"])                       # never checked


if __name__ == "__main__":
    unittest.main()
