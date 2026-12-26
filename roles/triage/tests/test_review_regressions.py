"""Regression probes from PR feedback; no live service calls."""
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from fixture_model import review_status, select_projects
from test_triage import ROOT, load_cases


class InventoryCommand(unittest.TestCase):
    def run_inventory(self, payload, status=0):
        skill = (ROOT / 'roles/triage/SKILL.md').read_text()
        start = skill.index('gh api --paginate --slurp')
        end = skill.index('git branch --no-merged', start)
        with tempfile.TemporaryDirectory() as scratch:
            fake = Path(scratch) / 'gh'
            fake.write_text('#!/usr/bin/env python3\nimport os,sys\n'
                            'print(os.environ["TRIAGE_FAKE_PAYLOAD"])\n'
                            'sys.exit(int(os.environ["TRIAGE_FAKE_STATUS"]))\n')
            fake.chmod(0o755)
            env = dict(os.environ, SCRATCH=scratch,
                       PATH=scratch+os.pathsep+os.environ['PATH'],
                       TRIAGE_FAKE_PAYLOAD=payload, TRIAGE_FAKE_STATUS=str(status))
            return subprocess.run(['bash','-c',skill[start:end]], env=env,
                                  capture_output=True, text=True)

    def test_http_error_exits_before_counting(self):
        result = self.run_inventory('[{"message":"Not Found","status":"404"}]', 1)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('open PRs', result.stdout)

    def test_successful_malformed_pages_are_not_counts(self):
        for payload in ['[{"message":"Not Found","status":"404"}]',
                        '{"message":"Not Found"}', '[[],{}]', '[[]] trailing']:
            with self.subTest(payload=payload):
                result = self.run_inventory(payload)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('open PRs', result.stdout)

    def test_complete_pages_and_empty_inventory(self):
        for payload, count in [('[ [{"number":11}], [{"number":12}]]', 2), ('[[]]', 0)]:
            with self.subTest(payload=payload):
                result = self.run_inventory(payload)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), str(count)+' open PRs')


