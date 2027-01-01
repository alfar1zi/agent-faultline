import unittest

from client import endpoint


class EndpointTest(unittest.TestCase):
    def test_plain_path(self):
        self.assertEqual(endpoint("users"), "https://api.example.com/users")

    def test_path_with_leading_slash(self):
        self.assertEqual(endpoint("/users"), "https://api.example.com/users")


if __name__ == "__main__":
    unittest.main()
