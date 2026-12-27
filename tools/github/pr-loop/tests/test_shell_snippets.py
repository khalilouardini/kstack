"""Run SKILL.md's shell snippets as printed under bash and zsh."""
import functools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_route import review, rt

SKILL = Path(__file__).resolve().parents[1] / 'SKILL.md'
REVIEW_SKILL = SKILL.parents[1] / 'review-claude-pr' / 'SKILL.md'
BIN = SKILL.parent / 'bin'
STACK_ROOT = Path(__file__).resolve().parents[4]
SHELLS = {'bash': ['bash', '--noprofile', '--norc'], 'zsh': ['zsh', '-f']}
FAKE_GH = f'''#!{sys.executable}
import os, sys
args = sys.argv[1:]
if args[0] == 'api':
    print(os.environ['FAKE_FILES' if args[-1].endswith('/files') else 'FAKE_REVIEWS'])
elif args[:2] == ['pr', 'diff']:
    print(os.environ['FAKE_PATHS'])
elif args[:2] == ['pr', 'view']:
    print(3)
else:
    sys.exit('unexpected gh call: ' + ' '.join(args))
'''


def fence(marker, skill=SKILL):
    """The one fenced bash block in SKILL.md that contains marker."""
    blocks = re.findall(r'^```bash\n(.*?)^```$', skill.read_text(), re.M | re.S)
    found = [block for block in blocks if marker in block]
    if len(found) != 1:
        raise AssertionError(f'{len(found)} bash blocks in SKILL.md contain {marker!r}')
    return found[0]


def assignments(**values):
    return ''.join(f'{key}={shlex.quote(str(value))}\n' for key, value in values.items())


def each_shell(test):
    """Run a test once per shell, as one subtest each; a missing shell skips its subtest."""
    @functools.wraps(test)
    def run(self):
        for name, argv in SHELLS.items():
            with self.subTest(shell=name):
                if not shutil.which(argv[0]):
                    self.skipTest(f'{name} is not installed')
                test(self, argv)
    return run


class ShellCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'path with spaces'
        self.root.mkdir()


