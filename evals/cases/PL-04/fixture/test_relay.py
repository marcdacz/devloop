import unittest
from relay import status

class RelayTests(unittest.TestCase):
    def test_status(self):
        self.assertEqual(status(), {"ready": True})
