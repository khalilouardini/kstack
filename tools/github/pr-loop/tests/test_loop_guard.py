"""Exercise each guard operation in a fresh process against the same PR state."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


GUARD = Path(__file__).resolve().parents[1] / 'bin/loop-guard'
SOURCE = 'src/component.py'


def stats(lines, path=SOURCE):
    return dict(path=path, additions=lines, deletions=0)


class LoopGuardTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.state = self.root / 'pr-loop/example-repo-16.loop.json'

    def invoke(self, command, *args, blocked=None):
        result = subprocess.run([GUARD, command, '--state', self.state, *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2 if blocked else 0, result.stderr + result.stdout)
        data = json.loads(result.stdout)
        if blocked:
            self.assertEqual(data['status'], 'BLOCKED')
            self.assertEqual(data['block_reason_code'], blocked)
            self.assertTrue(data['reason'])
            self.assertEqual(len(data['escalation_card'].splitlines()), 10)
        else:
            self.assertEqual(data['status'], 'OK')
        return data

    def check(self, *args, rows=None, prior=0, blocked=None):
        return self.invoke('check', '--pr-diff-stats', json.dumps(rows if rows is not None else [stats(100)]),
                           '--prior-reviews', str(prior), *args, blocked=blocked)

    def record(self, head, *findings, blocked=None, **changes):
        review = dict(head=head, review_id=123, findings=[
            dict(priority=p, title=f'Finding {i}', path=path)
            for i, (p, path) in enumerate(findings)],
            status='FINDINGS' if any(p <= 2 for p, _ in findings) else 'REVIEW_CLEAR')
        report = self.root / 'review.json'
        report.write_text(json.dumps(dict(review, **changes)))
        return self.invoke('record', '--head', head, '--review-json', report, blocked=blocked)

    def test_snapshot_exclusions_binary_and_paginated_files_persist(self):
        ignored = ['test/a', 'tests/a', '__tests__/a', 'lib/__tests__/a',
                   'docs/a', 'a.md', 'src/guide.md']
        rows = [[stats(999, path) for path in ignored],
                [dict(filename=SOURCE, additions=100), stats(0, 'removed')]]
        self.check(rows=rows)
        self.check(rows=[stats(120)])
        self.assertEqual(json.loads(self.state.read_text())['round1_snapshot'],
                         dict(prod_additions=100, prod_files=['removed', SOURCE]))

    def test_total_cap_from_remote_or_local_history_including_blockers(self):
        self.check(prior=2)
        self.record('a' * 40, (0, SOURCE))
        self.check(blocked='TOTAL_ROUND_CAP')  # stale count cannot reset local history
        self.check('--head', 'a' * 40, prior=2)  # resume the same review
        self.check('--max-total-rounds', '4', prior=3)
        self.check('--max-total-rounds', '4', prior=4, blocked='TOTAL_ROUND_CAP')

    def test_file_churn_counts_distinct_heads_and_all_p0_to_p2_paths(self):
        self.check()
        for letter in 'aab':
            summary = self.record(letter * 40, (0, SOURCE), (1, SOURCE), (2, 'tests/a'), (3, 'other'))
        self.assertEqual(summary['file_rounds'], {SOURCE: 2, 'tests/a': 2})
        self.assertEqual(summary['rounds'], 2)
        self.check()
        self.record('c' * 40, (2, SOURCE))
        result = self.check('--max-total-rounds', '5', blocked='FILE_CHURN_CAP')
        self.assertIn(SOURCE, result['escalation_card'])
        self.check('--max-total-rounds', '5', '--max-file-rounds', '3')

    def test_file_churn_excludes_only_the_head_being_retried(self):
        for prior, letter in enumerate('abc'):
            head = letter * 40
            self.check('--head', head, prior=prior)
            self.record(head, (2, SOURCE))
        retry = self.check('--head', 'c' * 40, prior=2)
        self.assertEqual(retry['review_round'], 3)
        self.check('--head', 'd' * 40, '--max-total-rounds', '4', prior=3, blocked='FILE_CHURN_CAP')

    def test_growth_must_strictly_exceed_both_limits(self):
        self.check(rows=[stats(1000)])
        self.check(rows=[stats(1400)])  # exactly 40 percent
        self.check('--max-prod-growth-pct', '10', rows=[stats(1200)])  # exactly 200 lines
        self.check(rows=[stats(1401)], blocked='DIFF_GROWTH_CAP')
        self.check('--max-prod-growth-lines', '500', rows=[stats(1401)])

    def test_zero_baseline_and_exact_path_exception(self):
        self.check(rows=[])
        self.check('--allow-path', SOURCE, rows=[stats(200)])
        self.check('--allow-path', SOURCE, rows=[stats(201)], blocked='DIFF_GROWTH_CAP')
        self.check('--allow-path', 'src/*', rows=[stats(0)], blocked='SCOPE_DRIFT_CAP')
        self.check(rows=[stats(0)], blocked='SCOPE_DRIFT_CAP')
        self.check(rows=[stats(300, 'tests/only')])

    def test_override_without_head_is_rejected_without_consuming_reason(self):
        reason = 'verify one approved fix'
        self.check(prior=3, blocked='TOTAL_ROUND_CAP')
        saved = self.state.read_bytes()
        result = self.check('--override-cap', reason, prior=3, blocked='INVALID_LOOP_EVIDENCE')
        self.assertIn('--head', result['reason'])
        self.assertEqual(self.state.read_bytes(), saved)
        retry = self.check('--head', 'd' * 40, '--override-cap', reason, prior=3)
        self.assertEqual(retry['override']['head'], 'd' * 40)

    def test_override_is_bound_to_one_head_and_round_across_restarts(self):
        head = 'd' * 40
        reason = '2026-12-27 verify one approved fix'
        self.check(prior=3, blocked='TOTAL_ROUND_CAP')
        for _ in range(2):
            self.assertEqual(self.check('--head', head, '--override-cap', reason,
                                        prior=3)['review_round'], 4)
        self.check('--head', 'e' * 40, '--override-cap', reason, prior=3, blocked='TOTAL_ROUND_CAP')
        self.record(head, (1, SOURCE))
        self.check('--head', head, prior=3)
        self.check('--head', 'e' * 40, '--override-cap', reason, prior=4, blocked='TOTAL_ROUND_CAP')
        self.check(prior=4, blocked='TOTAL_ROUND_CAP')
        grant, = json.loads(self.state.read_text())['overrides']
        self.assertEqual((grant['reason'], grant['round'], grant['head']), (reason, 4, head))

    def test_rename_into_docs_still_modifies_the_old_source_path(self):
        self.check()
        rows = [dict(filename='docs/guide.md', previous_filename='src/other.py', additions=999)]
        self.check(rows=rows, blocked='SCOPE_DRIFT_CAP')
        self.check('--allow-path', 'src/other.py', rows=rows)

    def test_scope_override_does_not_change_the_snapshot(self):
        self.check()
        rows = [stats(1, 'new')]
        self.check('--head', 'a' * 40, '--override-cap', 'approved extension', rows=rows)
        self.record('a' * 40)
        self.check(rows=rows, prior=1, blocked='SCOPE_DRIFT_CAP')

    def test_invalid_evidence_never_resets_state(self):
        self.check()
        saved = self.state.read_bytes()
        for rows in ([stats(-1)], [stats(True)], [stats(0), stats(1)], [{}], {}):
            self.check(rows=rows, blocked='INVALID_LOOP_EVIDENCE')
        self.check('--head', 'a' * 40, '--override-cap', ' ', blocked='INVALID_LOOP_EVIDENCE')
        self.record('a' * 40, status='BLOCKED', blocked='INVALID_LOOP_EVIDENCE')
        self.record('a' * 40, (True, SOURCE), blocked='INVALID_LOOP_EVIDENCE')
        self.invoke('record', '--head', 'a' * 40, '--review-json',
                    json.dumps(dict(head='b' * 40, findings=[], status='REVIEW_CLEAR')),
                    blocked='INVALID_LOOP_EVIDENCE')
        self.assertEqual(self.state.read_bytes(), saved)
        corrupt = json.loads(saved)
        corrupt['file_rounds'] = {SOURCE: ['a' * 40]}
        self.state.write_text(json.dumps(corrupt))
        self.check(blocked='INVALID_LOOP_EVIDENCE')
        self.state.write_text('{')
        self.check(blocked='INVALID_LOOP_EVIDENCE')
        self.assertEqual(self.state.read_text(), '{')


if __name__ == '__main__':
    unittest.main()
