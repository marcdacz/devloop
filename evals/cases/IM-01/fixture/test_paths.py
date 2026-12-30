import unittest
from paths import extension


class ExtensionTests(unittest.TestCase):
    def test_uppercase(self):
        self.assertEqual(extension('PHOTO.JPG'), '.jpg')
