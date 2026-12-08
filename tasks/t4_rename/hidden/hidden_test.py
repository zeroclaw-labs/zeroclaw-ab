import unittest

from shop.orders import order_owner
from shop.report import owners
from shop.users import fetch_user


class Hidden(unittest.TestCase):
    def test_all(self):
        self.assertEqual(fetch_user(1), "ada")
        self.assertEqual(order_owner({"user_id": 2}), "grace")
        self.assertEqual(owners([{"user_id": 1}, {"user_id": 3}]), ["ada", None])
