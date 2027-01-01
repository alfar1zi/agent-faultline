import unittest

from ids import format_id


class FormatIdTest(unittest.TestCase):
    def test_single_digit(self):
        self.assertEqual(format_id(42), "42")

    def test_large(self):
        self.assertEqual(format_id(12345), "12345")


if __name__ == "__main__":
    unittest.main()
