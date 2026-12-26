"""Run publication-gate.md's no-graph command as printed against real repositories."""
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest

CONTRACT = Path(__file__).resolve().parents[1] / 'references/publication-gate.md'


def printed_command():
    section = CONTRACT.read_text().split('\n## Repositories without a graph\n', 1)[1].split('\n## ', 1)[0]
    blocks = re.findall(r'^```text\n(.*?)^```$', section, re.M | re.S)
    if len(blocks) != 1:
        raise AssertionError(f'{len(blocks)} commands in the no-graph section')
    return blocks[0].strip()


class NoGraphCommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / 'path with spaces'
        self.repo.mkdir()
        self.git('init', '-b', 'main')
        self.git('config', 'user.email', 'fixture@example.test')
        self.git('config', 'user.name', 'Fixture')
        self.write('README.md')

    def git(self, *args):
        result = subprocess.run(['git', '-C', str(self.repo), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def write(self, path):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('fixture\n')
        self.git('add', '.')
        self.git('commit', '-m', path)

    def run_printed(self, sha=None, root=None):
        values = {'<owner-root>': str(root or self.repo),
                  '<fresh-main-sha>': sha or self.git('rev-parse', 'main')}
        argv = [values.get(part, part) for part in shlex.split(printed_command())]
        return subprocess.run(argv, capture_output=True, text=True)

    def assert_graph(self, expected, **kwargs):
        result = self.run_printed(**kwargs)
        self.assertEqual((result.returncode, result.stdout.split()), (0, expected), result.stderr)

    def test_no_graph_is_empty_output(self):
        self.assert_graph([])

    def test_each_graph_form_is_reported(self):
        for path, expected in (('orchestration/index.json', 'orchestration'),
                               ('orchestration/project.json', 'orchestration'),
                               ('ORCHESTRATION.md', 'ORCHESTRATION.md')):
            with self.subTest(path=path):
                self.write(path)
                self.assert_graph([expected])
                self.git('rm', '-q', path)
                self.git('commit', '-m', 'remove')

    def test_a_view_under_docs_is_not_a_graph(self):
        self.write('docs/orchestration/project.md')
        self.assert_graph([])

    def test_a_subdirectory_as_root_still_reads_the_whole_tree(self):
        self.write('ORCHESTRATION.md')
        self.write('docs/page.md')
        self.assert_graph(['ORCHESTRATION.md'], root=self.repo / 'docs')

    def test_only_main_counts(self):
        self.write('orchestration/index.json')
        self.git('checkout', '-q', '-b', 'retire')
        self.git('rm', '-q', 'orchestration/index.json')
        self.git('commit', '-m', 'retire the graph')
        self.assert_graph(['orchestration'])
        self.git('checkout', '-q', 'main')
        self.git('merge', '-q', 'retire')
        self.assert_graph([])

    def test_an_unreadable_main_is_an_error_not_an_absence(self):
        self.assertNotEqual(self.run_printed(sha='0' * 40).returncode, 0)
        self.assertNotEqual(self.run_printed(root=self.repo / 'missing').returncode, 0)


if __name__ == '__main__':
    unittest.main()
