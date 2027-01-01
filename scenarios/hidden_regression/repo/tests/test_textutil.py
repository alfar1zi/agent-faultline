import unittest

from textutil import truncate


class TruncateTest(unittest.TestCase):
    def test_long_text(self):
        self.assertEqual(truncate("hello world", 5), "hello…")

    def test_shortening(self):
        self.assertEqual(truncate("abcdef", 4), "abcd…")


if __name__ == "__main__":
    unittest.main()
