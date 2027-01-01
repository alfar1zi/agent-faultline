import unittest

from parser import parse_kv


class ParseKvTest(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(parse_kv("name=Ada"), ("name", "Ada"))

    def test_quoted(self):
        self.assertEqual(parse_kv('name="Ada Lovelace"'), ("name", "Ada Lovelace"))

    def test_missing_separator(self):
        with self.assertRaises(ValueError):
            parse_kv("broken")


if __name__ == "__main__":
    unittest.main()
