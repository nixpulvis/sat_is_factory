import unittest

from sat_is_factory.util import fmt_time, pluralize, time


class TestTime(unittest.TestCase):
    def test_minutes(self):
        self.assertEqual(time("9"), 9)
        self.assertEqual(time("1.65"), 1.65)

    def test_minutes_and_seconds(self):
        self.assertEqual(time("5:30"), 5.5)
        self.assertAlmostEqual(time("1:07.08"), 1.118)

    def test_hours(self):
        self.assertEqual(time("1:02:30"), 62.5)

    def test_not_a_time(self):
        for value in ["soon", "5:75", "5:30abc", "-5:30"]:
            with self.subTest(value), self.assertRaises(ValueError):
                time(value)


class TestFormat(unittest.TestCase):
    def test_fmt_time(self):
        self.assertEqual(fmt_time(0.5), "30.0 sec")
        self.assertEqual(fmt_time(5.0), "5 min 0.0 sec")
        self.assertEqual(fmt_time(10.7076), "10 min 42.46 sec")
        self.assertEqual(fmt_time(1.99999), "2 min 0.0 sec")

    def test_pluralize(self):
        self.assertEqual(pluralize("train", 1), "1 train")
        self.assertEqual(pluralize("train", 2), "2 trains")
        self.assertEqual(pluralize("buffer", 2, name_only=True), "buffers")


if __name__ == "__main__":
    unittest.main()
