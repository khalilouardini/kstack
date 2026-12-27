"""Offline coverage of the actual clone, gate, host migration and activation."""
import importlib.machinery
import importlib.util
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'kstack-sync'


class Managed(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        loader = importlib.machinery.SourceFileLoader('sync', str(SCRIPT))
        self.s = importlib.util.module_from_spec(importlib.util.spec_from_loader('sync', loader))
        with patch.object(Path, 'home', return_value=self.home):
            loader.exec_module(self.s)
        self.root = self.home / 'remote with spaces'
        self.root.mkdir()
        self.s.STATE.mkdir()
        self.s.REMOTE = str(self.root)
        self.git('init', '-q', '-b', 'main')
        for role in ['qa', 'designer', 'product-manager', 'tech-lead']:
            self.write('roles/' + role + '.md', role)
        for name in ['stack', 'update-stack', 'example']:
            self.skill(name)
        self.write('bin/check-stack', 'print("pass")')
        self.commit()

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.root, '-c', 'user.name=Fixture',
                                        '-c', 'user.email=test@example.org', '-c', 'commit.gpgsign=false',
                                        *args], text=True).strip()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text)

    def skill(self, name):
        self.write(f'core/{name}/SKILL.md', f'---\nname: {name}\nversion: 1\ndescription: Test\n---\n')

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', 'fixture')

    def test_new_main_shares_updates_removals_and_rules(self):
        s = self.s
        for item in s.RULES[:2]:
            path = self.home / item
            path.parent.mkdir()
            path.write_text(item)
        result = s.install(None, True)
        for item in s.RULES:
            self.assertTrue((self.home / item).samefile(s.STATE / 'AGENTS.md'))
            for old in s.RULES[:2]:
                self.assertIn(old, (self.home / item).read_text())
        self.assertEqual((Path(result['backup']) / s.RULES[0]).read_text(), s.RULES[0])
        self.assertEqual(s.sync()['main'], result['main'])
        self.skill('new')
        shutil.rmtree(self.root / 'core/example')
        self.commit()
        self.assertEqual(s.sync()['main'], self.git('rev-parse', 'HEAD'))
        self.assertEqual((s.STATE / 'previous').resolve(), Path(result['release']))
        for folder in s.HOSTS:
            self.assertFalse((self.home / folder / 'example').is_symlink())
            self.assertTrue((self.home / folder / 'new').samefile(s.CURRENT / 'core/new'))
        (self.home / '.agents/skills/new').unlink()
        s.sync()
        self.assertTrue((self.home / '.agents/skills/new').is_dir())
        self.assertEqual(plistlib.loads(plistlib.dumps(s.agent()))['StartInterval'], 300)

    def test_failed_gate_and_collision_keep_previous(self):
        s = self.s
        release = Path(s.install(None, False)['release'])
        self.write('bin/check-stack', 'raise SystemExit(3)')
        self.commit()
        with self.assertRaisesRegex(ValueError, 'validation failed'):
            s.sync()
        self.assertEqual(s.ACTIVE.resolve(), release)
        self.write('bin/check-stack', 'pass')
        self.skill('custom')
        self.commit()
        conflict = self.home / '.agents/skills/custom'
        conflict.mkdir()
        with self.assertRaisesRegex(ValueError, 'foreign entry'):
            s.sync()
        self.assertFalse((self.home / '.claude/skills/custom').is_symlink())
        self.assertEqual(s.ACTIVE.resolve(), release)
        self.assertFalse(conflict.is_symlink())

    def test_changes_after_activation_reverse_on_error(self):
        s = self.s
        first = s.install(None, True)
        self.skill('other')
        self.commit()
        with patch.object(s, 'audit', side_effect=ValueError('interrupted')):
            with self.assertRaisesRegex(ValueError, 'interrupted'):
                s.sync()
        self.assertEqual(s.ACTIVE.resolve(), Path(first['release']))
        self.assertFalse((self.home / '.agents/skills/other').is_symlink())
        self.assertEqual(s.sync()['main'], self.git('rev-parse', 'HEAD'))

    def test_dirty_release_foreign_links_and_offline(self):
        s = self.s
        original = s.install(None, False)
        link = self.home / '.claude/skills/stack'
        link.unlink()
        link.symlink_to(self.home)
        with self.assertRaisesRegex(ValueError, 'foreign entry'):
            s.sync()
        self.assertEqual(link.readlink(), self.home)
        (s.CURRENT / 'local').write_text('mine')
        with self.assertRaisesRegex(ValueError, 'preserving modified'):
            s.sync()
        (s.CURRENT / 'local').unlink()
        self.root.rename(self.home / 'offline')
        with self.assertRaises(ValueError):
            s.sync()
        self.assertEqual(s.ACTIVE.resolve(), Path(original['release']))

    def test_legacy_migration_preserves_sidecars_and_custom_pointers(self):
        s = self.s
        old = self.home / 'legacy'
        self.git('clone', '-q', str(self.root), str(old))
        record = s.STATE / 'stack-root'
        record.write_text(str(old) + '\n')
        link = self.home / '.claude/skills/stack'
        link.parent.mkdir(parents=True)
        link.symlink_to(old / 'core/stack')
        pointer = self.home / '.codex/skills/stack/SKILL.md'
        pointer.parent.mkdir(parents=True)
        pointer.write_text('custom kstack pointer')
        with self.assertRaisesRegex(ValueError, 'modified pointer'):
            s.install(old, False)
        self.assertEqual(pointer.read_text(), 'custom kstack pointer')
        pointer.write_text("---\nname: stack\nversion: 1\ndescription: Test\n---\n\n"
                           "<!-- kstack pointer — generated by bin/install; do not edit. -->\n\n"
                           f"Read `{old}/core/stack/SKILL.md` with your file-reading tool and follow it exactly.\n"
                           "Skip sections labeled 'Claude Code only'.\nThis adapter never restates the procedure.\n")
        sidecar = pointer.with_name('note')
        sidecar.write_text('mine')
        with self.assertRaisesRegex(ValueError, 'custom skill'):
            s.install(old, False)
        sidecar.unlink()
        conflict = self.home / '.agents/skills/example'
        conflict.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'foreign entry'):
            s.install(old, False)
        self.assertTrue(pointer.is_file())
        self.assertEqual(link.readlink(), old / 'core/stack')
        conflict.rmdir()
        backup = Path(s.install(old, False)['backup'])
        self.assertTrue((backup / pointer.relative_to(self.home)).is_file())
        self.assertFalse(pointer.exists())
        self.assertTrue(link.samefile(s.CURRENT / 'core/stack'))
