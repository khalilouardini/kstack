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


def paired_review(priority=1):
    head = f'{1:040x}'
    low = dict(title='Handle  null?!', path='file', priority=3)
    high = dict(low, title='Handle null', priority=priority)
    primary = dict(head=head, engine='codex', review_id=1, findings=[low], status='REVIEW_CLEAR')
    second = dict(head=head, engine='claude', review_id=2, findings=[high], status='FINDINGS')
    return dict(primary, findings=[high], status='FINDINGS', reviews=[primary, second])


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

    def override(self, rid, decision):
        return self.send('human_override', pr=1, head=f'{rid:040x}', review_id=rid,
                         evidence='2026-12-27 maintainer instruction', decision=decision)['tracks']['APP-1']

    def test_round_three_escalates_even_p0_and_p1(self):
        journal(self.path, start(1, 2))
        for n, priority in ((1, 0), (2, 1)):
            self.plan(n)
            for rid in (1, 2):
                self.assertEqual(self.review(rid, priority, n=n)['action'], 'FIX_AND_REREVIEW')
            row = self.review(3, 2, priority, 3, n=n)
            self.assertEqual((row['action'], row['rounds'], row['max_rounds']), ('ESCALATE_HUMAN', 3, 3))
            with self.assertRaisesRegex(ValueError, 'further review'):
                self.gate('release', 3, n, dispositions=[dict(result='backlog', evidence='issue')] * 3)

    def test_custom_cap_is_positive_and_applies_to_every_finding_but_not_clear_heads(self):
        for invalid in (0, -1, True, 1.5, '1', None):
            with self.assertRaisesRegex(ValueError, 'max_rounds'):
                journal(self.path, dict(start(1, 2), max_rounds=invalid))
        journal(self.path, dict(start(1, 2, 3), max_rounds=1))
        for n in (1, 2, 3):
            self.plan(n)
        self.assertEqual(self.review(1, 2)['action'], 'ESCALATE_HUMAN')
        self.assertEqual(self.review(1, 3, n=2)['action'], 'ESCALATE_HUMAN')
        self.assertEqual(self.review(1, n=3)['action'], 'CHECK_ORDER')

    def test_no_new_head_or_plan_while_arbitrating_or_escalated(self):
        journal(self.path, start(1, 2))
        for n, action in ((1, 'ARBITRATE'), (2, 'ESCALATE_HUMAN')):
            self.plan(n)
            self.review(1, 1, n=n)
            self.review(2, 1 if n == 2 else 2, n=n)
            if n == 2:
                self.review(3, 1, n=n)
            saved = self.path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'human_override'):
                self.review(4, n=n)
            with self.assertRaisesRegex(ValueError, 'human_override'):
                self.send('plan', n, digest='c' * 64, evidence='revised')
            self.assertEqual(saved, self.path.read_bytes())
            self.assertEqual(journal(self.path)['tracks'][f'APP-{n}']['action'], action)

    def test_below_cap_contested_p1_can_escalate_for_arbitration_or_parking(self):
        journal(self.path, start(1, 2))
        for n, decision in ((1, 'arbitrate'), (2, 'park')):
            self.plan(n)
            self.assertEqual(self.review(1, 1, 2, n=n)['action'], 'FIX_AND_REREVIEW')
            with self.assertRaisesRegex(ValueError, 'no arbitration'):
                self.gate('human_override', 1, n=n, decision=decision)
            self.gate('escalate', 1, n=n)
            track = journal(self.path)['tracks'][f'APP-{n}']
            self.assertEqual((track['action'], track['rounds'], track['max_rounds']),
                             ('ESCALATE_HUMAN', 1, 3))
            with self.assertRaisesRegex(ValueError, 'human_override'):
                self.review(2, n=n)
            self.gate('human_override', 1, n=n, decision=decision)
        tracks = journal(self.path)['tracks']
        self.assertEqual(tracks['APP-1']['action'], 'ARBITRATE')
        self.assertEqual(tracks['APP-2']['action'], 'PARKED')

    def test_early_p1_escalation_excludes_p0_and_p2_only_reviews(self):
        journal(self.path, start(1, 2))
        for n, priorities in enumerate(((0, 1), (2,)), start=1):
            self.plan(n)
            self.assertEqual(self.review(1, *priorities, n=n)['action'], 'FIX_AND_REREVIEW')
            with self.assertRaisesRegex(ValueError, 'early escalation'):
                self.gate('escalate', 1, n=n)

    def test_contested_p1_requires_human_arbitration_and_all_dispositions(self):
        journal(self.path, dict(start(1, 2), max_rounds=1))
        self.plan()
        self.review(1, 1, 2)
        self.assertEqual(self.override(1, 'arbitrate')['action'], 'ARBITRATE')
        with self.assertRaisesRegex(ValueError, 'human_override'):
            self.review(2)
        p1 = dict(result='disproved', evidence='synthetic input outside verified contract')
        with self.assertRaisesRegex(ValueError, 'every finding'):
            self.gate('release', 1, dispositions=[p1])
        with self.assertRaisesRegex(ValueError, 'evidence'):
            self.gate('release', 1, dispositions=[dict(p1, evidence=''), p1])
        state = self.gate('release', 1, dispositions=[p1, dict(result='backlog', evidence='APP-20')])
        self.assertEqual(state['tracks']['APP-1']['action'], 'VERIFY_CI')

    def test_human_fix_extends_only_this_track_by_one_round(self):
        journal(self.path, start(1, 2))
        self.plan()
        for rid in (1, 2, 3):
            self.review(rid, 1)
        for _ in range(2):  # A retried append does not extend twice.
            row = self.override(3, 'fix')
            self.assertEqual((row['action'], row['max_rounds']), ('FIX_AND_REREVIEW', 4))
        self.assertEqual(journal(self.path)['tracks']['APP-2']['max_rounds'], 3)
        self.assertEqual(self.review(3, 1)['rounds'], 3)
        with self.assertRaisesRegex(ValueError, 'early escalation'):
            self.gate('escalate', 3)
        with self.assertRaisesRegex(ValueError, 'no arbitration'):
            self.override(3, 'fix')
        self.send('bind', pr=1, branch='work/1', head=f'{4:040x}')
        with self.assertRaisesRegex(ValueError, 'authorized fix'):
            self.review(5)
        self.assertEqual(self.review(4, 1)['action'], 'ESCALATE_HUMAN')
        with self.assertRaisesRegex(ValueError, 'human_override'):
            self.review(5)

    def test_override_binds_current_review_and_park_is_terminal(self):
        journal(self.path, dict(start(1, 2), max_rounds=1))
        self.plan()
        self.review(1, 1)
        event = dict(event='human_override', **child(1), pr=1, head=f'{1:040x}',
                     review_id=1, decision='park', evidence='2026-12-27 hold')
        for change in (dict(pr=2), dict(head=BASE), dict(review_id=2),
                       dict(decision='skip'), dict(evidence=' ')):
            with self.assertRaises(ValueError):
                journal(self.path, {**event, **change})
        self.assertEqual(journal(self.path, event)['tracks']['APP-1']['action'], 'PARKED')
        with self.assertRaisesRegex(ValueError, 'parked'):
            self.override(1, 'fix')
        with self.assertRaisesRegex(ValueError, 'parked'):
            self.review(2)
        self.assertFalse(journal(self.path)['complete'])

    def test_pair_counts_once_and_binds_both_ids_across_resumes(self):
        journal(self.path, start(1, 2))
        self.plan()
        report = paired_review(priority=2)
        primary, second = report['reviews']
        self.send('bind', pr=1, head=report['head'], branch='work/1')
        for data in (report, dict(report, reused=True)):
            row = self.send('review', pr=1, head=report['head'], review=data)['tracks']['APP-1']
            self.assertEqual((row['rounds'], row['review_id'], row['priorities']), (1, 1, [2]))
        single = report.copy()
        del single['reviews']
        for changed in (single, dict(report, reviews=[primary, dict(second, review_id=3)])):
            with self.assertRaisesRegex(ValueError, 'conflicting review'):
                self.send('review', pr=1, head=report['head'], review=changed)
        self.gate('arbitrate', 1)
        self.gate('release', 1, dispositions=[dict(result='backlog', evidence='APP-20')])
        self.send('bind', pr=1, head=BASE, branch='work/1')
        for rid in (1, 2):
            with self.assertRaisesRegex(ValueError, 'review ID reused'):
                self.send('review', pr=1, head=BASE, review=dict(primary, review_id=rid, head=BASE))
        self.assertEqual(self.review(3)['rounds'], 2)

    def test_pair_cannot_omit_or_downgrade_a_blocker(self):
        journal(self.path, start(1, 2))
        self.plan()
        report = paired_review()
        primary, second = report['reviews']
        self.send('bind', pr=1, head=report['head'], branch='work/1')
        saved = self.path.read_bytes()
        for change in (dict(findings=[], status='REVIEW_CLEAR'),
                       dict(findings=[dict(second['findings'][0], priority=2)]),
                       dict(review_id=2), dict(reviews=[primary]),
                       dict(reviews=[primary, dict(second, head=BASE)]),
                       dict(reviews=[primary, dict(second, engine='codex')]),
                       dict(reviews=[primary, dict(second, review_id=1)])):
            with self.assertRaises(ValueError):
                self.send('review', pr=1, head=report['head'], review=dict(report, **change))
        self.assertEqual(saved, self.path.read_bytes())
        row = self.send('review', pr=1, head=report['head'], review=report)['tracks']['APP-1']
        self.assertEqual((row['action'], row['priorities']), ('FIX_AND_REREVIEW', [1]))
        with self.assertRaisesRegex(ValueError, 'without P0 or P1'):
            self.gate('arbitrate', 1)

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
        self.assertEqual(self.override(2, 'fix')['max_rounds'], 4)
        self.assertEqual(self.review(3, 1, title='Handle null')['action'], 'ESCALATE_HUMAN')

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
