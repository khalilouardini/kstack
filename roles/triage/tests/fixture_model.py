"""Offline oracle for normalized frozen facts, NOT a live triage implementation.

No network, filesystem mutation, natural-language intent extraction, or agent
execution. See README.md for what a passing fixture cannot establish.
"""
from collections import Counter
import re


class EvidenceGap(ValueError):
    pass


def connection(pages):
    """Require explicit exhaustion and independent advancing cursor evidence."""
    rows, cursor, seen = [], None, set()
    if not pages:
        raise EvidenceGap('missing pages')
    for index, page in enumerate(pages):
        if page.get('errors') or page.get('after') != cursor:
            raise EvidenceGap('partial/error or wrong cursor')
        rows.extend(page['nodes'])
        info = page['pageInfo']
        if not info['hasNextPage']:
            if index != len(pages) - 1:
                raise EvidenceGap('pages after exhaustion')
            return rows
        cursor = info.get('endCursor')
        if not cursor or cursor in seen:
            raise EvidenceGap('missing/nonadvancing cursor')
        seen.add(cursor)
    raise EvidenceGap('pagination incomplete')


def review_status(facts):
    head = facts['head']
    stable = bool(facts['snapshots']) and all(value == head for value in facts['snapshots'])
    complete, reviews, threads = True, [], []
    try:
        reviews = connection(facts['reviews'])
        threads = connection(facts['threads'])
    except EvidenceGap:
        complete = False
    counts = Counter({key: 0 for key in ['P0', 'P1', 'P2', 'P3', 'unknown']})
    last = {}
    for thread in {t['id']: t for t in threads}.values():
        try:
            replies = [r for r in connection(thread['replies']) if r['state'] != 'PENDING']
        except EvidenceGap:
            complete = False
            replies = []
        if thread['resolved']:
            continue
        priority = thread.get('priority')
        counts[priority if priority in {'P0', 'P1', 'P2', 'P3'} else 'unknown'] += 1
        last[thread['id']] = replies[-1]['author'] if replies else None
    reviewer = facts['reviewer']
    primary = facts.get('reviewer_engine', 'codex')
    implementer = facts.get('implementer_engine')
    supported = {'codex', 'claude', 'antigravity'}
    extra = facts.get('also_review_with')
    engines = {primary} if extra is None else {primary, extra}
    # A verified second submission survives a resume without the flag.
    if extra is None and implementer in supported:
        engines.update(supported - {implementer})
    marker = re.compile(r'<!-- ([\w-]+)-review head:([a-f0-9]{40}) -->')
    valid, submitted = {}, {}
    earlier_findings = []
    history = []
    unknown_qualification = not engines <= supported or implementer in engines
    for review in reviews:
        matches = marker.findall(review['body'])
        if len(matches) != 1:
            continue
        engine, sha = matches[0]
        labels = re.findall(r'Review performed by ([\w-]+)', review['body'])
        conversation = review.get('surface') == 'conversation'
        if (engine not in engines or labels != [engine.title()]
                or review['state'] not in {'COMMENTED', 'CHANGES_REQUESTED'}):
            continue
        commit = review.get('commit')
        if commit != sha and not (conversation and commit is None):
            continue
        if reviewer is None:
            unknown_qualification |= not conversation and commit == head
        if review['author'] != reviewer or reviewer is None:
            continue
        history.append(sha)
        if sha == head:
            if engine in valid:
                earlier_findings.extend(p for p in valid[engine]['findings'] if p in {'P0', 'P1', 'P2'})
            valid[engine] = review
            if not conversation:
                submitted[engine] = review
    review_ids = {name: item.get('id') for name, item in submitted.items()}
    paired = extra is not None or len(submitted) > 1
    incomplete_pair = paired and (
        len(set(review_ids.values())) != 2 or not all(review_ids.values()))
    missing_primary = facts.get('reviewer_pinned', False) and primary not in submitted
    unknown_qualification |= incomplete_pair or missing_primary
    agents = facts.get('agent_accounts', [reviewer])
    human_reviews = {
        review['author']: review for review in reviews
        if review.get('human') and review['author'] != facts.get('pr_author')
        and review['author'] not in agents and review.get('commit') == head
        and review.get('surface') != 'conversation'
        and review['state'] in {'APPROVED', 'CHANGES_REQUESTED'}
    }
    human_states = {review['state'] for review in human_reviews.values()
                    if review.get('permission') in {'write', 'admin'}}
    assessment = 'unknown'
    if stable and complete and valid:
        priorities = [p for item in valid.values() for p in item['findings']]
        if any(p in priorities for p in ['P0', 'P1', 'P2']):
            assessment = 'findings present'
        elif not unknown_qualification:
            assessment = 'P3-only' if 'P3' in priorities else 'no P0–P2'
    unknown_qualification |= any(review.get('permission') is None
                                 for review in human_reviews.values())
    ci = facts['ci']
    if ci['mode'] == 'none':
        ci_status = 'missing'
    elif not stable or not ci['complete'] or ci['mode'] not in ['all', 'required']:
        ci_status = 'unknown'
    else:
        buckets = [c['bucket'] for c in ci['checks'] if c['head'] == head]
        names = {c['name'] for c in ci['checks'] if c['head'] == head}
        if any(b in ['fail', 'cancel'] for b in buckets):
            ci_status = 'failure'
        elif 'pending' in buckets:
            ci_status = 'pending'
        elif not buckets or set(ci['expected']) - names:
            ci_status = 'missing'
        elif not ci['expectations_known'] or any(b not in ['pass', 'skipping'] for b in buckets):
            ci_status = 'unknown'
        else:
            ci_status = 'success'
    posted = facts.get('loop')
    loop = posted['verdict'] if posted and posted['attributable'] else 'UNKNOWN'
    loop_head = posted.get('head') if posted and posted['attributable'] else None
    clean_conditions = (assessment in ['no P0–P2', 'P3-only']
                        and (ci_status == 'success' or ci['mode'] == 'none'))
    submitted_review = bool(submitted or human_states)
    current_blocking_review = 'CHANGES_REQUESTED' in human_states or any(
        item['state'] == 'CHANGES_REQUESTED' or any(p in {'P0', 'P1', 'P2'} for p in item['findings'])
        for item in submitted.values()
    )
    blocking_review = (
        current_blocking_review or bool(earlier_findings)
        or any(counts[p] for p in ['P0', 'P1', 'P2'])
        or facts.get('required_approval_outstanding', False)
    )
    conclusive = stable and complete and not unknown_qualification and not counts['unknown']
    if conclusive and not submitted_review:
        review_needed = '⚠️ ASAP'
    elif blocking_review:
        review_needed = 'Yes · follow-up'
    elif not conclusive:
        review_needed = '⚠️ Verify ASAP'
    else:
        review_needed = 'No'
    holds = []
    if not stable:
        holds.append('unstable')
    if not complete:
        holds.append('incomplete')
    if not submitted_review:
        holds.append('no current review evidence')
    if incomplete_pair:
        holds.append('incomplete review pair')
    if missing_primary:
        holds.append('missing pinned reviewer')
    if current_blocking_review:
        holds.append('current findings')
    if earlier_findings:
        holds.append('earlier same-head findings need reconciliation')
    if any(counts[p] for p in ['P0', 'P1', 'P2']):
        holds.append('unresolved P0–P2')
    if counts['unknown']:
        holds.append('unknown severity')
    if ci_status != 'success' and ci['mode'] != 'none':
        holds.append('CI ' + ci_status)
    if facts.get('draft'):
        holds.append('draft')
    return dict(review=assessment, loop=loop, loop_head=loop_head, ci=ci_status,
                counts=dict(counts), last_authors=last, history=history,
                earlier_same_head_findings=earlier_findings, review_ids=review_ids,
                ledger_status='available' if facts['ledger_available'] else 'unavailable',
                clean_conditions=clean_conditions, review_needed=review_needed,
                merge_gate=review_needed == 'No' and not holds,
                holds=holds, complete=complete, stable=stable)


