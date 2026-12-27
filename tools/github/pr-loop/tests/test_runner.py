import json
import hashlib
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_route import HEAD, commit, pr, route, review, rt

BIN = Path(__file__).resolve().parents[1] / 'bin'
FAKE = Path(__file__).with_name('fake_cli.py').read_text()
SESSION = '01a1d23a-9629-7140-ba62-31b523963ec6'  # the fixture CLI's session id


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repository with spaces'; self.repo.mkdir()
        self.fake = self.root / 'fake'; self.fake.mkdir()
        for tool in ['git', 'gh', 'claude', 'codex', 'agy']:
            p = self.fake / tool
            p.write_text('#!' + sys.executable + '\n' + FAKE.split('\n', 1)[1])
            p.chmod(0o755)
        self.skill = self.root / 'canonical skill.md'
        self.skill.write_text('review only')
        self.tmp = self.root / 'tmp'; self.tmp.mkdir()
        self.codex_home = self.root / 'codex home'
        self.claude_home = self.root / 'claude home'
        self.env = dict(os.environ, PATH=str(self.fake), REVIEW_FAKE_STATE=str(self.root / 'state.json'),
                        GITHUB_TOKEN='ambient-wrong-token', GH_TOKEN='ambient-wrong-token',
                        TMPDIR=str(self.tmp), CODEX_HOME=str(self.codex_home),
                        CLAUDE_CONFIG_DIR=str(self.claude_home))

    def invoke(self, engine='Codex', mode='', reuse=False, extra=None, modify=None, host=None,
               requested_reviewer=None):
        value = route(engine, requested_reviewer=requested_reviewer)
        reviewer_engine = value['reviewer_engine']
        state = dict(route=value, commits=[commit(engine)], pr=pr(),
                     reviews=[review(reviewer_engine, value['reviewer'])], skill=str(self.skill),
                     calls=[], mode=mode, reuse=reuse)
        other, = rt.ENGINES - {value['implementer_engine'], reviewer_engine}
        state.update(extra_cli='agy' if other == 'antigravity' else other,
                     additional=review(other, value['reviewer'], id=124))
        if modify:
            modify(state)
        (self.root / 'state.json').write_text(json.dumps(state))
        route_file = self.root / 'route.json'; route_file.write_text(json.dumps(value))
        args = [sys.executable, str(BIN / 'run-review'), '--repo-root', str(self.repo),
                '--owner-repo', 'example/repo', '--pr', '16', '--head', HEAD,
                '--route', str(route_file), '--skill', str(self.skill),
                '--model', {'claude': 'sonnet', 'codex': 'gpt-6.3-astra',
                            'antigravity': 'Gemini 4 Neon (High)'}[reviewer_engine],
                '--effort', 'high', '--report-dir', str(self.root / 'reports')]
        env = self.env.copy()
        for marker in rt.HOST_MARKERS:
            env.pop(marker, None)
        host = engine.lower() if host is None else host
        if host == 'codex':
            env['CODEX_SESSION_ID'] = 'fake-session'
            env['CODEX_THREAD_ID'] = 'fake-thread'
        elif host == 'claude':
            env['CLAUDE_CODE_CHILD_SESSION'] = '1'
        elif host == 'antigravity':
            env['ANTIGRAVITY_CONVERSATION_ID'] = 'fixture'
        elif host == 'ambiguous':
            env['CODEX_SESSION_ID'] = 'fake-session'
            env['CLAUDE_CODE_CHILD_SESSION'] = '1'
        result = subprocess.run(args + (extra or []), env=env, capture_output=True, text=True,
                                stdin=subprocess.DEVNULL, timeout=15)
        state = json.loads((self.root / 'state.json').read_text())
        self.assertNotIn('fixture-secret', result.stdout + result.stderr)
        return result, json.loads(result.stdout), state

    def assert_blocked(self, result, report):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(report['status'], 'BLOCKED')

    def scratches(self):
        return sorted(self.tmp.glob('review-scratch-*'))

    def test_claude_review_of_codex_implementation(self):
        result, report, state = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report['status'], 'REVIEW_CLEAR')
        self.assertEqual(report['engine'], 'claude')
        launches = [c for c in state['calls'] if c['name'] == 'claude' and '--print' in c['args']]
        self.assertEqual(len(launches), 1)
        self.assertEqual(launches[0]['cwd'], str(self.repo.resolve()))
        self.assertFalse(launches[0]['has_other_token'])
        self.assertEqual(json.loads((self.root / 'reports/report.txt').read_text())['type'], 'result')

    def test_codex_review_of_claude_implementation(self):
        result, report, state = self.invoke('Claude', extra=['--fast'])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report['engine'], 'codex')
        launches = [c for c in state['calls'] if c['name'] == 'codex' and '-o' in c['args']]
        self.assertEqual(len(launches), 1)
        args = launches[0]['args']
        self.assertEqual(args[args.index('-m') + 1], 'gpt-6.3-astra')
        self.assertIn('model_reasoning_effort=high', args)
        self.assertIn('service_tier="fast"', args)
        self.assertEqual(json.loads((self.root / 'reports/report.txt').read_text())['status'], 'REVIEW_SUBMITTED')

    def pair(self, state):
        state.update(extra_cli='agy', additional=review(
            'antigravity', state['route']['reviewer'], id=124,
            body='1. **[P1] Check bound** — `a.py:10`'))
        state['comments'] = [dict(pull_request_review_id=124, path='b.py', body='[P2] Check bound')]

    def test_single_reviewer_without_agy(self):
        (self.fake / 'agy').unlink()
        result, report, state = self.invoke('Claude')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(report['engine'], 'codex')
        self.assertNotIn('reviews', report)
        self.assertFalse(any(c['name'] == 'agy' for c in state['calls']))

    def test_default_skips_signed_out_or_incompatible_agy(self):
        for mode in ('unauthenticated', 'unsupported'):
            result, report, state = self.invoke('Claude', extra=['--report-dir', str(self.root / mode)],
                modify=lambda s: s.update(cli_modes={'agy': mode}))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(report['engine'], 'codex')
            self.assertIn('antigravity', report['unavailable_reviewers'])
            self.assertFalse(any('-p' in c['args'] for c in state['calls']))
            self.assertFalse(any(c['has_expected_token'] for c in state['calls'] if c['name'] == 'agy'))

    def test_default_can_run_with_neon_alone(self):
        (self.fake / 'codex').unlink()
        result, report, state = self.invoke('Claude', modify=self.pair,
            extra=['--fast', '--also-model', 'neon-pin', '--also-effort', 'medium'])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((report['engine'], report['review_id'], report['status']),
                         ('antigravity', 124, 'FINDINGS'))
        self.assertIn('codex', report['unavailable_reviewers'])
        launches = [c for c in state['calls'] if c['review_scratch']]
        self.assertEqual([c['name'] for c in launches], ['agy'])
        self.assertIn('neon-pin', launches[0]['args'])
        self.assertNotIn('service_tier="fast"', launches[0]['args'])

    def test_default_skips_signed_out_primary_without_using_implementer(self):
        result, report, state = self.invoke('Claude', modify=lambda s: s.update(
            cli_modes={'codex': 'unauthenticated'}))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(report['engine'], 'antigravity')
        self.assertIn('codex login status', report['unavailable_reviewers']['codex'])
        self.assertFalse(any(c['name'] == 'claude' or '-o' in c['args'] for c in state['calls']))

    def test_default_reuses_one_existing_proof_from_either_engine_without_probes(self):
        for engine in ('codex', 'antigravity'):
            result, report, state = self.invoke('Claude', reuse=True,
                modify=lambda s: s.update(reviews=[review(engine, 'review-bot')]),
                extra=['--report-dir', str(self.root / engine)])
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual((report['engine'], report['reused']), (engine, True))
            self.assertTrue(all(c['name'] == 'gh' for c in state['calls']))

    def test_single_reviewer_does_not_probe_second_cli(self):
        result, report, state = self.invoke('Claude', extra=['--single-reviewer'])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn('reviews', report)
        self.assertFalse(any(c['name'] == 'agy' for c in state['calls']))

    def test_default_followup_only_launches_one_even_with_both_installed(self):
        previous = 'b' * 40

        def prior(state):
            past = review('antigravity', 'review-bot', id=98, commit_id=previous)
            past['body'] = past['body'].replace(HEAD, past['commit_id'])
            state['history'] = [past]
        for missing in (False, True):
            if missing:
                (self.fake / 'codex').unlink()
            result, report, state = self.invoke('Claude', modify=prior,
                extra=['--report-dir', str(self.root / str(missing)),
                       '--review-round', '2', '--prev-reviewed-head', previous])
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(report['engine'], 'antigravity' if missing else 'codex')
            launches = [c for c in state['calls'] if c['review_scratch']]
            self.assertEqual(len(launches), 1)
            prompt = launches[0]['args'][-1]
            self.assertIn('Round 2', prompt)
            self.assertIn('Verify prior fixes', prompt)
            self.assertIn(f'audit only the incremental fix diff {previous}..{HEAD} for regressions', prompt)
            self.assertIn('Do not run fresh adversarial fuzzing on untouched lines', prompt)

    def test_invalid_followup_scope_blocks_before_commands(self):
        for args, flag in (
            (['--review-round', '0'], '--review-round'),
            (['--review-round', '2'], '--prev-reviewed-head'),
            (['--review-round', '3', '--prev-reviewed-head', 'short'], '--prev-reviewed-head'),
            (['--review-round', '2', '--prev-reviewed-head', HEAD], '--prev-reviewed-head'),
        ):
            with self.subTest(args=args):
                result, report, state = self.invoke(extra=args)
                self.assert_blocked(result, report)
                self.assertIn(flag, report['reason'])
                self.assertEqual(state['calls'], [])

    def test_auto_discovery_never_hides_a_failed_launch_or_changed_proof(self):
        for mode in ('nonzero', 'primary-dismissed', 'moved-during-extra', 'wrong-report-id'):
            result, report, state = self.invoke('Claude', extra=['--report-dir', str(self.root / mode)],
                modify=lambda s: s.update(cli_modes={'agy': mode}))
            self.assert_blocked(result, report)
            self.assertEqual(report['completed_review'], 123)
            self.assertEqual(report['failed_engine'], 'antigravity')

    def test_default_pair_combines_findings_and_keeps_per_engine_proofs(self):
        def two(state):
            self.pair(state)
            state['reviews'] = [review('codex', 'review-bot', '1. **[P3] Check   BOUND.** — `a.py:2`')]
        result, report, state = self.invoke('Claude', extra=['--fast'], modify=two)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((report['review_id'], report['status']), (123, 'FINDINGS'))
        self.assertEqual([(r['engine'], r['review_id'], r['status']) for r in report['reviews']],
                         [('codex', 123, 'REVIEW_CLEAR'), ('antigravity', 124, 'FINDINGS')])
        self.assertEqual([(f['path'], f['priority']) for f in report['findings']], [('a.py', 1), ('b.py', 2)])
        launches = [c for c in state['calls'] if c['review_scratch']]
        self.assertEqual([c['name'] for c in launches], ['codex', 'agy'])
        for launch in launches:
            self.assertNotIn('Follow-up scope fence', launch['args'][-1])
        self.assertEqual(len({c['review_scratch'] for c in launches}), 2)
        self.assertTrue(all(c['has_expected_token'] and not c['host_markers'] for c in launches))
        self.assertIn('service_tier="fast"', launches[0]['args'])
        self.assertEqual(launches[1]['args'][:-1], ['--output-format', 'json', '--model',
                                                    'gemini-4-neon-high', '--effort', 'high', '-p'])
        self.assertIn('"requested_reviewer": "antigravity"', launches[1]['args'][-1])
        self.assertEqual(self.scratches(), [])
        for path in ['reports', 'reports/antigravity']:
            self.assertTrue((self.root / path / 'report.txt').is_file())

    def test_extra_reuses_primary_and_respects_distinct_model_settings(self):
        result, report, state = self.invoke('Claude', reuse=True, modify=self.pair,
            extra=['--also-review-with', 'antigravity', '--also-model', 'project-alias',
                   '--also-effort', 'medium'])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse(report['reused'])
        self.assertEqual([r['reused'] for r in report['reviews']], [True, False])
        self.assertFalse(any(c['name'] == 'codex' for c in state['calls']))
        self.assertIn('project-alias', next(c['args'] for c in state['calls'] if '-p' in c['args']))

    def test_two_existing_reviews_need_neither_cli_even_on_unflagged_resume(self):
        def both(state):
            self.pair(state)
            state['reviews'].append(state['additional'])
            # The branch returned to its first head after a later review.
            later = review('codex', 'review-bot', id=125, commit_id='b' * 40)
            later['body'] = later['body'].replace(HEAD, later['commit_id'])
            state['history'] = [later]
        for cli in ['agy', 'codex']:
            (self.fake / cli).unlink()
        for args in [[], ['--also-review-with', 'antigravity']]:
            result, report, state = self.invoke('Claude', reuse=True, modify=both,
                extra=args + ['--report-dir', str(self.root / str(len(args)))])
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertTrue(report['reused'])
            self.assertEqual(report['status'], 'FINDINGS')
            self.assertEqual(len(report['reviews']), 2)
            self.assertFalse(any(c['name'] in ('claude', 'agy', 'codex') for c in state['calls']))

    def test_followup_skips_extra_across_invocations_and_engines(self):
        (self.fake / 'agy').unlink()
        def prior(state):
            past = review('antigravity', 'review-bot', id=98, commit_id='b' * 40)
            past['body'] = past['body'].replace(HEAD, past['commit_id'])
            state['history'] = [past]
        result, report, state = self.invoke('Claude', modify=prior,
            extra=['--also-review-with', 'antigravity'])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn('reviews', report)
        self.assertFalse(any(c['name'] == 'agy' for c in state['calls']))

    def test_extra_must_be_distinct_and_compatible(self):
        for i, args in enumerate([['--also-review-with', 'claude'], ['--also-review-with', 'codex'],
                                  ['--also-review-with', 'antigravity'] * 2, ['--also-fast'],
                                  ['--also-review-with', 'antigravity', '--single-reviewer'],
                                  ['--also-review-with', 'antigravity', '--also-fast']]):
            result, report, state = self.invoke('Claude',
                extra=args + ['--report-dir', str(self.root / str(i))])
            self.assert_blocked(result, report)
            self.assertEqual(state['calls'], [])

    def test_requested_extra_cannot_silently_disappear(self):
        (self.fake / 'agy').unlink()
        result, report, _ = self.invoke('Claude', reuse=True, extra=['--also-review-with', 'antigravity'])
        self.assert_blocked(result, report)
        self.assertEqual(report['completed_review'], 123)
        self.assertIn('missing reviewer CLI: agy', report['reason'])

    def test_pair_requires_both_proofs_on_same_head(self):
        for mode in ('unauthenticated', 'agy-denied', 'primary-dismissed', 'moved-during-extra'):
            result, report, _ = self.invoke('Claude', mode=mode, reuse=True, modify=self.pair,
                extra=['--also-review-with', 'antigravity', '--report-dir', str(self.root / mode)])
            self.assert_blocked(result, report)

    def test_codex_can_be_the_extra_without_changing_primary_or_accounts(self):
        def with_codex(state):
            state.update(extra_cli='codex', additional=review('codex', 'review-bot', id=124))
        result, report, state = self.invoke('Claude', requested_reviewer='antigravity', modify=with_codex,
            extra=['--also-review-with', 'codex', '--also-model', 'astra-pin',
                   '--also-effort', 'xhigh', '--also-fast'])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual([r['engine'] for r in report['reviews']], ['antigravity', 'codex'])
        agy, codex = [c['args'] for c in state['calls'] if c['review_scratch']]
        self.assertIn('gemini-4-neon-high', agy)
        self.assertIn('astra-pin', codex)
        self.assertIn('model_reasoning_effort=xhigh', codex)
        self.assertIn('service_tier="fast"', codex)
        self.assertTrue(all(r['reviewer'] == 'review-bot' for r in report['reviews']))

    def test_pair_is_not_tied_to_agy(self):
        def with_claude(state):
            state.update(extra_cli='claude', additional=review('claude', 'review-bot', id=124))
        result, report, state = self.invoke('Antigravity', modify=with_claude)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual([r['engine'] for r in report['reviews']], ['codex', 'claude'])
        self.assertEqual(report['status'], 'REVIEW_CLEAR')
        self.assertFalse(any(c['name'] == 'agy' for c in state['calls']))

    def assert_isolated_reviewer_host(self, implementation, reviewer, marker):
        result, report, state = self.invoke(implementation)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report['engine'], reviewer)
        launch = next(c for c in state['calls'] if c['name'] == reviewer
                      and ('-o' in c['args'] or '--print' in c['args']))
        self.assertEqual(launch['host_markers'], {})
        # The reviewer CLI establishes its own marker before running tools.
        child_env = dict(launch['host_markers'], **{marker: '1'})
        self.assertEqual(rt.invoking_host(child_env), reviewer)

    def test_codex_reviewer_does_not_inherit_claude_host(self):
        self.assert_isolated_reviewer_host('Claude', 'codex', 'CODEX_THREAD_ID')

    def test_claude_reviewer_does_not_inherit_codex_host(self):
        self.assert_isolated_reviewer_host('Codex', 'claude', 'CLAUDE_CODE_CHILD_SESSION')

    def test_codex_reviewer_does_not_inherit_antigravity_host(self):
        self.assert_isolated_reviewer_host('Antigravity', 'codex', 'CODEX_THREAD_ID')

    def test_agy_review_of_codex_implementation(self):
        result, report, state = self.invoke(requested_reviewer='antigravity')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((report['engine'], report['reviewer'], report['head']),
                         ('antigravity', 'build-bot', HEAD))
        self.assertEqual(report['submitted_at'], state['reviews'][0]['submitted_at'])
        calls = [c for c in state['calls'] if c['name'] == 'agy']
        self.assertEqual([c['args'] for c in calls[:-1]], [['--help'], ['--version'], ['login', '--status']])
        self.assertFalse(any(c['host_markers'] for c in calls))
        self.assertFalse(any(c['has_expected_token'] for c in calls[:-1]))
        launch = calls[-1]
        self.assertTrue(launch['has_expected_token'])
        self.assertEqual(launch['cwd'], str(self.repo.resolve()))
        self.assertEqual(launch['args'][:-1], ['--output-format', 'json', '--model', 'gemini-4-neon-high',
                                               '--effort', 'high', '-p'])
        self.assertIn('**Review performed by Antigravity.**', launch['args'][-1])
        self.assertIn(f'<!-- antigravity-review head:{HEAD} -->', launch['args'][-1])
        self.assertEqual(self.scratches(), [])

    def test_agy_help_on_stdout_is_also_supported(self):
        result, report, _ = self.invoke(requested_reviewer='antigravity', mode='help-stdout')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(report['status'], 'REVIEW_CLEAR')

    def test_agy_headless_denial_with_success_and_no_response(self):
        result, report, _ = self.invoke(requested_reviewer='antigravity', mode='agy-denied')
        self.assert_blocked(result, report)
        self.assertIn('Antigravity tool permission denied', report['reason'])
        self.assertEqual(report['reviewer_session']['id'], SESSION)

    def test_agy_reuse_without_cli_or_login_verifies_attribution(self):
        (self.fake / 'agy').unlink()
        result, report, state = self.invoke(requested_reviewer='antigravity', reuse=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(report['reused'])
        self.assertEqual(report['submitted_at'], state['reviews'][0]['submitted_at'])
        self.assertFalse(any(c['name'] in ('agy', 'claude', 'codex') for c in state['calls']))
        def false_label(state):
            item = state['reviews'][0]
            item['body'] = item['body'].replace('Antigravity', 'Claude')
        result, report, _ = self.invoke(requested_reviewer='antigravity', reuse=True, modify=false_label,
                                        extra=['--report-dir', str(self.root / 'invalid')])
        self.assert_blocked(result, report)
        self.assertIn('attribution', report['reason'])

    def test_missing_agy_blocks_without_fallback_or_cross_engine_reuse(self):
        (self.fake / 'agy').unlink()
        result, report, state = self.invoke(requested_reviewer='antigravity', reuse=True,
                                            modify=lambda s: s.update(reviews=[review('claude')]))
        self.assert_blocked(result, report)
        self.assertIn('missing reviewer CLI: agy', report['reason'])
        self.assertFalse(any(c['name'] in ('claude', 'codex') for c in state['calls']))

    def test_agy_unsupported_or_signed_out_never_launches(self):
        for mode in ('unauthenticated', 'unsupported'):
            result, report, state = self.invoke(requested_reviewer='antigravity', mode=mode,
                                                extra=['--report-dir', str(self.root / mode)])
            self.assert_blocked(result, report)
            self.assertFalse(any(c['name'] in ('claude', 'codex') or '-p' in c['args']
                                 for c in state['calls']))

    def test_agy_failure_and_structured_diagnostics(self):
        for mode in ('nonzero', 'structured-blocked', 'error-envelope', 'malformed', 'edited', 'no-review'):
            with self.subTest(mode=mode):
                folder = self.root / mode
                result, report, _ = self.invoke(requested_reviewer='antigravity', mode=mode,
                                                extra=['--report-dir', str(folder)])
                self.assert_blocked(result, report)
                for path in folder.glob('*.txt'):
                    self.assertNotIn('fixture-secret', path.read_text())
                if mode == 'structured-blocked':
                    self.assertIn('[REDACTED]', report['reason'])
                    self.assertEqual(report['reviewer_session'], dict(engine='antigravity', id=SESSION, log=None))
                if mode == 'edited':
                    self.assertIn('changed implementation state', report['reason'])

    def test_reuse_needs_no_cli_or_auth(self):
        (self.fake / 'claude').unlink()
        result, report, state = self.invoke(reuse=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(report['reused'])
        self.assertFalse(any(c['name'] == 'claude' for c in state['calls']))

    def test_watch_status_cannot_interrupt_either_reviewer(self):
        self.env['KSTACK_STATE'] = str(self.root)
        run = 'd' * 32
        record = self.root / 'pr-loop/watch/example/repo/16' / (run + '.json')
        record.parent.mkdir(parents=True)
        for i, previous in enumerate(([1], {'stage': [], 'round': 1})):
            with self.subTest(previous=previous):
                record.write_text(json.dumps(previous))
                result, report, _ = self.invoke('Claude', extra=[
                    '--watch-loop', run, str(os.getpid()), '1', '2', 'false',
                    '--review-slots', '1', '--slot-state', str(self.root),
                    '--report-dir', str(self.root / f'watch-{i}')])
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual([r['engine'] for r in report['reviews']], ['codex', 'antigravity'])
                self.assertIn('Could not publish local loop status', result.stderr)

    def test_review_permit_is_held_only_for_paid_process(self):
        value = route('Codex')
        key = hashlib.sha256(value['reviewer'].casefold().encode()).hexdigest()
        slot = self.root / 'slots' / ('review-claude-' + key) / '0'
        result, report, _ = self.invoke(mode='check-slot',
            extra=['--single-reviewer', '--review-slots', '1', '--slot-state', str(self.root)],
            modify=lambda s: s.update(slot_file=str(slot)))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertGreaterEqual(report['timing']['slot_wait_seconds'], 0)
        self.assertGreater(report['timing']['reviewer_process_seconds'], 0)
        with slot.open('a+') as released:
            fcntl.flock(released, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_review_found_after_wait_avoids_second_charge(self):
        result, report, state = self.invoke(mode='reuse-after-wait',
            extra=['--review-slots', '1', '--slot-state', str(self.root)])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(report['reused'])
        self.assertFalse(any('--print' in c['args'] for c in state['calls']))

    def test_other_reviewer_submits_while_waiting(self):
        for i, flags in enumerate([[], ['--single-reviewer']]):
            result, report, state = self.invoke('Claude', mode='reuse-after-wait',
                extra=flags + ['--review-slots', '1', '--slot-state', str(self.root),
                               '--report-dir', str(self.root / f'wait-{i}')],
                modify=lambda s: s.update(reviews=[review('antigravity', 'review-bot', id=125)]))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertTrue(report['reused'])
            self.assertEqual((report['engine'], report['review_id']), ('antigravity', 125))
            self.assertFalse(any(c['review_scratch'] for c in state['calls']))

    def test_invalid_review_limit_never_launches(self):
        result, report, state = self.invoke(extra=['--review-slots', '0', '--slot-state', str(self.root)])
        self.assert_blocked(result, report)
        self.assertFalse(any('--print' in c['args'] for c in state['calls']))

    def test_slot_wait_expiry_is_retryable_and_does_not_launch(self):
        (self.fake / 'agy').unlink()
        value = route('Codex')
        key = hashlib.sha256(value['reviewer'].casefold().encode()).hexdigest()
        slot = self.root / 'slots' / ('review-claude-' + key) / '0'
        slot.parent.mkdir(parents=True)
        (slot.parent / 'limit.json').write_text('1')
        with slot.open('a+') as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            result, report, state = self.invoke(extra=[
                '--review-slots', '1', '--slot-state', str(self.root),
                '--slot-wait', '0'])
        self.assertEqual(result.returncode, 75)
        self.assertEqual(report['status'], 'SLOT_WAIT_TIMEOUT')
        self.assertFalse(any('--print' in c['args'] for c in state['calls']))

    def test_optional_slot_expiry_keeps_the_completed_review(self):
        key = hashlib.sha256(b'review-bot').hexdigest()
        slot = self.root / 'slots' / ('review-antigravity-' + key) / '0'
        slot.parent.mkdir(parents=True)
        with slot.open('a+') as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            result, report, state = self.invoke('Claude', extra=[
                '--review-slots', '1', '--slot-state', str(self.root), '--slot-wait', '0'])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(report['review_id'], 123)
        self.assertIn('antigravity', report['unavailable_reviewers'])
        self.assertFalse(any('-p' in c['args'] for c in state['calls']))

    def test_extra_slot_timeout_reports_completed_primary(self):
        key = hashlib.sha256(b'review-bot').hexdigest()
        slot = self.root / 'slots' / ('review-antigravity-' + key) / '0'
        slot.parent.mkdir(parents=True)
        (slot.parent / 'limit.json').write_text('1')
        with slot.open('a+') as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            result, report, state = self.invoke('Claude', extra=[
                '--also-review-with', 'antigravity', '--review-slots', '1',
                '--slot-state', str(self.root), '--slot-wait', '0'])
        self.assertEqual(result.returncode, 75, result.stdout)
        self.assertEqual(report['completed_review'], 123)
        self.assertFalse(report['completed_reused'])
        self.assertEqual(report['failed_engine'], 'antigravity')
        self.assertFalse(any('-p' in c['args'] for c in state['calls']))

    def test_checkout_move_after_wait_blocks_before_paid_process(self):
        result, report, state = self.invoke(mode='checkout-moved-before-review',
            extra=['--review-slots', '1', '--slot-state', str(self.root)])
        self.assert_blocked(result, report)
        self.assertFalse(any('--print' in c['args'] for c in state['calls']))

    def test_wrong_host_blocks_before_commands(self):
        result, report, state = self.invoke(host='claude')
        self.assert_blocked(result, report)
        self.assertEqual(state['calls'], [])

    def test_missing_or_ambiguous_host_blocks_before_commands(self):
        for host in ('none', 'ambiguous'):
            result, report, state = self.invoke(host=host)
            self.assert_blocked(result, report)
            self.assertEqual(state['calls'], [])

    def test_no_available_reviewer_blocks(self):
        (self.fake / 'agy').unlink()
        (self.fake / 'claude').unlink()
        result, report, _ = self.invoke()
        self.assert_blocked(result, report)
        self.assertIn('missing reviewer CLI', report['reason'])

    def test_unsupported_cli(self):
        result, report, state = self.invoke(mode='unsupported')
        self.assert_blocked(result, report)
        self.assertFalse(any('--print' in c['args'] for c in state['calls']))

    def test_auth_required(self):
        result, report, state = self.invoke(mode='unauthenticated')
        self.assert_blocked(result, report)
        self.assertFalse(any('--print' in c['args'] for c in state['calls']))

    def test_wrong_identity(self):
        result, report, state = self.invoke(mode='wrong-token')
        self.assert_blocked(result, report)
        self.assertFalse(any('--print' in c['args'] for c in state['calls']))

    def test_nonzero_exit_does_not_leak_stderr(self):
        result, report, _ = self.invoke(mode='nonzero')
        self.assert_blocked(result, report)
        # Kept privately for diagnosis, with the credential redacted.
        self.assertEqual((self.root / 'reports/reviewer.stderr.txt').read_text(), '[REDACTED]\n')
        self.assertNotIn('reviewer_scratch', report)  # nothing in it, so it is removed
        self.assertEqual(self.scratches(), [])

    def test_unwritable_diagnostics_do_not_block_verification(self):
        result, report, _ = self.invoke('Claude', mode='unwritable-diagnostics')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report['status'], 'REVIEW_CLEAR')
        self.assertEqual(report['review_id'], 123)
        self.assertIn('reviewer diagnostics not saved: reviewer.stdout.txt', result.stderr)
        self.assertIn(SESSION, (self.root / 'reports/reviewer.stderr.txt').read_text())
        self.assertEqual(self.scratches(), [])

    def test_unwritable_report_preserves_posted_review_and_scratch(self):
        report_path = self.root / 'reports' / 'report.txt'
        result, report, _ = self.invoke(mode='unwritable-report',
                                        modify=lambda state: state.update(report_path=str(report_path)))
        self.assert_blocked(result, report)
        self.assertIn('cannot read or save the captured reviewer report', report['reason'])
        self.assertEqual(report['submitted_review'], 123)
        self.assertEqual(report['reviewer_session']['id'], SESSION)
        self.assertTrue((Path(report['reviewer_scratch']) / 'review.json').is_file())

    def assert_scratch_owned_by_runner(self, implementation, reviewer, flag):
        result, report, state = self.invoke(implementation)
        self.assertEqual(result.returncode, 0, result.stderr)
        launch = next(c for c in state['calls'] if c['name'] == reviewer and flag in c['args'])
        scratch = Path(launch['review_scratch'])
        self.assertEqual(scratch.parent, self.tmp.resolve())
        self.assertIn(str(scratch), launch['args'][-1])
        # The reviewer left a payload and a read-only checkout; the runner removed both.
        self.assertFalse(scratch.exists())
        self.assertEqual(self.scratches(), [])
        self.assertNotIn('reviewer_scratch', report)

    def test_runner_removes_codex_reviewer_scratch(self):
        self.assert_scratch_owned_by_runner('Claude', 'codex', '-o')

    def test_runner_removes_claude_reviewer_scratch(self):
        self.assert_scratch_owned_by_runner('Codex', 'claude', '--print')

    def test_scratch_inside_repository_blocks_before_commands(self):
        inside = self.repo / 'tmp'; inside.mkdir()
        self.env['TMPDIR'] = str(inside)
        result, report, state = self.invoke()
        self.assert_blocked(result, report)
        self.assertIn('scratch must live outside the repository', report['reason'])
        self.assertEqual(state['calls'], [])
        self.assertEqual(list(inside.iterdir()), [])

    def test_failure_after_post_names_the_review_and_keeps_scratch(self):
        # A reviewer can post and then fail: a refused cleanup command, a BLOCKED
        # report, a denial, a crash or a timeout. The round stays BLOCKED, but its
        # posted review is named and the next run at this head reuses it unpaid.
        cases = [('Claude', 'blocked-report', []), ('Codex', 'denied', []),
                 ('Claude', 'posted-then-crash', []), ('Codex', 'posted-then-crash', []),
                 ('Claude', 'hang', ['--timeout', '1'])]
        for number, (implementation, mode, extra) in enumerate(cases):
            with self.subTest(mode=mode, implementation=implementation):
                reports = ['--report-dir', str(self.root / f'reports-{number}')]
                result, report, _ = self.invoke(implementation, mode=mode, extra=extra + reports)
                self.assert_blocked(result, report)
                self.assertEqual(report['submitted_review'], 123)
                self.assertIn('GitHub holds verified review 123 at this head', report['reason'])
                scratch = Path(report['reviewer_scratch'])
                self.assertEqual(scratch.parent, self.tmp.resolve())
                self.assertTrue((scratch / 'review.json').is_file())
                rerun, reused, state = self.invoke(
                    implementation, extra=['--report-dir', str(self.root / f'rerun-{number}')],
                    modify=lambda s: s.update(posted=True))
                self.assertEqual(rerun.returncode, 0, rerun.stderr)
                self.assertTrue(reused['reused'])
                self.assertEqual(reused['review_id'], 123)
                self.assertFalse(any('-o' in c['args'] or '--print' in c['args']
                                     for c in state['calls']))
        self.assertIn('timed out', report['reason'])

    def test_blocked_round_points_at_codex_session_log(self):
        log = self.codex_home / 'sessions/2026/11/13' / f'rollout-2026-11-13T01-06-58-{SESSION}.jsonl'
        log.parent.mkdir(parents=True); log.write_text('{}\n')
        result, report, _ = self.invoke('Claude', mode='posted-then-crash')
        self.assert_blocked(result, report)
        self.assertEqual(report['reviewer_session'], {'engine': 'codex', 'id': SESSION, 'log': str(log)})
        stderr = (self.root / 'reports/reviewer.stderr.txt').read_text()
        self.assertIn('session id: ' + SESSION, stderr)
        self.assertIn('[REDACTED]', stderr)
        self.assertNotIn('fixture-secret', stderr)

    def test_blocked_round_points_at_claude_session_log(self):
        log = self.claude_home / 'projects/-fixture-repository' / f'{SESSION}.jsonl'
        log.parent.mkdir(parents=True); log.write_text('{}\n')
        result, report, _ = self.invoke(mode='denied')
        self.assert_blocked(result, report)
        self.assertIn('Claude tool permission denied: Bash', report['reason'])
        self.assertEqual(report['reviewer_session'], {'engine': 'claude', 'id': SESSION, 'log': str(log)})

    def test_session_pointer_without_log_keeps_the_id(self):
        result, report, _ = self.invoke('Claude', mode='posted-then-crash')
        self.assertEqual(report['reviewer_session'], {'engine': 'codex', 'id': SESSION, 'log': None})

    def test_remove_tree_clears_read_only_dirs_without_following_links(self):
        tree = self.root / 'scratch'
        (tree / 'checkout/sub').mkdir(parents=True)
        (tree / 'checkout/sub/proof.py').write_text('x')
        outside = self.root / 'outside'; outside.mkdir()
        (outside / 'keep').write_text('k')
        outside.chmod(0o500)
        self.addCleanup(outside.chmod, 0o700)
        (tree / 'link').symlink_to(outside, target_is_directory=True)
        (tree / 'checkout/sub').chmod(0o555)
        (tree / 'checkout').chmod(0o555)
        self.assertTrue(rt.remove_tree(tree))
        self.assertFalse(os.path.lexists(tree))
        self.assertTrue((outside / 'keep').is_file())
        self.assertEqual(outside.stat().st_mode & 0o777, 0o500)

    def test_remove_tree_leaves_scratch_root_symlink_target_untouched(self):
        outside = self.root / 'outside'
        child = outside / 'child'
        child.mkdir(parents=True)
        child.chmod(0o755)
        tree = self.root / 'scratch'
        tree.symlink_to(outside, target_is_directory=True)

        self.assertFalse(rt.remove_tree(tree))
        self.assertTrue(tree.is_symlink())
        self.assertEqual(child.stat().st_mode & 0o777, 0o755)

    def test_cli_success_without_review_blocks(self):
        result, report, _ = self.invoke(mode='no-review')
        self.assert_blocked(result, report)

    def test_permission_denial_blocks_even_if_review_exists(self):
        result, report, _ = self.invoke(mode='denied')
        self.assert_blocked(result, report)
        self.assertIn('Claude tool permission denied: Bash', report['reason'])

    def assert_probe_rule_in_prompt(self, implementation, reviewer, flag):
        result, report, state = self.invoke(implementation)
        self.assertEqual(result.returncode, 0, result.stderr)
        launch = next(c for c in state['calls'] if c['name'] == reviewer and flag in c['args'])
        prompt = launch['args'][-1]
        # Required steps still block; a denied optional probe is stated, not BLOCKED.
        self.assertIn('A denied required step (identity, GitHub reads or review submission, '
                      'the diff, gates.test or the project proof gate), absent evidence or a '
                      'moved head means BLOCKED.', prompt)
        self.assertIn('Any other check is an optional runtime probe (a browser, a GUI app, '
                      'Computer Use, a process listing such as ps); a denied one is not BLOCKED',
                      prompt)
        self.assertIn('never request, retry around or work around a denial', prompt)
        self.assertNotIn('denial, absent evidence or moved head means BLOCKED', prompt)

    def test_codex_prompt_separates_required_steps_from_optional_probes(self):
        self.assert_probe_rule_in_prompt('Claude', 'codex', '-o')

    def test_claude_prompt_separates_required_steps_from_optional_probes(self):
        self.assert_probe_rule_in_prompt('Codex', 'claude', '--print')

    def assert_checkout_rule_in_prompt(self, implementation, reviewer, flag):
        result, report, state = self.invoke(implementation)
        self.assertEqual(result.returncode, 0, result.stderr)
        launch = next(c for c in state['calls'] if c['name'] == reviewer and flag in c['args'])
        prompt = launch['args'][-1]
        self.assertIn('Make any disposable checkout with git clone --shared --no-checkout or '
                      f'git archive in your scratch directory {launch["review_scratch"]} (also '
                      '$REVIEW_SCRATCH), never git worktree add', prompt)
        # A host may refuse a delete; cleanup is the runner's, never a reviewer step.
        self.assertIn('Never delete anything (no rm, no cleanup step)', prompt)
        self.assertIn('Cleanup is never a required step.', prompt)
        self.assertIn('Submit the review in a shell call that holds only the identity '
                      're-check and the post', prompt)

    def test_codex_prompt_forbids_git_worktree_add(self):
        self.assert_checkout_rule_in_prompt('Claude', 'codex', '-o')

    def test_claude_prompt_forbids_git_worktree_add(self):
        self.assert_checkout_rule_in_prompt('Codex', 'claude', '--print')

    def test_error_envelope_blocks(self):
        result, report, _ = self.invoke(mode='error-envelope')
        self.assert_blocked(result, report)

    def test_malformed_report_blocks(self):
        result, report, _ = self.invoke(mode='malformed')
        self.assert_blocked(result, report)

    def test_empty_report_blocks(self):
        result, report, _ = self.invoke(mode='empty')
        self.assert_blocked(result, report)

    def test_blocked_codex_report_cannot_be_clean(self):
        result, report, _ = self.invoke('Claude', mode='blocked-report')
        self.assert_blocked(result, report)

    def test_structured_blocked_access_diagnostics_survive_for_both_engines(self):
        for implementation in ('Codex', 'Claude'):
            with self.subTest(implementation=implementation):
                report_dir = self.root / ('reports-' + implementation)
                result, report, state = self.invoke(
                    implementation, mode='structured-blocked',
                    extra=['--report-dir', str(report_dir)])
                self.assert_blocked(result, report)
                self.assertIn('gh api user', report['reason'])
                self.assertIn('network access denied', report['reason'])
                self.assertIn('[REDACTED]', report['reason'])
                self.assertFalse(state['posted'])
                self.assertNotIn('submitted_review', report)
                captured = (report_dir / 'report.txt').read_text()
                self.assertIn('[REDACTED]', captured)
                self.assertNotIn('fixture-secret', captured + result.stdout + result.stderr)

    def test_structured_blocked_diagnostics_are_normalized_and_bounded(self):
        blocked = {
            'status': 'BLOCKED',
            'required_operation': 'gh api\r\nuser\t\x00\x1bfixture-secret ' + 'o' * 260,
            'reason': 'network\taccess\x00 denied for fixture-secret\r\n' + 'e' * 900,
        }
        for implementation in ('Codex', 'Claude'):
            with self.subTest(implementation=implementation):
                report_dir = self.root / ('reports-bounded-' + implementation)
                result, report, state = self.invoke(
                    implementation, mode='structured-blocked',
                    extra=['--report-dir', str(report_dir)],
                    modify=lambda value: value.update(blocked_report=blocked))
                self.assert_blocked(result, report)
                reason = report['reason']
                self.assertIn('gh api user', reason)
                self.assertIn('network access', reason)
                self.assertTrue(all(ord(c) >= 32 and not 127 <= ord(c) <= 159 for c in reason))
                self.assertNotIn('o' * 201, reason)
                self.assertNotIn('e' * 601, reason)
                self.assertLess(len(reason), 1000)
                self.assertFalse(state['posted'])
                self.assertNotIn('submitted_review', report)
                captured = (report_dir / 'report.txt').read_text()
                self.assertNotIn('fixture-secret', captured + result.stdout + result.stderr)

    def test_escaped_credentials_redacted_in_saved_and_printed_reports(self):
        for reviewer, field in [('claude', 'result'), ('codex', None), ('antigravity', 'response')]:
            with self.subTest(reviewer=reviewer):
                report_dir = self.root / ('reports-escaped-' + reviewer)
                result, report, state = self.invoke(
                    'Claude' if reviewer == 'codex' else 'Codex', requested_reviewer=reviewer,
                    mode='structured-blocked-escaped',
                    extra=['--report-dir', str(report_dir)])
                self.assert_blocked(result, report)
                self.assertIn('gh api user', report['reason'])
                self.assertIn('network access denied for [REDACTED]', report['reason'])
                self.assertFalse(state['posted'])
                self.assertNotIn('submitted_review', report)
                for name in (['report.txt', 'reviewer.stdout.txt'] if field else ['report.txt']):
                    captured = json.loads((report_dir / name).read_text())
                    decoded = json.loads(captured[field]) if field else captured
                    self.assertEqual(decoded['reason'], 'network access denied for [REDACTED]')

    def test_failure_does_not_hide_reviewer_mutation_or_suggest_reuse(self):
        for mode in ('posted-then-crash', 'malformed', 'error-envelope'):
            with self.subTest(mode=mode):
                result, report, _ = self.invoke(
                    requested_reviewer='antigravity', mode=mode, modify=lambda s: s.update(mutates=True),
                    extra=['--report-dir', str(self.root / mode)])
                self.assert_blocked(result, report)
                self.assertIn('changed implementation state', report['reason'])
                self.assertNotIn('reuses', report['reason'])
                self.assertIn('reviewer_scratch', report)

    def test_invalid_blocked_details_remain_generic_for_both_engines(self):
        invalid = [
            {'status': 'BLOCKED'},
            {'status': 'BLOCKED', 'required_operation': {'command': 'gh api user'},
             'reason': 'UNTRUSTED-DETAIL'},
            {'status': 'BLOCKED', 'required_operation': 'UNTRUSTED-DETAIL', 'reason': ['denied']},
            {'status': 'UNKNOWN', 'required_operation': 'UNTRUSTED-DETAIL', 'reason': 'denied'},
        ]
        for implementation in ('Codex', 'Claude'):
            for number, blocked in enumerate(invalid):
                with self.subTest(implementation=implementation, fields=number):
                    result, report, state = self.invoke(
                        implementation, mode='structured-blocked',
                        extra=['--report-dir', str(self.root / f'generic-{implementation}-{number}')],
                        modify=lambda value: value.update(blocked_report=blocked))
                    self.assert_blocked(result, report)
                    self.assertNotIn('UNTRUSTED-DETAIL', report['reason'])
                    self.assertFalse(state['posted'])
                    self.assertNotIn('submitted_review', report)

    def test_wrong_report_id_blocks(self):
        result, report, _ = self.invoke(mode='wrong-report-id')
        self.assert_blocked(result, report)

    def test_remote_head_moves_during_review(self):
        result, report, _ = self.invoke(mode='head-moved')
        self.assert_blocked(result, report)

    def test_reviewer_edits_detected(self):
        result, report, _ = self.invoke(mode='edited')
        self.assert_blocked(result, report)

    def test_route_drift(self):
        result, report, _ = self.invoke(modify=lambda s: s.update(commits=[commit('Claude')]))
        self.assert_blocked(result, report)

    def test_wrong_review_actor_is_not_evidence(self):
        result, report, _ = self.invoke(modify=lambda s: s['reviews'][0].update(user={'login': 'human'}))
        self.assert_blocked(result, report)

    def test_stale_review_commit_blocks(self):
        result, report, _ = self.invoke(modify=lambda s: s['reviews'][0].update(commit_id='b' * 40))
        self.assert_blocked(result, report)

    def test_generated_pointer_not_canonical_skill(self):
        self.skill.write_text('kstack pointer — generated by bin/install')
        result, report, state = self.invoke()
        self.assert_blocked(result, report)
        self.assertEqual(state['calls'], [])

    def test_run_closes_stdin_and_timeout_blocks(self):
        with patch.object(rt.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'ok')) as call:
            self.assertEqual(rt.run(['cli'], cwd=self.repo), 'ok')
            self.assertIs(call.call_args.kwargs['stdin'], subprocess.DEVNULL)
            self.assertTrue(call.call_args.kwargs['capture_output'])
        with patch.object(rt.subprocess, 'run', side_effect=subprocess.TimeoutExpired('cli', 1)):
            with self.assertRaises(rt.Blocked):
                rt.run(['cli'], cwd=self.repo)


if __name__ == '__main__':
    unittest.main()