class DisposableCheckoutTests(ShellCase):
    """review-claude-pr's checkout commands, from a linked worktree whose shared .git is
    read-only, as under a Codex sandbox. The worktree sits on the base commit, so a copy of
    the current checkout instead of the reviewed head fails the content check."""

    def setUp(self):
        super().setUp()
        if os.geteuid() == 0:
            self.skipTest('root ignores a read-only .git')
        main = self.root / 'main'
        self.worktree = self.root / 'worktree'
        identity = ['-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid']

        def git(*args, cwd=self.worktree):
            return subprocess.run(['git', *identity, *args], cwd=cwd, check=True,
                                  capture_output=True, text=True).stdout.strip()

        main.mkdir()
        git('init', '-q', cwd=main)
        (main / 'file').write_text('base\n')
        git('add', 'file', cwd=main)
        git('commit', '-qm', 'base', cwd=main)
        git('worktree', 'add', '-q', '-b', 'pr', str(self.worktree), cwd=main)
        (self.worktree / 'file').write_text('head\n')
        git('commit', '-qam', 'head')
        self.head = git('rev-parse', 'HEAD')
        git('checkout', '-q', '--detach', 'HEAD~1')
        self.set_read_only(main / '.git', True)
        self.addCleanup(self.set_read_only, main / '.git', False)

    @staticmethod
    def set_read_only(git_dir, read_only):
        directory_mode, file_mode = (0o555, 0o444) if read_only else (0o755, 0o644)
        os.chmod(git_dir, directory_mode)
        for parent, directories, files in os.walk(git_dir):
            for name in directories:
                os.chmod(Path(parent) / name, directory_mode)
            for name in files:
                os.chmod(Path(parent) / name, file_mode)

    def run_printed_command(self, argv, marker, **values):
        script = assignments(REVIEW_HEAD=self.head, **values) + fence(marker, REVIEW_SKILL)
        script += 'printf "%s\\n" "$REVIEW_COPY"\n'
        result = subprocess.run([*argv, '-c', script], cwd=self.worktree,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        copy = Path(result.stdout.strip())
        self.addCleanup(shutil.rmtree, copy, ignore_errors=True)
        self.assertEqual((copy / 'file').read_text(), 'head\n')
        return copy

    def test_git_worktree_add_is_refused(self):
        result = subprocess.run(['git', 'worktree', 'add', '--detach', str(self.root / 'denied'),
                                 'HEAD'], cwd=self.worktree, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('.git/worktrees', result.stderr)

    @each_shell
    def test_shared_clone_reaches_the_reviewed_head(self, argv):
        copy = self.run_printed_command(argv, 'clone --quiet --shared')
        head = subprocess.run(['git', '-C', str(copy), 'rev-parse', 'HEAD'], check=True,
                              capture_output=True, text=True).stdout.strip()
        self.assertEqual(head, self.head)

    @each_shell
    def test_archive_reaches_the_reviewed_head(self, argv):
        copy = self.run_printed_command(argv, 'git archive')
        self.assertFalse((copy / '.git').exists())

    @each_shell
    def test_copies_land_in_the_runner_scratch(self, argv):
        scratch = self.root / 'runner scratch'
        scratch.mkdir(exist_ok=True)
        for marker in ('clone --quiet --shared', 'git archive'):
            copy = self.run_printed_command(argv, marker, REVIEW_SCRATCH=scratch)
            self.assertEqual(copy.parent, scratch)

    def test_skill_never_makes_cleanup_a_reviewer_step_under_run_review(self):
        text = ' '.join(REVIEW_SKILL.read_text().split())
        self.assertIn('**Under run-review, delete nothing.**', text)
        self.assertIn('Cleanup is never a required step', text)
        self.assertIn('a shell call that holds only that identity re-check and the post', text)
        self.assertNotIn('must be removed', text)
        self.assertNotIn('remove them after collecting the output', text)

    def test_skill_offers_no_disposable_worktree(self):
        text = REVIEW_SKILL.read_text()
        self.assertIn('Never run `git worktree add`', text)
        self.assertEqual(re.findall(r'disposable\s+(?:detached\s+)?worktree', text), [])


class RoundBudgetTests(ShellCase):
    @each_shell
    def test_announced_default_and_explicit_budget_stop_before_extra_review(self, argv):
        for override, limit in [('', 2), ('1', 1), ('3', 3), ('6', 6)]:
            with self.subTest(override=override):
                script = fence('MAX_ROUNDS=2').replace('<--max-rounds value, or empty>', override)
                script += 'gh() { echo "head-$N"; }\nfor attempt in 1 2 3 4 5 6 7; do\n'
                script += fence('echo ROUNDS_EXHAUSTED')
                script += 'echo "$HEAD"\ndone\n'
                result = subprocess.run([*argv, '-c', script], cwd=self.root,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), [
                    f'Review cap for this invocation: {limit} rounds',
                    *(f'head-{n}' for n in range(1, limit + 1)),
                    'ROUNDS_EXHAUSTED',
                ])

    @each_shell
    def test_invalid_round_override_blocks(self, argv):
        for override in ('0', '-1', '2+2'):
            with self.subTest(override=override):
                script = fence('MAX_ROUNDS=2').replace('<--max-rounds value, or empty>', override)
                result = subprocess.run([*argv, '-c', script], cwd=self.root,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('--max-rounds', result.stderr)


class ModeDefaultTests(ShellCase):
    def resolve(self, argv, **overrides):
        values = dict(REVIEWER_ENGINE='codex', FAST_MODE='auto', DEFER_CI_MODE='auto',
                      CI_CHECKS='all', CI_DEFER_CONFIGURED='true')
        values.update(overrides)
        script = assignments(**values) + fence('DEFER_CI=false')
        script += 'printf "%s|%s\\n" "$DEFER_CI" "${REVIEW_ARGS[*]}"\n'
        return subprocess.run([*argv, '-c', script], cwd=self.root, capture_output=True, text=True)

    @each_shell
    def test_resolved_modes(self, argv):
        cases = [
            ({}, 'true|--fast'),
            ({'CI_CHECKS': 'required'}, 'true|--fast'),
            ({'REVIEWER_ENGINE': 'claude'}, 'true|'),
            ({'REVIEWER_ENGINE': 'antigravity'}, 'true|'),
            ({'CI_DEFER_CONFIGURED': 'false', 'CI_CHECKS': 'none'}, 'false|--fast'),
            ({'FAST_MODE': 'off'}, 'true|'),
            ({'DEFER_CI_MODE': 'off'}, 'false|--fast'),
            ({'FAST_MODE': 'on', 'DEFER_CI_MODE': 'on'}, 'true|--fast'),
        ]
        for overrides, expected in cases:
            with self.subTest(**overrides):
                result = self.resolve(argv, **overrides)
                self.assertEqual((result.returncode, result.stdout), (0, expected + '\n'),
                                 result.stderr)

    @each_shell
    def test_unsupported_modes_block(self, argv):
        cases = [
            ({'REVIEWER_ENGINE': 'claude', 'FAST_MODE': 'on'}, '--fast is Codex-only'),
            ({'REVIEWER_ENGINE': 'antigravity', 'FAST_MODE': 'on'}, '--fast is Codex-only'),
            ({'CI_DEFER_CONFIGURED': 'false', 'DEFER_CI_MODE': 'on'}, 'requires ci.defer'),
            ({'CI_CHECKS': 'none'}, 'requires ci.checks'),
            ({'CI_CHECKS': 'requred'}, 'requires ci.checks'),
            ({'CI_CHECKS': ''}, 'requires ci.checks'),
            ({'CI_CHECKS': 'requred', 'DEFER_CI_MODE': 'on'}, 'requires ci.checks'),
        ]
        for overrides, expected in cases:
            with self.subTest(**overrides):
                result = self.resolve(argv, **overrides)
                self.assertEqual((result.returncode, result.stdout), (2, ''), result.stderr)
                self.assertIn(expected, result.stderr)

    @each_shell
    def test_review_options_preserve_auto_discovery_and_per_engine_settings(self, argv):
        neon = '--also-model neon-pin --also-effort high'
        claude = '--also-model sonnet --also-effort medium'
        codex = '--also-model astra-pin --also-effort xhigh --also-fast'
        for settings, first, later in [
            ({}, neon, '--single-reviewer ' + neon),
            ({'IMPLEMENTER_ENGINE': 'antigravity'}, claude, '--single-reviewer ' + claude),
            ({'REVIEWER_ENGINE': 'antigravity'}, codex, '--single-reviewer ' + codex),
            ({'REVIEWER_PINNED': 'true'}, '', '--single-reviewer'),
            ({'SINGLE_REVIEWER': 'true'}, '--single-reviewer ' + neon, '--single-reviewer ' + neon),
            ({'ALSO_REVIEW_WITH': 'antigravity'}, '--also-review-with antigravity ' + neon,
             '--single-reviewer ' + neon),
            ({'ALSO_REVIEW_WITH': 'antigravity', 'REVIEWER_PINNED': 'true'},
             '--also-review-with antigravity ' + neon, '--single-reviewer'),
        ]:
            values = dict(ALSO_REVIEW_WITH='', SINGLE_REVIEWER='false', FAST_MODE='auto',
                REVIEWER_PINNED='false', REVIEWER_ENGINE='codex', IMPLEMENTER_ENGINE='claude',
                ANTIGRAVITY_BASE_MODEL='neon-pin', ANTIGRAVITY_BASE_EFFORT='high',
                CLAUDE_BASE_MODEL='sonnet', CLAUDE_BASE_EFFORT='medium',
                CODEX_MODEL='astra-pin', CODEX_EFFORT='xhigh')
            script = assignments(**dict(values, **settings)) + fence('OTHER_ENGINE="$ALSO_REVIEW_WITH"')
            script += 'for REVIEW_ROUND in 1 2; do\n' + fence('REVIEWER_ARGS=()')
            script += 'printf "%s\\n" "${REVIEWER_ARGS[*]}"\ndone\n'
            result = subprocess.run([*argv, '-c', script], capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stdout.splitlines()), (0, [first, later]),
                             (settings, result.stderr))

    @each_shell
    def test_engine_specific_defaults_and_overrides(self, argv):
        for engine, pinned, expected in [('claude', 'false', 'sonnet|medium'),
                                         ('antigravity', 'false', 'gemini-4-neon-high|high'),
                                         ('antigravity', 'true', 'project-alias|low')]:
            script = assignments(REVIEWER_ENGINE=engine, CLAUDE_BASE_MODEL='sonnet',
                                 CLAUDE_BASE_EFFORT='medium', ANTIGRAVITY_BASE_MODEL='gemini-4-neon-high',
                                 ANTIGRAVITY_BASE_EFFORT='high', MODEL_PINNED=pinned, EFFORT_PINNED=pinned,
                                 PINNED_MODEL='project-alias', PINNED_EFFORT='low')
            script += fence('MODEL="$ANTIGRAVITY_BASE_MODEL"')
            script += 'printf "%s|%s\\n" "$MODEL" "$EFFORT"\n'
            self.assertEqual(subprocess.check_output([*argv, '-c', script], text=True), expected + '\n')


class FirstReviewTriggerTests(ShellCase):
    def setUp(self):
        super().setUp()
        fake = self.root / 'fake'
        fake.mkdir()
        (fake / 'gh').write_text(FAKE_GH)
        (fake / 'gh').chmod(0o755)
        self.scratch = self.root / 'scratch'
        self.scratch.mkdir()
        self.path = str(fake) + os.pathsep + os.environ['PATH']

    def guard(self, argv, head, reviews, changed=1, options=''):
        state = self.root / argv[0] / 'example-repo-16.loop.json'
        (self.scratch / 'pr.json').write_text(json.dumps(dict(head=dict(sha=head), changed_files=changed)))
        report = dict(status='FINDINGS', head=head, findings=[dict(priority=1, path='src/a')])
        (self.scratch / 'round-1.json').write_text(json.dumps(report))
        script = assignments(STACK_ROOT=STACK_ROOT, SCRATCH=self.scratch, PR=16, N=1,
                             OWNER_REPO='example/repo', MAINTAINER_TOKEN='fixture',
                             REVIEWER='review-bot', HEAD=head, LOOP_STATE=state)
        script += f'GUARD_ARGS=({options})\nOVERRIDE_ARGS=()\n'
        script += fence('GUARD_RESULT=$(')
        script += 'printf "%s\\n" "${ROUND_ARGS[*]}"\n'
        script += fence('loop-guard" record')
        env = dict(os.environ, PATH=self.path, FAKE_REVIEWS=json.dumps(reviews),
                   FAKE_FILES=json.dumps([[dict(filename='src/a', additions=12)]]))
        return subprocess.run([*argv, '-c', script], cwd=self.root, env=env,
                              capture_output=True, text=True)

    @each_shell
    def test_guard_carries_distinct_heads_through_invocation_restarts(self, argv):
        first, second, third = ('a' * 40, 'b' * 40, 'c' * 40)
        result = self.guard(argv, first, [[]])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[0], '--review-round 1')
        history = [[review('codex', 'review-bot')], [review('antigravity', 'review-bot')]]
        for _ in range(2):
            result = self.guard(argv, second, history)
            self.assertEqual(result.returncode, 0, result.stderr)
            flags, summary = result.stdout.splitlines()
            self.assertEqual(flags, '--review-round 2 --prev-reviewed-head ' + first)
            self.assertEqual(json.loads(summary)['file_rounds'], {'src/a': 2})
            previous = review('codex', 'review-bot', commit_id=second)
            previous['body'] = previous['body'].replace(first, second)
            history.append([previous])
        result = self.guard(argv, third, history, options='--max-total-rounds 2')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)['block_reason_code'], 'TOTAL_ROUND_CAP')
        result = self.guard(argv, third, history)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[0], '--review-round 3 --prev-reviewed-head ' + second)

    @each_shell
    def test_guard_stops_on_incomplete_pr_files(self, argv):
        result = self.guard(argv, 'a' * 40, [[]], changed=2)
        self.assertEqual(result.returncode, 2)
        self.assertIn('BLOCKED', result.stderr)

    def trigger(self, argv, globs, paths, reviews_json='[[]]', **overrides):
        values = dict(
            STACK_ROOT=STACK_ROOT, SCRATCH=self.scratch, PR=16, OWNER_REPO='example/repo',
            REVIEWER='review-bot', MAINTAINER_TOKEN='fixture', BASE_MODEL='', FOLLOWUP_MODEL='',
            BASE_EFFORT='', ESCALATED_MODEL='', ESCALATED_EFFORT='',
            ESCALATE_ABOVE='', ESCALATE_FILES='', MODEL_PINNED='false', EFFORT_PINNED='false',
            PINNED_MODEL='', PINNED_EFFORT='')
        values.update(overrides)
        script = assignments(**values)
        script += 'ESCALATE_PATHS=(' + ' '.join(shlex.quote(glob) for glob in globs) + ')\n'
        (self.scratch / 'prior-reviews.json').write_text(reviews_json)
        script += fence('MATCHED_PATH=')
        script += 'printf "%s\\n" "$MATCHED_PATH" "$MODEL" "$EFFORT"\n'
        script += 'command -v sort >/dev/null && echo path-intact\n'
        env = dict(os.environ, PATH=self.path, FAKE_PATHS='\n'.join(paths),
                   FAKE_REVIEWS=reviews_json)
        return subprocess.run([*argv, '-c', script], cwd=self.root, env=env,
                              capture_output=True, text=True)

    def assert_route(self, result, matched, model, effort):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split('\n')[:-1], [matched, model, effort, 'path-intact'],
                         result.stderr)

    @each_shell
    def test_first_review_on_a_matching_path_escalates(self, argv):
        result = self.trigger(argv, ['bin/**'], ['README.md', 'bin/check-stack'])
        self.assert_route(result, 'bin/check-stack', 'gpt-6.3-astra', 'xhigh')

    @each_shell
    def test_extra_codex_risk_trigger_preserves_primary_pins(self, argv):
        result = self.trigger(argv, ['bin/**'], ['bin/check-stack'], REVIEWER_ENGINE='antigravity',
                              PRIMARY_MODEL='neon-pin', PRIMARY_EFFORT='low',
                              MODEL_PINNED='true', EFFORT_PINNED='true')
        self.assert_route(result, 'bin/check-stack', 'neon-pin', 'low')

    @each_shell
    def test_no_matching_path_uses_astra_high(self, argv):
        result = self.trigger(argv, ['bin/**'], ['README.md', 'binary'])
        self.assert_route(result, '', 'gpt-6.3-astra', 'high')

    @each_shell
    def test_no_configured_globs_keeps_the_base_model(self, argv):
        result = self.trigger(argv, [], ['bin/check-stack'], BASE_MODEL='base-model')
        self.assert_route(result, '', 'base-model', 'high')

    @each_shell
    def test_follow_up_uses_sol_even_on_a_matching_path(self, argv):
        prior = json.dumps([[review('codex', 'review-bot')]])
        result = self.trigger(argv, ['bin/**'], ['bin/check-stack'], prior)
        self.assert_route(result, 'bin/check-stack', 'gpt-6.2-sol', 'high')
        result = self.trigger(argv, ['bin/**'], ['bin/check-stack'], prior,
                              MODEL_PINNED='true', PINNED_MODEL='gpt-6.3-astra')
        self.assert_route(result, 'bin/check-stack', 'gpt-6.3-astra', 'high')

    @each_shell
    def test_follow_up_inherits_project_pin_unless_overridden(self, argv):
        prior = json.dumps([[], [review('codex', 'review-bot')]])
        for followup, expected in [('', 'base-model'), ('fix-model', 'fix-model')]:
            with self.subTest(followup=followup):
                result = self.trigger(argv, [], ['README.md'], prior, BASE_MODEL='base-model',
                                      FOLLOWUP_MODEL=followup, BASE_EFFORT='medium')
                self.assert_route(result, '', expected, 'medium')

    @each_shell
    def test_size_trigger_respects_project_settings_and_independent_flags(self, argv):
        settings = dict(ESCALATE_ABOVE='2', ESCALATED_MODEL='deep-model', ESCALATED_EFFORT='max')
        result = self.trigger(argv, [], ['README.md'], **settings)
        self.assert_route(result, '', 'deep-model', 'max')
        result = self.trigger(argv, [], ['README.md'], **settings,
                              MODEL_PINNED='true', PINNED_MODEL='pinned-model')
        self.assert_route(result, '', 'pinned-model', 'max')
        result = self.trigger(argv, [], ['README.md'], **settings,
                              EFFORT_PINNED='true', PINNED_EFFORT='low')
        self.assert_route(result, '', 'deep-model', 'low')

    @each_shell
    def test_failed_match_blocks_instead_of_selecting_a_model(self, argv):
        (self.scratch / 'changed-paths.txt').mkdir(exist_ok=True)
        result = self.trigger(argv, ['bin/**'], ['bin/check-stack'])
        self.assertEqual((result.returncode, result.stdout), (2, ''), result.stderr)
        self.assertIn('BLOCKED', result.stderr)

    @each_shell
    def test_failed_count_blocks_instead_of_selecting_a_model(self, argv):
        result = self.trigger(argv, ['bin/**'], ['bin/check-stack'], reviews_json='not json')
        self.assertEqual((result.returncode, result.stdout), (2, ''), result.stderr)
        self.assertIn('BLOCKED', result.stderr)

    def test_preflight_renders_each_glob_in_single_quotes(self):
        line = re.search(r'^ESCALATE_PATHS=\(.*$', fence('ESCALATED_MODEL='), re.M).group()
        self.assertIn('single quotes', line)


