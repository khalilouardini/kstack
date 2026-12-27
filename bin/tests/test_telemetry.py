"""Read-only CLI tests with the ledger, run-review and parent journal wire formats."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'kstack-telemetry'
HEAD = 'a' * 40
END = '2026-12-11T00:00:00Z'
START = '2026-12-10T00:00:00Z'
VERDICT = 'ACCEPTED_WITH_FOLLOWUPS'


def review(head=HEAD, rid=1, findings=(), **fields):
    status = 'FINDINGS' if any(item['priority'] < 3 for item in findings) else 'REVIEW_CLEAR'
    return dict(review_id=rid, head=head, status=status, findings=list(findings), **fields)


def batch(repo='team/app', **fields):
    child = dict(issue='APP-5', child='worker')
    start = dict(event='start', parent='parent', repo=repo, selected=['APP-5', 'APP-6'],
                 tracks=[dict(child, project='p'), dict(child='other', issue='APP-6', project='q')],
                 **fields)
    plan = dict(child, event='plan', digest='b' * 64, evidence='approved')
    first = dict(child, pr=5, head=HEAD)
    second = dict(first, head='b' * 40)
    one = dict(first, review_id=1, evidence='proof', base='c' * 40)
    two = dict(second, review_id=2, evidence='proof', base='c' * 40)
    p2 = dict(priority=2, title='Document waiver', path='docs/process.md')
    p3 = dict(priority=3, title='Clarify trace', path='scripts/lint')
    seen = dict(first, event='review', review=review(findings=[p2]))
    disposition = dict(result='backlog', evidence='ticket')
    return [start, plan, dict(first, event='bind', branch='feature'), seen, seen,
            dict(one, event='arbitrate'), dict(one, event='release', dispositions=[disposition]),
            dict(one, event='repair'), dict(second, event='bind', branch='feature'),
            dict(second, event='review', review=review(second['head'], 2, [p3])),
            dict(two, event='release', verdict=VERDICT, dispositions=[disposition]),
            dict(two, event='green'), dict(two, event='merged', merge='d' * 40)]


class Telemetry(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.loop = self.root / 'pr-loop'
        self.loop.mkdir()

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))

    def invoke(self, *args, code=0):
        env = dict(os.environ, KSTACK_STATE=str(self.root))
        result = subprocess.run([sys.executable, str(SCRIPT), *args], env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def report(self, *args):
        return json.loads(self.invoke('--json', *args))

    def test_empty_state_does_not_create_files_or_invent_percentages(self):
        missing = self.root / 'absent'
        result = self.report('--state-dir', str(missing))
        self.assertFalse(missing.exists())
        self.assertIsNone(result['pr_loop']['with_findings_pct'])
        self.assertIsNone(result['orchestrate']['merged_within_two_pct'])
        self.assertIn('No review or batch data', str(result['warnings']))
        self.assertIn('unavailable', self.invoke())

    def test_findings_deduplicate_by_pr_head_path_and_normalized_title(self):
        row = f'{HEAD}\tsrc/api.py|check the input\n'
        (self.loop / 'team-app-7').write_text(row + row + f'{"b"*40}\tsrc/api.py|check the input\n')
        finding = dict(path='src/api.py', title='Check  the input!', priority=2)
        data = review(findings=[finding, dict(finding, path='tests/test_api.py')])
        self.write('pr-loop/team-app-7.round-1.json', data)
        self.write('pr-loop/team-app-7.checkpoints/round-1.json', dict(data, reused=True))
        self.write('pr-loop/team-app-8.round-1.json', review())
        (self.loop / 'team-app-8').touch()
        (self.loop / 'team-app-9').touch()
        (self.loop / 'team-app-7.bak-2026-12-10').write_text(row)
        self.write('pr-loop/team-app-9.round-1.json', dict(status='BLOCKED'))
        report = self.report()['pr_loop']
        self.assertEqual(report['prs_reviewed'], 2)
        self.assertEqual(report['with_findings_pct'], 50)
        self.assertEqual(report['unconfirmed_empty_ledgers'], 1)
        self.assertEqual(report['findings_per_pr'], dict(median=1.5, p75=3, max=3))
        self.assertEqual(report['fix_heads_per_pr'], dict(median=1, p75=2, max=2))
        self.assertEqual(report['signal']['findings'], 3)

    def test_confirmed_empty_ledgers_count_as_zero_but_missing_ones_are_unknown(self):
        for n in range(1, 6):
            self.write(f'pr-loop/team-app-{n}.round-1.json', review())
            if n < 5:
                (self.loop / f'team-app-{n}').touch()
        (self.loop / 'team-app-6').write_text(''.join(
            f'{i:040x}\tsrc/a.py|fix {i}\n' for i in range(3)))
        (self.loop / 'team-app-7').touch()
        loop = self.report()['pr_loop']
        self.assertEqual(loop['prs_reviewed'], 6)
        self.assertEqual(loop['answered_prs'], 1)
        self.assertEqual(loop['prs_with_ledger'], 5)
        self.assertEqual(loop['unconfirmed_empty_ledgers'], 1)
        self.assertEqual(loop['fix_heads_per_pr'], dict(median=0, p75=0, max=3))

    def test_normalization_matches_ledger_for_separated_punctuation(self):
        (self.loop / 'team-app-7').write_text(f'{HEAD}\tsrc/api.py|reject bare\n')
        finding = dict(path='src/api.py', title='Reject bare --', priority=2)
        self.write('pr-loop/team-app-7.round-1.json', review(findings=[finding]))
        self.assertEqual(self.report()['pr_loop']['signal']['findings'], 1)

    def test_nearest_rank_and_distinct_answered_heads(self):
        for n in range(1, 5):
            rows = [f'{i:040x}\tsrc/a.py|fix {i}\n' for i in range(n)]
            (self.loop / f'team-app-{n}').write_text(''.join(rows))
        self.assertEqual(self.report()['pr_loop']['fix_heads_per_pr'], dict(median=2.5, p75=3, max=4))

    def test_project_filter_and_ci_snapshot_is_not_review_or_repair_evidence(self):
        self.write('pr-loop/checkpoints/round-1.json',
                   review(review_url='https://github.com/team/app/pull/9#pullrequestreview-16'))
        self.write('pr-loop/team-app-7.ci-hold.json', dict(phase='holding'))
        self.write('pr-loop/team-app-7.ci-hold.backup.json', dict(phase='released'))
        self.write('pr-loop/team-app-more-8.ci-hold.json', dict(phase='released'))
        (self.loop / 'team-app-more-8').write_text(f'{HEAD}\tapp.py|fix it')
        self.write('orchestrate/project/batch.json', batch())
        self.write('orchestrate/other/batch.json', batch('team/app-more'))
        result = self.report('--project', 'TEAM-app')
        self.assertEqual(result['pr_loop']['ci_hold_phases'], {'holding': 1})
        self.assertEqual(result['pr_loop']['prs_reviewed'], 1)
        self.assertEqual(result['orchestrate']['batches'], 1)
        self.assertEqual(result['orchestrate']['repairs'], 1)

    def test_batch_counts_distinct_heads_and_only_explicit_final_acceptance(self):
        self.write('orchestrate/first/batch.json', batch())
        old = batch('other/project')
        del old[-3]['verdict']
        old[5]['verdict'] = VERDICT
        self.write('orchestrate/second/batch.json', old)
        result = self.report()['orchestrate']
        self.assertEqual((result['tracks_started'], result['tracks_merged'], result['merged_pct']), (4, 2, 50))
        self.assertEqual((result['rounds'], result['median'], result['mean'], result['max']), (4, 2, 2, 2))
        self.assertEqual(result['merged_within_two_pct'], 100)
        self.assertEqual(result['severity'], dict(P0=0, P1=0, P2=2, P3=2))
        self.assertEqual(result['arbitrations'], 2)
        self.assertEqual(result['accepted_with_followups'], 1)
        self.assertEqual(result['signal']['heuristic_pct'], 50)
        self.assertFalse(list(self.root.rglob('*.lock')))

    def test_in_progress_pr_and_high_severities(self):
        events = batch()[:4]
        events[-1]['review'] = review(findings=[dict(priority=p, path='app.py', title=f'Fix {p}') for p in (0, 1)])
        self.write('orchestrate/first/batch.json', events)
        result = self.report()['orchestrate']
        self.assertEqual(result['severity'], dict(P0=1, P1=1, P2=0, P3=0))
        self.assertEqual(result['tracks_merged'], 0)
        self.assertIsNone(result['merged_within_two_pct'])

    def test_duplicated_or_shorter_dispatch_copies_do_not_inflate_counts(self):
        events = batch()
        for directory, copy in [('partial', events[:4]), ('saved', events), ('copy', events)]:
            self.write(f'orchestrate/{directory}/batch.json', copy)
        report = self.report()
        result = report['orchestrate']
        self.assertEqual((result['batches'], result['tracks_started'], result['tracks_merged']), (1, 2, 1))
        self.assertEqual((result['rounds'], result['repairs'], result['arbitrations']), (2, 1, 1))
        self.assertEqual(result['signal']['findings'], 2)
        self.assertIn('duplicate', str(report['warnings']))

    def test_conflicting_copies_of_one_dispatch_are_excluded(self):
        events = batch()
        self.write('orchestrate/first/batch.json', events)
        events[1]['digest'] = 'e' * 64
        self.write('orchestrate/second/batch.json', events)
        report = self.report()
        self.assertIn('conflicting histories', str(report['warnings']))
        self.assertEqual(report['orchestrate']['batches'], 0)
        self.assertEqual(report['orchestrate']['rounds'], 0)

    def test_dated_second_round_p2_acceptance_uses_explicit_receipts(self):
        events = batch(started_at=START)
        events[-4]['review']['status'] = 'FINDINGS'
        events[-4]['review']['findings'][0]['priority'] = 2
        self.write('orchestrate/first/batch.json', events)
        result = self.report('--days', '1', '--until', END)['orchestrate']
        # Round two sends P2s straight to arbitration without a second event.
        self.assertEqual(result['arbitrations'], 1)
        self.assertEqual(result['accepted_with_followups'], 1)
        self.assertEqual(result['severity']['P2'], 2)

    def test_unsupported_legacy_journal_warns_without_counting_a_partial_dispatch(self):
        events = batch()
        events[-4]['review']['status'] = 'FINDINGS'
        events[-4]['review']['findings'][0]['priority'] = 2
        events.insert(-3, dict(events[5], head=events[-4]['head'], review_id=2))
        self.write('orchestrate/legacy/batch.json', events)
        report = self.report()
        self.assertEqual(report['orchestrate']['rounds'], 0)
        self.assertIn('unsupported', str(report['warnings']))

    def test_multiple_reviewers_share_one_aggregate_report_per_head(self):
        events = batch()[:4]
        finding = events[-1]['review']['findings'][0]
        primary = review(findings=[dict(finding, priority=3)], engine='codex')
        second = review(rid=2, findings=[finding], engine='claude')
        aggregate = review(findings=[finding], engine='codex', reviews=[primary, second])
        events[-1]['review'] = aggregate
        self.write('pr-loop/team-app-5.round-1.json', aggregate)
        self.write('orchestrate/first/batch.json', events)
        report = self.report()
        self.assertEqual(report['pr_loop']['signal']['findings'], 1)
        self.assertEqual(report['orchestrate']['rounds'], 1)
        self.assertEqual(report['orchestrate']['severity'], dict(P0=0, P1=0, P2=1, P3=0))

    def test_rounds_and_quick_merges_use_distinct_pr_heads_across_dispatches(self):
        early = batch('TEAM/App')[:4]
        early[0]['parent'] = 'another-parent'
        self.write('orchestrate/first/batch.json', early)
        self.write('orchestrate/second/batch.json', batch())
        result = self.report()['orchestrate']
        self.assertEqual((result['prs_reviewed'], result['rounds'], result['merged_within_two_pct']), (1, 2, 100))
        self.assertEqual(result['severity']['P2'], 1)
        for event in early[2:]:
            event['head'] = 'f' * 40
        early[-1]['review'].update(head='f' * 40, review_id=3)
        self.write('orchestrate/first/batch.json', early)
        result = self.report()['orchestrate']
        self.assertEqual((result['prs_reviewed'], result['rounds'], result['merged_within_two_pct']), (1, 3, 0))
        self.assertEqual(result['severity']['P2'], 2)

    def test_changed_plan_supersedes_acceptance_even_at_the_same_head(self):
        events = batch()
        later = dict(events[-3])
        del later['verdict']
        events[-2:-2] = [dict(events[1], digest='c' * 64), events[-5], events[-4], later]
        self.write('orchestrate/first/batch.json', events)
        result = self.report()['orchestrate']
        self.assertEqual(result['tracks_merged'], 1)
        self.assertEqual(result['accepted_with_followups'], 0)

    def test_day_window_is_half_open_and_does_not_use_file_mtime(self):
        self.write('pr-loop/team-app-1.round1-checkpoint.json', review(submitted_at=START))
        self.write('pr-loop/team-app-2.round-1.json', review(timestamp=END))
        self.write('pr-loop/team-app-3.round-1.json', review(timestamp='2026-12-10T00:00:00+01:00'))
        self.write('pr-loop/team-app-4.round-1.json', review())
        self.write('pr-loop/team-app-5.ci-hold.json', dict(phase='holding', updated_at=START))
        (self.loop / 'team-app-6').write_text(f'{HEAD}\tapp.py|late')
        self.write('orchestrate/dated/batch.json', batch(started_at=START))
        self.write('orchestrate/legacy/batch.json', batch())
        result = self.report('--days', '1', '--until', END)
        self.assertEqual(result['pr_loop']['prs_reviewed'], 1)
        self.assertEqual(result['pr_loop']['ci_hold_phases'], {'holding': 1})
        self.assertEqual(result['orchestrate']['batches'], 1)
        self.assertIn('3', str(result['warnings']))
        self.assertIn('timestamp', str(result['warnings']))

    def test_buckets_and_custom_keywords(self):
        paths = ['src/a.py', 'scripts/run.py', 'src/a.test.ts', 'docs/a.md', 'archived_data/a.py', 'file.xyz']
        (self.loop / 'team-app-1').write_text(''.join(f'{HEAD}\t{path}|internal title\n' for path in paths))
        result = self.report('--keyword', 'TEST', '--keyword', 'src')['pr_loop']['signal']
        self.assertEqual(set(result['paths'].values()), {1})
        self.assertEqual(result['heuristic_matches'], 2)
        self.assertEqual(result['heuristic_pct'], 33.33)

    def test_bad_records_warn_without_leaking_input_or_counting_partial_batches(self):
        (self.loop / 'team-app-1').write_text('private\n')
        (self.loop / 'team-app-2.round-1.json').write_text('{private')
        self.write('pr-loop/team-app-3.round-1.json', review() | {'status': 'FINDINGS'})
        self.write('orchestrate/private/batch.json', batch() + [dict(event='unknown')])
        self.assertEqual(len(self.report()['warnings']), 4)
        for args in [[], ['--json']]:
            result = self.invoke(*args)
            self.assertNotIn('private', result)
            self.assertIn('skipped', result)
            self.assertEqual(result, self.invoke(*args))

    def test_bad_options_refused(self):
        for args in (['--days', '0'], ['--until', END], ['--project', 'team'], ['--keyword', '']):
            self.invoke(*args, code=2)


if __name__ == '__main__':
    unittest.main()
