import unittest

from windows import contains


class Windows(unittest.TestCase):
    def test_start(self):
        self.assertTrue(contains(10, 20, 10))

    def test_interior(self):
        self.assertTrue(contains(10, 20, 14))

    def test_after(self):
        self.assertFalse(contains(10, 20, 21))