class ReviewRegression(unittest.TestCase):
    def paired_reviews(self):
        facts = next(case['facts'] for case in load_cases('reviews')
                     if case['name'] == 'paired review with second engine summary blocker')
        primary, second = facts['reviews'][0]['nodes']
        second['findings'] = []
        return facts, primary, second

    def test_clear_pair_and_either_default_reviewer_alone(self):
        facts, primary, second = self.paired_reviews()
        self.assertTrue(review_status(facts)['merge_gate'])
        del facts['also_review_with']
        self.assertTrue(review_status(facts)['merge_gate'])
        facts['reviews'][0]['nodes'] = [primary, dict(second, id=primary['id'])]
        self.assertIn('incomplete review pair', review_status(facts)['holds'])
        for engine, review in [('codex', primary), ('antigravity', second)]:
            with self.subTest(engine=engine):
                facts['reviews'][0]['nodes'] = [review]
                result = review_status(facts)
                self.assertEqual(result['review_ids'], {engine: review['id']})
                self.assertTrue(result['merge_gate'])

    def test_pinned_engine_requires_its_own_review_and_keeps_other_holds(self):
        facts, primary, second = self.paired_reviews()
        del facts['also_review_with']
        facts['reviewer_pinned'] = True
        facts['reviews'][0]['nodes'] = [second]
        result = review_status(facts)
        self.assertIn('missing pinned reviewer', result['holds'])
        self.assertFalse(result['merge_gate'])
        facts['reviewer_engine'] = 'antigravity'
        self.assertTrue(review_status(facts)['merge_gate'])
        facts['reviews'][0]['nodes'] = [dict(primary, findings=['P2']), second]
        self.assertEqual(review_status(facts)['review_needed'], 'Yes · follow-up')

    def test_unflagged_resume_keeps_other_review_only_at_matching_head(self):
        facts, _, second = self.paired_reviews()
        del facts['also_review_with']
        second['findings'] = ['P1']
        self.assertFalse(review_status(facts)['merge_gate'])
        second['commit'] = 'b' * 40
        second['body'] = second['body'].replace(facts['head'], second['commit'])
        self.assertTrue(review_status(facts)['merge_gate'])

    def test_later_clear_reviewer_does_not_erase_other_engine_holds(self):
        facts, primary, second = self.paired_reviews()
        for first, last in [(primary, second), (second, primary)]:
            for update in [dict(findings=['P2']), dict(state='CHANGES_REQUESTED')]:
                with self.subTest(engine=first['id'], update=update):
                    facts['reviews'][0]['nodes'] = [dict(first, **update), last]
                    result = review_status(facts)
                    self.assertEqual(result['review_needed'], 'Yes · follow-up')
                    self.assertFalse(result['merge_gate'])
                    if 'findings' in update:
                        self.assertEqual(result['review'], 'findings present')

    def test_requested_pair_needs_both_submissions_even_with_human_approval(self):
        facts, primary, second = self.paired_reviews()
        approval = dict(author='human', human=True, state='APPROVED', body='',
                        commit=facts['head'], permission='write')
        for reviews in [[primary], [second], [primary, approval], [primary, dict(primary, id=103)]]:
            facts['reviews'][0]['nodes'] = reviews
            result = review_status(facts)
            self.assertEqual(result['review'], 'unknown')
            self.assertIn('incomplete review pair', result['holds'])
            self.assertFalse(result['merge_gate'])

    def test_second_review_must_have_its_own_verified_evidence(self):
        facts, primary, second = self.paired_reviews()
        for invalid in [dict(id=primary['id']), dict(author='copier'), dict(commit='b' * 40),
                        dict(state='DISMISSED'), dict(surface='conversation'),
                        dict(body=second['body'].replace('Antigravity', 'Codex')),
                        dict(body=second['body'] + '\n' + primary['body'])]:
            with self.subTest(invalid=invalid):
                facts['reviews'][0]['nodes'] = [primary, dict(second, **invalid)]
                self.assertFalse(review_status(facts)['merge_gate'])

    def test_reverse_route_claude_review_requires_the_resolved_actor_and_head(self):
        facts = load_cases('reviews')[0]['facts']
        facts.update(reviewer='claude-reviewer', reviewer_engine='claude')
        review = facts['reviews'][0]['nodes'][0]
        review['author'] = 'claude-reviewer'
        review['body'] = review['body'].replace('Codex', 'Claude').replace('codex-review', 'claude-review')
        clear = review_status(facts)
        self.assertEqual(clear['review_needed'], 'No')
        self.assertTrue(clear['merge_gate'])
        for invalid in [{'author': 'codex-implementer'}, {'commit': 'b' * 40},
                        {'commit': None}, {'state': 'APPROVED'}]:
            with self.subTest(invalid=invalid):
                facts['reviews'][0]['nodes'] = [dict(review, **invalid)]
                result = review_status(facts)
                self.assertEqual(result['review_needed'], '⚠️ ASAP')
                self.assertFalse(result['merge_gate'])
        facts['reviews'][0]['nodes'] = [review]
        facts['reviewer'] = None
        self.assertEqual(review_status(facts)['review_needed'], '⚠️ Verify ASAP')

    def test_human_approval_requires_current_authorized_submitted_review(self):
        facts = load_cases('reviews')[0]['facts']
        facts.update(pr_author='pr-owner', agent_accounts=['review-agent', 'implementation-agent'])
        approval = dict(author='human-reviewer', human=True, state='APPROVED', body='',
                        commit=facts['head'], permission='write')
        for changes, flag in [
            ({}, 'No'),
            ({'permission': 'admin'}, 'No'),
            ({'permission': 'read'}, '⚠️ ASAP'),
            ({'permission': None}, '⚠️ Verify ASAP'),
            ({'author': 'pr-owner'}, '⚠️ ASAP'),
            ({'author': 'implementation-agent'}, '⚠️ ASAP'),
            ({'commit': 'b' * 40}, '⚠️ ASAP'),
            ({'state': 'DISMISSED'}, '⚠️ ASAP'),
            ({'state': 'CHANGES_REQUESTED'}, 'Yes · follow-up'),
        ]:
            with self.subTest(changes=changes):
                facts['reviews'][0]['nodes'] = [dict(approval, **changes)]
                result = review_status(facts)
                self.assertEqual(result['review'], 'unknown')
                self.assertEqual(result['review_needed'], flag)
                self.assertEqual(result['merge_gate'], flag == 'No')

        facts['reviews'][0]['nodes'] = [
            approval, dict(approval, state='CHANGES_REQUESTED'),
        ]
        self.assertEqual(review_status(facts)['review_needed'], 'Yes · follow-up')

    def test_unreviewed_draft_flags_review_even_with_green_ci(self):
        facts = load_cases('reviews')[0]['facts']
        facts['reviews'][0]['nodes'] = []
        facts['draft'] = True
        result = review_status(facts)
        self.assertEqual(result['ci'], 'success')
        self.assertEqual(result['review_needed'], '⚠️ ASAP')
        self.assertFalse(result['merge_gate'])

    def test_pending_and_dismissed_reviews_do_not_clear_current_head(self):
        for state in ['PENDING', 'DISMISSED']:
            facts = deepcopy(load_cases('reviews')[0]['facts'])
            facts['reviews'][0]['nodes'][0]['state'] = state
            self.assertFalse(review_status(facts)['merge_gate'])

    def test_ledger_availability_changes_provenance_only(self):
        facts = deepcopy(load_cases('reviews')[0]['facts'])
        facts['ledger_available'] = False
        absent = review_status(facts)
        facts['ledger_available'] = True
        present = review_status(facts)
        self.assertEqual(absent['ledger_status'], 'unavailable')
        self.assertEqual(present['ledger_status'], 'available')
        for key in ['loop', 'review', 'merge_gate']:
            self.assertEqual(absent[key], present[key])

    def test_terminal_container_provenance_is_retained(self):
        facts = deepcopy(load_cases('projects')[0]['facts'])
        result = select_projects(facts)
        self.assertIn(14, result['selected'])
        evidence = result['selection_evidence']['14'][0]
        self.assertEqual(evidence['state'], 'Done')
        self.assertTrue(evidence['container'])
        for issue in facts['issues']:
            if issue['id'] == 'container-a':
                issue.update(state='Open', container=False)
        changed = select_projects(facts)
        self.assertEqual(changed['selected'], result['selected'])
        self.assertEqual(changed['selection_evidence']['14'][0]['state'], 'Open')
        self.assertFalse(changed['selection_evidence']['14'][0]['container'])

    def test_label_exclusion_skips_unavailable_per_pr_mapping(self):
        facts = deepcopy(load_cases('projects')[0]['facts'])
        facts['labels'] = ['release']
        facts['prs'][0]['links'] = [{'kind':'direct', 'issue':'missing'}]
        result = select_projects(facts)
        self.assertEqual(result['selected'], [14])
        self.assertEqual(result['excluded']['label-only or both'], 2)


