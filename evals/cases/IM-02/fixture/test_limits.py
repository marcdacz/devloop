import unittest
from limits import clamp


class ClampTests(unittest.TestCase):
    def test_inside(self):
        self.assertEqual(clamp(4, 0, 10), 4)
