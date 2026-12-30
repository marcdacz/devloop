import unittest
from filter import filter_items

class FilterTests(unittest.TestCase):
    def test_empty_query(self):
        self.assertEqual(filter_items(["one"], ""), ["one"])