class SharedReferences(unittest.TestCase):
    def test_consumers_reference_shared_contracts(self):
        for shared, consumers, headings in [
            ('tools/linear/next/references/project-resolution.md',
             ['tools/linear/next/SKILL.md','roles/triage/references/project-filter.md'],
             ['## Access and team', '## Resolve projects', '## Verify issue membership']),
            ('tools/linear/next/references/pr-file-snapshot.md',
             ['tools/linear/next/SKILL.md','roles/triage/references/pr-status.md'],
             ['## Collect', '## Verify stability and completeness']),
        ]:
            contract = (ROOT / shared).read_text()
            for heading in headings:
                self.assertIn(heading, contract)
            for consumer in consumers:
                self.assertIn(shared, (ROOT / consumer).read_text())
        self.assertNotIn('first two paragraphs', (ROOT / 'roles/triage/references/project-filter.md').read_text())

    def test_review_contract_anchors_exist(self):
        anchors = {
            'tools/github/pr-loop/SKILL.md': ['## Configuration', '## The round',
                '**1. Skip-check', '**3. Read the findings.', '**3a. CI gate',
                '## Exit gates', '## Resuming after `ROUNDS_EXHAUSTED`', '## Merging'],
            'tools/github/review-claude-pr/SKILL.md': ['Priority meanings:',
                '<!-- codex-review head:<full-head-sha> -->', 'After posting, fetch'],
            'tools/github/review-comments/SKILL.md': ['## How to find the unanswered comments',
                'Now filter to what is **genuinely unanswered**'],
        }
        for source, expected in anchors.items():
            text = (ROOT / source).read_text()
            for anchor in expected:
                self.assertIn(anchor, text, source)

    def test_metadata_and_ci_discovery_contracts(self):
        status = (ROOT / 'roles/triage/references/pr-status.md').read_text()
        self.assertIn('additions,deletions', status)
        for anchor in ['/branches/{branch}/protection', '/rules/branches/{branch}',
                       '404 Not Found', 'base ref and SHA', 'per-PR applicability']:
            self.assertIn(anchor, status)
        skill = (ROOT / 'roles/triage/SKILL.md').read_text()
        self.assertIn('**`identities.maintainer`', skill)
        self.assertIn('[a-z0-9-]', skill)
        conventions = (ROOT / 'CONVENTIONS.md').read_text()
        self.assertIn('Triage reporting exception', conventions)


if __name__ == '__main__':
    unittest.main()