class LedgerKeyTests(ShellCase):
    def key(self, argv, **values):
        ledger = self.root / 'ledger'
        ledger.write_text('abc123\t-|handle the empty case\n')
        script = assignments(LEDGER=ledger, TITLE='Handle the empty case.', **values)
        script += fence('key() {')
        script += 'hit=$?\nprintf "%s\\n" "$K" "$hit"\n'
        env = {key: value for key, value in os.environ.items() if key != 'FINDING_PATH'}
        result = subprocess.run([*argv, '-c', script], cwd=self.root, env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.split('\n')[:-1]

    @each_shell
    def test_finding_without_a_path_keys_on_a_dash(self, argv):
        self.assertEqual(self.key(argv), ['-|handle the empty case', '0'])

    @each_shell
    def test_same_title_in_another_file_is_a_new_finding(self, argv):
        self.assertEqual(self.key(argv, FINDING_PATH='a.py'), ['a.py|handle the empty case', '1'])


class FirstMatchingPathTests(unittest.TestCase):
    def test_fnmatch_rules(self):
        for glob, path, matches in [('bin/**', 'bin/check-stack', True),
                                    ('bin/*', 'bin/sub/tool', True),
                                    ('src/*.py', 'src/deep/module.py', True),
                                    ('bin/?', 'bin/x', True),
                                    ('bin/[ab]', 'bin/c', False),
                                    ('bin/**', 'binary', False),
                                    ('BIN/*', 'bin/x', False)]:
            with self.subTest(glob=glob, path=path):
                self.assertEqual(rt.first_matching_path([path], [glob]), path if matches else None)

    def test_first_path_in_file_order_and_no_globs(self):
        self.assertEqual(rt.first_matching_path(['a', 'b'], ['b', 'a']), 'a')
        self.assertIsNone(rt.first_matching_path(['a'], []))

    def run_cli(self, directory, *globs, paths='README.md\n\nbin/tool\n'):
        file = Path(directory) / 'paths.txt'
        if paths is not None:
            file.write_text(paths)
        return subprocess.run([sys.executable, str(BIN / 'first-matching-path'),
                               '--paths', str(file), '--', *globs],
                              capture_output=True, text=True)

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as directory:
            for globs, expected in [(['bin/*'], 'bin/tool\n'), (['docs/*'], ''), ([], ''),
                                    (['-odd', 'README*'], 'README.md\n')]:
                with self.subTest(globs=globs):
                    result = self.run_cli(directory, *globs)
                    self.assertEqual((result.returncode, result.stdout), (0, expected), result.stderr)

    def test_unreadable_path_list_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli(directory, 'bin/*', paths=None)
            self.assertEqual((result.returncode, result.stdout), (2, ''))
            self.assertIn('BLOCKED', result.stderr)


if __name__ == '__main__':
    unittest.main()
