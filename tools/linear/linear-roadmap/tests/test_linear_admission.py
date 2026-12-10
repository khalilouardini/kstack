import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

ROADMAP = Path(__file__).resolve().parents[1]
API = runpy.run_path(str(ROADMAP.parent / 'next/bin/linear-admission'))
ISSUE = '11111111-1111-1111-1111-111111111111'
BLOCKER = '22222222-2222-2222-2222-222222222222'
PROJECT = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
OTHER = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'


def issue(key, number, project):
    return {'id': key, 'identifier': f'T-{number}', 'project_id': project,
            'description': 'Approved acceptance criteria', 'title': 'A "quoted" title #1',
            'relations_complete': True, 'blocked_by': []}


class LinearAdmissionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git('init', '-b', 'main')
        self.git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.com',
                 'commit', '--allow-empty', '-m', 'empty graph baseline')
        self.selected = issue(ISSUE, 1, PROJECT)
        self.blocker = issue(BLOCKER, 2, OTHER)
        self.selected['policy'] = {'state': 'LINEAR', 'source': 'Verified original scope and relevant project rules'}
        self.selected['scope'] = {
            'build': {'state': 'SATISFIED', 'source': 'Owner decision 1',
                      'condition': 'Approved acceptance. Release after production eval.'}}
        self.snapshot = {'complete': True, 'checked_at': '2026-12-03T08:00:00Z',
                         'selected': [ISSUE], 'issues': [self.selected]}

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args],
                                       text=True, stderr=subprocess.PIPE).strip()

    def audit(self):
        return API['audit'](self.snapshot, self.repo, 'main', 'build')['candidates'][0]

    def test_new_issue_eligible_and_digest_ignores_unrelated_changes(self):
        first = self.audit()
        self.assertEqual(first['state'], 'ELIGIBLE')
        self.snapshot['issues'].append(self.blocker)
        self.selected['description'] += '\n\n<!-- kstack-progress: PLANNED -->'
        self.selected['scope']['build']['source'] = 'Owner decision 1, newer line number'
        self.assertEqual(first['conditions_digest'], self.audit()['conditions_digest'])
        self.selected['scope']['build']['condition'] += ' Requires signoff after the eval.'
        self.assertNotEqual(first['conditions_digest'], self.audit()['conditions_digest'])

    def test_cross_project_blocker_changes_only_its_candidate(self):
        self.selected['blocked_by'] = [BLOCKER]
        self.assertEqual(self.audit()['state'], 'UNKNOWN')
        self.snapshot['issues'].append(self.blocker)
        self.blocker['completion'] = {'state': 'UNSATISFIED', 'source': 'PR is open', 'kind': 'PR'}
        self.assertEqual(self.audit()['state'], 'BLOCKED')
        self.blocker['completion'] = {'state': 'SATISFIED', 'source': 'Merge sha on main', 'kind': 'MERGED'}
        self.assertEqual(self.audit()['state'], 'ELIGIBLE')
        self.blocker['blocked_by'] = [ISSUE]
        self.assertIn('cycle', self.audit()['unmet'][0])

    def test_scope_and_phase_gate_cannot_be_bypassed(self):
        self.selected['scope']['build']['state'] = 'UNSATISFIED'
        self.assertEqual(self.audit()['state'], 'BLOCKED')
        self.selected['policy']['state'] = 'UNKNOWN'
        self.assertEqual(self.audit()['state'], 'UNKNOWN')
        self.selected['policy']['state'] = 'GRAPH_REQUIRED'
        self.assertEqual(self.audit()['state'], 'GRAPH_REQUIRED')

    def test_only_the_target_of_an_existing_typed_gate_needs_graph_admission(self):
        graph = json.loads((ROADMAP / 'tests/fixtures/reporting.json').read_text())
        edge = next(e for e in graph['edges'] if e['type'] == 'human_decision' and
                    any(n['id'] == e['to'] and n['kind'] == 'unit' for n in graph['nodes']))
        unit = next(n for n in graph['nodes'] if n['id'] == edge['to'])
        unit['issue_ref'] = ISSUE
        (self.repo / 'orchestration').mkdir()
        (self.repo / 'orchestration/index.json').write_text(json.dumps({
            'schema_version': 1, 'source_revision': 'a' * 40, 'manifest': 'orchestration/roadmap.json'}))
        (self.repo / 'orchestration/roadmap.json').write_text(json.dumps(graph))
        self.git('add', 'orchestration')
        self.git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.com',
                 'commit', '-m', 'existing approval gate')
        result = self.audit()
        self.assertEqual(result['state'], 'GRAPH_REQUIRED', result)
        self.assertTrue(any(f"{edge['from']}.{edge['from_event']} → " in gate for gate in result['unmet']))
        self.snapshot['selected'] = [BLOCKER]
        self.blocker.update(scope=self.selected['scope'], policy=self.selected['policy'])
        self.snapshot['issues'].append(self.blocker)
        self.assertEqual(self.audit()['state'], 'ELIGIBLE')

    def test_mirrored_linear_edge_preserves_verified_merge_requirement(self):
        graph = {
            'projects': [{'key': 'main', 'authorization': 'recorded'}],
            'nodes': [{'id': node, 'kind': 'unit', 'issue_ref': key, 'project': 'main'}
                      for node, key in [('first', ISSUE), ('second', BLOCKER)]],
            'edges': [{'type': 'start_after', 'from': 'second', 'from_event': 'merge',
                       'to': 'first', 'to_event': 'plan', 'source': 'Approved dependency'}],
        }
        check = API['graph_requirements']
        self.blocker['completion'] = {'state': 'SATISFIED', 'kind': 'MERGED'}
        self.assertEqual(check(graph, self.selected, {BLOCKER}, {BLOCKER: self.blocker}), [])
        self.blocker['completion']['kind'] = 'CANCELED'
        self.assertTrue(check(graph, self.selected, {BLOCKER}, {BLOCKER: self.blocker}))
        self.assertTrue(check(graph, self.selected, set(), {}))

    def test_live_view_contains_only_native_dependencies(self):
        self.selected['blocked_by'] = [BLOCKER]
        self.snapshot['issues'].append(self.blocker)
        diagram = API['render'](self.snapshot)
        self.assertIn('issue_1 --> issue_0', diagram)
        self.assertIn('A #34;quoted#34; title #35;1', diagram)
        self.blocker['relations_complete'] = False
        with self.assertRaisesRegex(ValueError, 'complete blocking relations'):
            API['render'](self.snapshot)
