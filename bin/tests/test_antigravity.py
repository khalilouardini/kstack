"""Exercise the Unix adapter and both native PreToolUse protocols offline."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.state = self.home / 'private state'
        self.state.mkdir()
        self.config = self.home / 'custom config'
        self.skills = self.config / 'skills'
        self.hooks = self.config / 'hooks.json'
        self.env = dict(os.environ, HOME=str(self.home), KSTACK_STATE=str(self.state),
                        CODEX_HOME=str(self.home / 'codex'), ANTIGRAVITY_CONFIG_DIR=str(self.config))
        self.env.pop('KSTACK_HOOK_FORMAT', None)

    def check_hook(self, argv, payload, decision, host, **env):
        result = subprocess.run(argv, cwd=self.home, env={**self.env, **env}, input=payload,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        body = json.loads(result.stdout)
        if decision is None:
            self.assertEqual(body, {})
        elif host == 'antigravity':
            self.assertEqual(body, {'decision': decision, 'reason': body['reason']})
            self.assertIsInstance(body['reason'], str)
            self.assertTrue(body['reason'])
        else:
            reason = body['hookSpecificOutput']['permissionDecisionReason']
            self.assertEqual(body, {'hookSpecificOutput': {
                'hookEventName': 'PreToolUse', 'permissionDecision': decision,
                'permissionDecisionReason': reason}})
            self.assertTrue(reason)
        return body


class InstallerTests(Fixture):
    def setUp(self):
        super().setUp()
        # A reduced stack keeps install tests fast and exercises shell quoting.
        self.repo = self.home / "agent's $checkout"
        for name in ['bin/install', 'hosts/antigravity_hooks.py', 'core/careful/SKILL.md',
                     'core/freeze/SKILL.md', 'core/careful/bin/check-careful.sh',
                     'core/careful/bin/hook-extract.sh', 'core/freeze/bin/check-freeze.sh']:
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.repo / name)

    def install(self, *args, host='antigravity', code=0):
        result = subprocess.run([str(self.repo / 'bin/install'), '--host', host, *args],
                                env=self.env, cwd=self.home, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout

    def test_help_and_hooks_require_antigravity(self):
        self.assertIn('--with-hooks', self.install('--help'))
        for host in ['codex', 'claude']:
            self.install('--with-hooks', host=host, code=2)
        self.assertFalse((self.state / 'stack-root').exists())

    def test_managed_install_blocks_manual_changes_even_with_custom_state(self):
        managed = self.home / '.kstack'
        managed.mkdir()
        (managed / 'active').symlink_to(managed / 'release')
        self.install('--dry-run', '--with-hooks')
        self.install('--with-hooks', code=2)
        self.install('--force', host='claude', code=2)
        self.install(host='codex', code=2)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.state / 'stack-root').exists())
        self.skills.mkdir(parents=True)
        link = self.skills / 'careful'
        link.symlink_to(self.repo / 'core/careful')
        self.install('--uninstall', code=2)
        self.assertTrue(link.is_symlink())

    def test_default_destination_live_edits_and_plain_uninstall(self):
        self.env.pop('ANTIGRAVITY_CONFIG_DIR')
        directory = self.home / '.gemini/config'
        link = directory / 'skills/careful'
        self.install()
        self.assertEqual(link.readlink(), self.repo / 'core/careful')
        (self.repo / 'core/careful/SKILL.md').write_text('live')
        self.assertEqual((link / 'SKILL.md').read_text(), 'live')
        self.assertEqual((self.state / 'stack-root').read_text().strip(), str(self.repo))
        self.assertIn('2 unchanged', self.install())
        self.install('--uninstall')
        self.assertFalse(link.is_symlink())
        self.assertFalse((directory / 'hooks.json').exists())

    def test_foreign_link_requires_force(self):
        self.skills.mkdir(parents=True)
        link = self.skills / 'careful'
        target = self.home / 'unrelated'
        target.mkdir()
        link.symlink_to(target)
        self.install('--with-hooks', code=1)
        self.assertEqual(link.readlink(), target)
        self.assertFalse(self.hooks.exists())
        self.install('--uninstall', code=1)
        self.assertEqual(link.readlink(), target)
        self.install('--force', '--dry-run')
        self.assertEqual(link.readlink(), target)
        self.install('--force')
        self.assertEqual(link.readlink(), self.repo / 'core/careful')
        self.assertTrue(target.is_dir())

    def test_other_checkout_cannot_take_over_root_or_uninstall_guards(self):
        self.install('--with-hooks')
        saved = self.hooks.read_bytes()
        owner = self.repo
        self.repo = self.home / 'second checkout'
        shutil.copytree(owner, self.repo)
        self.install('--with-hooks', code=1)
        self.assertEqual((self.state / 'stack-root').read_text().strip(), str(owner))
        self.install('--uninstall', code=1)
        self.assertEqual(self.hooks.read_bytes(), saved)
        self.assertEqual((self.skills / 'freeze').readlink(), owner / 'core/freeze')
        self.install('--with-hooks', '--force')
        self.assertNotEqual(self.hooks.read_bytes(), saved)
        self.install('--uninstall')
        self.assertEqual(json.loads(self.hooks.read_text()), {})

    def test_real_directory_and_file_always_preserved(self):
        directory = self.skills / 'freeze'
        directory.mkdir(parents=True)
        note = directory / 'custom.txt'
        note.write_text('preserve')
        file = self.skills / 'careful'
        file.write_text('manual')
        for flag in ['--force', '--uninstall']:
            self.install(flag, code=1)
            self.assertEqual(note.read_text(), 'preserve')
            self.assertEqual(file.read_text(), 'manual')

    def test_hook_merge_dry_run_idempotence_and_removal(self):
        self.assertIn('hooks.json', self.install('--dry-run', '--with-hooks'))
        self.assertFalse(self.config.exists())
        self.assertFalse((self.state / 'stack-root').exists())
        self.config.mkdir()
        user = {'custom': {'Stop': [{'command': 'true'}]}, 'kstack-other': {'enabled': False}}
        self.hooks.write_text(json.dumps(user))
        self.install('--with-hooks')
        data = json.loads(self.hooks.read_text())
        self.assertEqual(set(data), set(user) | {'kstack-careful', 'kstack-freeze'})
        self.assertEqual({k: data[k] for k in user}, user)
        saved = self.hooks.stat().st_ino
        self.install('--with-hooks')
        self.install()
        self.install('--uninstall', '--dry-run')
        self.assertEqual(self.hooks.stat().st_ino, saved)
        self.assertEqual(json.loads(self.hooks.read_text()), data)
        self.assertTrue((self.skills / 'freeze').is_symlink())
        self.install('--uninstall')
        self.assertEqual(json.loads(self.hooks.read_text()), user)
        self.assertFalse((self.skills / 'freeze').is_symlink())

    def test_registered_hooks_run_with_quoted_paths_and_no_inherited_host(self):
        self.install('--with-hooks')
        data = json.loads(self.hooks.read_text())
        (self.state / 'freeze-dir.txt').write_text(f'{self.state}/\n')
        for name, matcher, decision in [('careful', 'run_command', 'ask'),
                                        ('freeze', 'edit_file|write_file', 'deny')]:
            event, = data['kstack-' + name]['PreToolUse']
            self.assertEqual(event['matcher'], matcher)
            handler, = event['hooks']
            self.assertEqual(handler['type'], 'command')
            argv = ['sh', '-c', handler['command']]
            self.check_hook(argv, '', decision, 'antigravity')
            self.check_hook(argv, '{"toolCall":{"args":{"CommandLine":"pwd","Path":"private state/a"}}}',
                            None, 'antigravity')
            (self.repo / 'core' / name / 'bin' / f'check-{name}.sh').unlink()
            self.check_hook(argv, '', decision, 'antigravity')

    def test_invalid_hook_files_refuse_without_changing_data(self):
        self.config.mkdir()
        for value in ['{', '[]', '{"custom":1,"custom":2}']:
            self.hooks.write_text(value)
            self.install('--with-hooks', code=2)
            self.assertEqual(self.hooks.read_text(), value)
        self.hooks.unlink()
        sidecar = self.home / 'elsewhere'
        sidecar.write_text('{}')
        self.hooks.symlink_to(sidecar)
        self.install('--with-hooks', code=2)
        self.assertTrue(self.hooks.is_symlink())
        self.assertEqual(sidecar.read_text(), '{}')
        self.assertFalse(self.skills.exists())


class HookTests(Fixture):
    def setUp(self):
        super().setUp()
        self.allowed = self.home / 'project files'
        self.allowed.mkdir()
        self.boundary = self.state / 'freeze-dir.txt'
        self.boundary.write_text(f'{self.allowed}/\n')

    def hook(self, name, value, decision, host, field='Path', **env):
        if host == 'claude':
            key = 'command' if name == 'careful' else 'file_path'
            payload = {'tool_input': {key: value}}
        else:
            key = 'CommandLine' if name == 'careful' else field
            payload = {'toolCall': {'args': {key: value}}}
        return self.check_hook([str(ROOT / 'core' / name / 'bin' / f'check-{name}.sh')],
                               json.dumps(payload), decision, host, **env)

    def test_careful_allows_asks_denies_and_preserves_escaped_quotes(self):
        for host in ['antigravity', 'claude']:
            for cmd, expected in [('pwd', None), ('rm -rf build', None), ('rm -rf ./scratch', 'ask'),
                                  ('echo "toolCall" && rm -rf /', 'ask'), ('rm -rf /', 'deny')]:
                with self.subTest(host=host, cmd=cmd):
                    self.hook('careful', cmd, expected, host)

    def test_freeze_denies_escapes_and_handles_new_files(self):
        outside = self.home / 'elsewhere'
        outside.mkdir()
        (self.allowed / 'link').symlink_to(outside)
        (self.allowed / 'dangling').symlink_to(outside / 'missing')
        (self.allowed / 'final').symlink_to(outside / 'new file')
        for host in ['antigravity', 'claude']:
            self.hook('freeze', 'project files/new/file', None, host)
            for target in ['link/new', 'final', 'link/../escaped', '../escape', '../"quote"\nfile',
                           'missing/../../outside/new', 'dangling/new']:
                with self.subTest(host=host, path=target):
                    self.hook('freeze', str(self.allowed / target), 'deny', host)
        self.boundary.unlink()
        self.hook('freeze', str(outside), None, 'antigravity')

    def test_agent_working_directory_controls_relative_paths_and_git(self):
        self.verify_cwd()

    def verify_cwd(self):
        subprocess.run(['git', 'init', '-q', str(self.allowed)], check=True, env=self.env)
        subprocess.run(['git', '-C', str(self.allowed), 'symbolic-ref', 'refs/remotes/origin/HEAD',
                        'refs/remotes/origin/main'], check=True, env=self.env)

        def call(skill, cwd, name, expected, **args):
            data = {'toolCall': {'name': name, 'args': args}, 'cwd': str(cwd)}
            self.check_hook([str(ROOT / 'core' / skill / 'bin' / f'check-{skill}.sh')],
                            json.dumps(data), expected, 'antigravity')
        call('freeze', self.allowed, 'write_file', None, Path='new')
        call('freeze', self.state, 'edit_file', 'deny', Path='project files/new')
        call('freeze', '../relative', 'write_file', 'deny', Path='project files/new')
        call('freeze', self.home / 'missing', 'edit_file', 'deny', Path='project files/new')
        call('careful', self.allowed, 'run_command', 'deny', CommandLine='git push -f origin main')
        call('careful', '', 'run_command', None, CommandLine='pwd')
        call('careful', '', 'run_command', 'deny', CommandLine='rm -rf /')
        call('freeze', '', 'write_file', None, Path=str(self.allowed / 'new'))
        call('freeze', '', 'edit_file', 'deny', Path='project files/new')
        for bad in [None, False, '']:
            call('freeze', self.home, 'write_file', 'deny', Path=bad)
        call('freeze', self.home, 'edit_file', 'deny')
        call('careful', self.home, 'run_command', 'ask')
        call('freeze', self.home, 'run_command', None, CommandLine='echo ok')

    def test_legacy_antigravity_file_fields(self):
        for alias in ['TargetFile', 'AbsolutePath']:
            self.hook('freeze', '/outside', 'deny', 'antigravity', field=alias)
            self.hook('freeze', str(self.allowed / 'inside'), None, 'antigravity', field=alias)

    def test_fallbacks_always_exit_zero_with_correct_envelopes(self):
        for name, decision in [('careful', 'ask'), ('freeze', 'deny')]:
            script = ROOT / 'core' / name / 'bin' / f'check-{name}.sh'
            missing = self.home / script.name
            shutil.copy(script, missing)
            for host in ['antigravity', 'claude']:
                env = {'KSTACK_HOOK_FORMAT': host} if host == 'antigravity' else {}
                for text in ['', '{broken']:
                    self.check_hook([str(script)], text, decision, host, **env)
                self.check_hook([str(missing)], '', decision, host, **env)
            self.check_hook([str(script)], '{"hookEventName":"PreToolUse"}', decision, 'antigravity')

    @unittest.skipUnless(shutil.which('node'), 'node unavailable')
    def test_node_parser_without_python(self):
        commands = self.home / 'commands'
        commands.mkdir()
        for name in ['node', 'bash', 'dirname', 'basename', 'cat', 'tr', 'awk', 'grep', 'head', 'sed', 'git']:
            (commands / name).symlink_to(shutil.which(name))
        self.env['PATH'] = str(commands)
        self.verify_cwd()
        for host in ['claude', 'antigravity']:
            self.hook('careful', 'rm -rf /', 'deny', host, PATH=str(commands))
            self.hook('freeze', '/outside', 'deny', host, PATH=str(commands))


if __name__ == '__main__':
    unittest.main()
