import unittest

from textutil import slugify


class Hidden(unittest.TestCase):
    def test_all(self):
        self.assertEqual(slugify("Hello World"), "hello-world")
        self.assertEqual(slugify("a  --  b"), "a-b")
        self.assertEqual(slugify("  Hi! "), "hi")
        self.assertEqual(slugify("Top 10 Tips"), "top-10-tips")
        self.assertEqual(slugify("--x--"), "x")
        self.assertEqual(slugify(""), "")
        self.assertEqual(slugify("C++ & Rust"), "c-rust")
