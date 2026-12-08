import unittest

from calc import average, median, value_range


class Hidden(unittest.TestCase):
    def test_all(self):
        self.assertEqual(average([2, 4, 6]), 4)
        self.assertEqual(average([5]), 5)
        self.assertEqual(median([3, 1, 2]), 2)
        self.assertEqual(value_range([3, 9, 4]), 6)
