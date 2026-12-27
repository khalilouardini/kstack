import unittest
from matching import matches


class MatchTests(unittest.TestCase):
    def test_case(self):
        self.assertFalse(matches("Bin/tool", "bin/*"))

    def test_nested(self):
        self.assertTrue(matches("bin/tools/program", "bin/*"))

class SelectionTests(unittest.TestCase):
    def test_path_order(self):
        from matching import first_matching_path
        self.assertEqual(first_matching_path(iter(['README', 'lib/sub/a.py', 'bin/tool']),
                                             ('bin/*', 'lib/*.py')), 'lib/sub/a.py')

    def test_empty_and_case_sensitive(self):
        from matching import first_matching_path
        self.assertIsNone(first_matching_path(iter([]), ('*',)))
        self.assertIsNone(first_matching_path(iter(['bin/tool']), ()))
        self.assertIsNone(first_matching_path(iter(['Bin/tool']), ('bin/*',)))
