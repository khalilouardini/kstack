"""Offline parent/child handoffs. No network or paid review."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

HELPER = Path(__file__).resolve().parents[1] / 'bin' / 'batch'
journal = runpy.run_path(str(HELPER))['journal']
BASE = 'f' * 40


def child(n):
    return dict(issue=f'APP-{n}', child=f'child-{n}')


def start(*members):
    return dict(event='start', repo='example/app', parent='parent',
                selected=[child(n)['issue'] for n in members],
                tracks=[dict(**child(n), project='project-A' if n != 2 else 'project-B')
                        for n in members])


class Batch(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'batch.json'

    def send(self, kind, n=1, **values):
        return journal(self.path, dict(event=kind, **child(n), **values))

    def plan(self, n=1):
        self.send('plan', n, digest='a' * 64, evidence='approved-plan')

    def review(self, review_id, *priorities, n=1, title=None):
        head = f'{review_id:040x}'
        self.send('bind', n, pr=n, head=head, branch=f'work/{n}')
        result = dict(review_id=review_id, head=head, status='FINDINGS'
                      if any(v <= 2 for v in priorities) else 'REVIEW_CLEAR',
                      findings=[dict(priority=v, title=title or f'finding {review_id}', path='file')
                                for v in priorities])
        return self.send('review', n, pr=n, head=head, review=result)['tracks'][f'APP-{n}']

    def gate(self, kind, rid, n=1, **values):
        return self.send(kind, n, pr=n, head=f'{rid:040x}', review_id=rid,
                         evidence='proof', base=BASE, **values)

    def finish(self, rid, n=1):
        self.gate('green', rid, n)
        return self.gate('merged', rid, n, merge='e' * 40)

    def test_partial_or_duplicate_dispatch_cannot_start(self):
        for bad in (dict(start(1, 2), selected=['APP-1', 'APP-2', 'APP-3']), start(1, 1),
                    dict(start(1, 2), parent='child-1'), start(), start(1), start(1, 2, 3, 4)):
            with self.assertRaises(ValueError):
                journal(self.path, bad)
            self.assertFalse(self.path.exists())

    def test_mixed_severity_at_round_twenty_never_accepts_p1_or_p0(self):
        journal(self.path, start(1, 2))
        self.plan()
        for rid in range(1, 20):
            self.review(rid, 1)
        for rid, sev in [(20, 1), (21, 0)]:
            row = self.review(rid, 2, sev, 3)
            self.assertEqual(row['action'], 'FIX_AND_REREVIEW')
            with self.assertRaisesRegex(ValueError, 'further review'):
                self.gate('release', rid, dispositions=[dict(result='backlog', evidence='issue')] * 3)
        self.assertEqual(self.review(22)['rounds'], 22)
        self.gate('release', 22)
        self.assertEqual(self.finish(22)['tracks']['APP-1']['action'], 'MERGED')

    def test_round_two_parent_default_requires_linear_followups(self):
        rules = (HELPER.parents[1] / 'references' / 'review.md').read_text()
        rules = ' '.join(rules.replace('*', '').replace('`', '').split())
        self.assertIn('After Round 2, if no P0/P1 remains, arbitrate immediately', rules)
        self.assertIn('default to ACCEPTED_WITH_FOLLOWUPS', rules)
        self.assertIn('file or reuse a bounded Linear follow-up', rules)

    def test_round_two_arbitrates_fresh_p2_and_replay_is_free(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.assertEqual(self.review(1, 2)['action'], 'FIX_AND_REREVIEW')
        self.assertEqual(self.review(1, 2)['rounds'], 1)
        self.assertEqual(self.review(2, 2, 3)['action'], 'ARBITRATE')
        self.assertEqual(self.review(2, 2, 3)['rounds'], 2)
        ticket = dict(result='backlog', evidence='APP-20')
        note = dict(result='noted', evidence='cosmetic')
        with self.assertRaisesRegex(ValueError, 'every finding'):
            self.gate('release', 2, dispositions=[ticket])
        with self.assertRaisesRegex(ValueError, 'unresolved finding'):
            self.gate('release', 2, dispositions=[note, note])
        self.gate('release', 2, dispositions=[ticket, note])
        self.assertEqual(self.finish(2)['tracks']['APP-1']['action'], 'MERGED')

    def test_repeated_finding_then_new_p1(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.review(1, 2, title='Handle null.')
        self.assertEqual(self.review(2, 2, title='Handle  NULL')['action'], 'ARBITRATE')
        self.assertEqual(self.review(3, 1, title='Handle null')['action'], 'FIX_AND_REREVIEW')

    def test_round_two_arbitrates_p2_after_a_p1_fix(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.review(1, 1, 2)
        with self.assertRaisesRegex(ValueError, 'without P0 or P1'):
            self.gate('arbitrate', 1)
        self.assertEqual(self.review(2, 2)['action'], 'ARBITRATE')
        self.gate('release', 2, dispositions=[dict(result='disproved', evidence='replay')])
        self.assertEqual(self.finish(2)['tracks']['APP-1']['action'], 'MERGED')

    def test_early_p2_disagreement_can_be_arbitrated(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.review(1, 2)
        self.assertEqual(self.gate('arbitrate', 1)['tracks']['APP-1']['action'], 'ARBITRATE')

    def test_replayed_plan_is_idempotent_and_changed_plan_needs_revalidation(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.review(1)
        self.gate('release', 1)
        self.plan(2)
        self.plan()
        self.assertEqual(journal(self.path)['tracks']['APP-1']['action'], 'VERIFY_CI')
        self.send('plan', digest='c' * 64, evidence='updated scope')
        with self.assertRaises(ValueError):
            self.gate('green', 1)
        self.assertEqual(self.review(1)['rounds'], 1)
        self.gate('release', 1)
        self.finish(1)

    def test_ci_repair_invalidates_release_until_changed_head(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.review(1)
        self.gate('release', 1)
        self.gate('repair', 1)
        row = self.review(1)
        self.assertEqual(row['action'], 'REPAIR')
        self.assertNotIn('decision', row)
        for kind in ('green', 'release'):
            with self.assertRaises(ValueError):
                self.gate(kind, 1)
        self.assertEqual(self.review(2)['rounds'], 2)
        self.gate('release', 2)
        self.assertEqual(self.finish(2)['tracks']['APP-1']['action'], 'MERGED')

    def test_no_pr_keeps_parent_alive_without_adding_followups(self):
        self.assertEqual(journal(self.path, start(1, 2, 3))['projects'], ['project-A', 'project-B'])
        self.plan()
        self.review(1, 3)
        with self.assertRaisesRegex(ValueError, 'outside authorized batch'):
            self.send('fix', 4, after='APP-1', project='project-A', evidence='APP-4')
        self.gate('release', 1, dispositions=[dict(result='noted', evidence='cosmetic')])
        self.assertFalse(self.finish(1)['complete'])
        self.plan(2)
        self.review(2, n=2)
        self.gate('release', 2, n=2)
        result = self.finish(2, 2)
        self.assertFalse(result['complete'])
        self.assertEqual(result['projects'], ['project-A'])
        self.plan(3)
        self.review(3, n=3)
        self.gate('release', 3, n=3)
        self.assertTrue(self.finish(3, 3)['complete'])

    def test_head_change_invalidates_release_and_green(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.review(1)
        self.gate('release', 1)
        self.gate('green', 1)
        self.review(2)
        with self.assertRaises(ValueError):
            self.gate('merged', 1, merge='c' * 40)
        with self.assertRaises(ValueError):
            self.gate('green', 2)
        self.gate('release', 2)
        with self.assertRaises(ValueError):
            self.send('green', pr=1, head=f'{2:040x}', review_id=2, base='c' * 40, evidence='ci')
        self.assertEqual(self.finish(2)['tracks']['APP-1']['action'], 'MERGED')

    def test_wrong_identity_branch_or_severity_leaves_prior_state_intact(self):
        journal(self.path, start(1, 2))
        self.plan()
        self.plan(2)
        self.review(1, 2)
        saved = self.path.read_bytes()
        for change in (dict(child='child-2'), dict(branch='other'), dict(pr=99), dict(issue='APP-2', child='child-2')):
            event = dict(event='bind', **child(1), branch='work/1', pr=1, head='a' * 40)
            with self.assertRaises(ValueError):
                journal(self.path, {**event, **change})
        with self.assertRaises(ValueError):
            self.send('review', head=f'{1:040x}', pr=1, review=dict(
                review_id=9, head=f'{1:040x}', findings=[dict(priority=False)], status='REVIEW_CLEAR'))
        self.assertEqual(saved, self.path.read_bytes())

    def test_cli_resume_from_disk(self):
        command = [sys.executable, str(HELPER), str(self.path)]
        created = subprocess.check_output(command + ['-'], input=json.dumps(start(1, 2)), text=True)
        self.assertEqual(json.loads(created), json.loads(subprocess.check_output(command)))
        bad = subprocess.run(command + ['-'], input='{}', text=True, capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn('BLOCKED', bad.stderr)
        self.assertFalse(journal(self.path)['complete'])


if __name__ == '__main__':
    unittest.main()
