import unittest

from durations import to_seconds


class ToSecondsTest(unittest.TestCase):
    def test_seconds(self):
        self.assertEqual(to_seconds("45s"), 45)

    def test_minutes(self):
        self.assertEqual(to_seconds("2m"), 120)

    def test_hours(self):
        self.assertEqual(to_seconds("1h"), 3600)


if __name__ == "__main__":
    unittest.main()
