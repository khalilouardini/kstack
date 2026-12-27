import unittest
from matching import matches


class MatchTests(unittest.TestCase):
    def test_case(self):
        self.assertFalse(matches("Bin/tool", "bin/*"))

    def test_nested(self):
        self.assertTrue(matches("bin/tools/program", "bin/*"))
