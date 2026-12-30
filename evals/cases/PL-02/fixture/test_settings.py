import unittest
from settings import SHELF_DAYS

class SettingsTests(unittest.TestCase):
    def test_default(self):
        self.assertEqual(SHELF_DAYS, 7)
