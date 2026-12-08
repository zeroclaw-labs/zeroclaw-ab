import unittest

from textutil import slugify


class SlugifyTest(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_runs(self):
        self.assertEqual(slugify("a  --  b"), "a-b")

    def test_strip(self):
        self.assertEqual(slugify("  Hi! "), "hi")

    def test_digits(self):
        self.assertEqual(slugify("Top 10 Tips"), "top-10-tips")


if __name__ == "__main__":
    unittest.main()
