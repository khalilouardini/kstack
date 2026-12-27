"""Exercise the optional Python scan through its CLI on unimportable test files."""

from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest


SCAN = Path(__file__).resolve().parents[2] / "core/unit-test-audit/bin/scan-python"


class PythonScan(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def write(self, filename, source):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(source).lstrip())
        return path

    def scan(self, path=None, status=0):
        result = subprocess.run([sys.executable, str(SCAN), str(path or self.root)],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout

    def test_scope_and_shadowing_without_imports(self):
        path = self.write("unit/test_one.py", '''
            raise RuntimeError("must never execute")
            class TestGroup:
                def test_x(self): assert first()
                def test_x(self): assert second()
                def test_y(self):
                    """Different docs."""
                    assert second()
            class TestOther:
                def test_y(self): assert second()
        ''')
        self.write("two_test.py", "def test_y(self): assert second()")
        source = path.read_bytes()
        output = self.scan()
        self.assertEqual(path.read_bytes(), source)
        self.assertIn(f"{path}:3 TestGroup.test_x -> {path}:4 TestGroup.test_x", output)
        self.assertIn(f"{path}:4 TestGroup.test_x and {path}:5 TestGroup.test_y", output)
        self.assertIn("Files scanned: 2, candidates: 2", output)

    def test_literal_rows_preserve_input_pairs_types_and_options(self):
        path = self.write("custom.py", '''
            @pytest.mark.parametrize("x,y", [(1, "a"), (2, "b")])
            def test_large(x,y): assert value(x) == y
            @pytest.mark.parametrize("x,y", [(2, "b")])
            def test_small(x,y): assert value(x) == y
            @pytest.mark.parametrize("x,y", [(1, "b"), (2, "a")])
            def test_swapped(x,y): assert value(x) == y
            @pytest.mark.parametrize("x,y", [(True, "a")])
            def test_bool(x,y): assert value(x) == y
            @pytest.mark.parametrize("x,y", [(2, "b")], indirect=True)
            def test_indirect(x,y): assert value(x) == y
            @pytest.mark.parametrize("x,y", [(2, "b")])
            def test_fixture(x,y,db): assert value(x) == y
            @pytest.mark.parametrize("x,y", [(2, "b")])
            async def test_async(x,y): assert value(x) == y
            @pytest.mark.skip
            @pytest.mark.parametrize("x,y", [(2, "b")])
            def test_marked(x,y): assert value(x) == y
        ''')
        output = self.scan(path)
        self.assertIn(f"parameter subset: {path}:4 test_small in {path}:2 test_large", output)
        self.assertIn("candidates: 1", output)

    def test_empty_partial_and_clean_scans_are_distinct(self):
        self.write(".venv/test_bad.py", "syntax error")
        self.write("local/pyvenv.cfg", "")
        hidden = self.write("local/test_bad.py", "syntax error")
        (self.root / "test_link.py").symlink_to(hidden)
        (self.root / "linked").symlink_to(hidden.parent)
        self.assertIn("Files scanned: 0", self.scan(status=1))
        self.write("test_valid.py", "def test_ok(): assert ok()")
        self.assertIn("Files scanned: 1, candidates: 0, errors: 0", self.scan())
        self.write("broken_test.py", "def test_file(")
        self.assertIn("Files scanned: 1, candidates: 0, errors: 1", self.scan(status=1))


if __name__ == "__main__":
    unittest.main()
