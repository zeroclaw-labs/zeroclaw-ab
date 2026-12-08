import unittest

from duration import parse_duration


class Hidden(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_duration("1h30m"), 5400)
        self.assertEqual(parse_duration("45s"), 45)
        self.assertEqual(parse_duration("2h"), 7200)
        self.assertEqual(parse_duration("1h2m3s"), 3723)
        self.assertEqual(parse_duration(" 10m "), 600)
        self.assertEqual(parse_duration("0s"), 0)

    def test_invalid(self):
        for bad in ["", "5", "1m1h", "1x", "h", "1h1h", "-1h", "1.5h", "1 h"]:
            with self.assertRaises(ValueError, msg=repr(bad)):
                parse_duration(bad)