def select_projects(facts):
    """Selection arithmetic over preclassified explicit/direct relationships."""
    inputs, labels = facts['filters'], set(facts['labels'])
    selected_projects = set()
    if inputs:
        if not facts['mapping_available']:
            raise EvidenceGap('mapping unavailable')
        projects = connection(facts['projects'])
        for value in inputs:
            matches = [p for p in projects if p['id'] == value]
            if not matches:
                matches = [p for p in projects if p['name'] == value]
            if len(matches) != 1 or facts['team'] not in matches[0]['teams']:
                raise EvidenceGap('project/team resolution')
            selected_projects.add(matches[0]['id'])
        if any(i['project'] not in selected_projects or i['team'] != facts['team']
               for i in facts.get('query_rows', [])):
            raise EvidenceGap('leaked row')
    issues = {issue['id']: issue for issue in facts['issues']}
    selected, reasons, evidence = [], Counter({'project': 0, 'label-only or both': 0}), {}
    for pr in facts['prs']:
        if not labels.issubset(pr['labels']):
            reasons['label-only or both'] += 1
            continue  # excluded before body/files/issue mapping
        project_match = not inputs
        matches = []
        for link in pr['links'] if inputs else []:
            if link['kind'] not in ['attachment', 'direct']:
                continue
            issue = issues.get(link['issue'])
            if issue is None:
                raise EvidenceGap('issue mapping unavailable')
            if issue['team'] == facts['team'] and issue['project'] in selected_projects:
                project_match = True
                matches.append(dict(issue=issue['id'], project=issue['project'],
                                    team=issue['team'], state=issue.get('state'),
                                    container=issue.get('container', False)))
        if project_match:
            selected.append(pr['number'])
            evidence[str(pr['number'])] = matches
        else:
            reasons['project'] += 1
    return dict(selected=selected, excluded=dict(reasons), projects=sorted(selected_projects),
                selection_evidence=evidence)


def changed_paths(count, files):
    if len(files) != count:
        raise EvidenceGap('file count/cap mismatch')
    return {path for f in files for path in [f['filename'], f.get('previous_filename')] if path}
