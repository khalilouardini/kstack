"""Select PRs and calculate a scope-aware, advisory landing plan."""

import re
from urllib.parse import urlsplit

from evidence import EvidenceError, body_lines
from overlap import separate_hunks, shared_paths

REPO_NAME = r"[a-z0-9][a-z0-9-]*/[a-z0-9_.-]+"
PR_REF = re.compile(rf"(?:(?:({REPO_NAME})?#)|https://github\.com/({REPO_NAME})/pull/)([1-9]\d*)", re.I)


def pr_references(line, repo):
    for token in re.split(r"[,\s]+", line):
        match = PR_REF.fullmatch(token.strip("`[]()<>.;"))
        if match:
            slug = match[1] or match[2] or repo
            if slug.split("/")[-1] not in {".", ".."}:
                yield slug.casefold(), int(match[3])


def project_list(values):
    result = []
    for value in values:
        parts = [part.strip() for part in value.split(",")]
        if not all(parts):
            raise EvidenceError("Project lists must contain a name or ID between commas")
        result.extend(parts)
    return list(dict.fromkeys(result))


def resolve_projects(requested, catalog):
    resolved = []
    for requested_name in project_list(requested):
        term = requested_name.casefold()
        exact = [p for p in catalog if term in {str(p.get(k, "")).casefold()
                                               for k in ("name", "id", "slugId", "identifier")}]
        matches = exact or [p for p in catalog if p["name"].casefold().startswith(term + " ")]
        if len(matches) != 1:
            names = ", ".join(sorted(p["name"] for p in matches))
            message = f"Ambiguous Linear project {requested_name!r}: {names}" if names else (
                f"Linear project {requested_name!r} was not found in the repository’s team"
            )
            raise EvidenceError(message)
        if matches[0]["id"] not in resolved:
            resolved.append(matches[0]["id"])
    return resolved


def branch_dependencies(prs, repo, default_branch):
    branches = {}
    for pr in prs:
        head_repo = (pr.get("headRepository") or {}).get("nameWithOwner", "")
        branches.setdefault((head_repo.casefold(), pr["headRefName"]), []).append(pr["number"])
    dependencies = {}
    for pr in prs:
        refs = set()
        holds = []
        if pr["baseRefName"] != default_branch:
            parent = branches.get((repo.casefold(), pr["baseRefName"]), [])
            if len(parent) == 1 and parent[0] != pr["number"]:
                refs.add((repo.casefold(), parent[0]))
            else:
                holds.append(f"Verify base branch {pr['baseRefName']}")
        for line in body_lines(pr["body"]):
            declared = re.match(r"^\s*Depends[- ]on:\s*(.+)", line, re.I)
            if declared:
                matches = set(pr_references(declared[1], repo))
                if not matches:
                    holds.append("Verify the declared prerequisite")
                refs.update(matches)
        dependencies[pr["number"]] = (refs, holds)
    return dependencies


def safe_web_link(url):
    if not isinstance(url, str):
        return None
    try:
        value = urlsplit(url)
        return url if value.scheme == "https" and value.hostname and not value.username else None
    except ValueError:
        return None


def precedes(graph, before, after):
    """Does after depend directly or transitively on before?"""
    pending, visited = list(graph[after]), set()
    while pending:
        parent = pending.pop()
        if parent == before:
            return True
        if parent not in visited:
            visited.add(parent)
            pending.extend(graph[parent] - visited)
    return False


def pr_numbers(note, key):
    values = note.get(key)
    return {number for number in values if type(number) is int} if isinstance(values, list) else set()


def merge_steps(candidates, required, annotations):
    pairs = shared_paths(candidates)
    proposed = {number: set() for number in candidates}
    for left, right in pairs:
        if left in pr_numbers(annotations.get(right, {}), "after") and annotations.get(left):
            proposed[right].add(left)
        if right in pr_numbers(annotations.get(left, {}), "after") and annotations.get(right):
            proposed[left].add(right)

    full_graph = {number: required[number] | proposed[number] for number in candidates}
    after = {number: {other for other in proposed[number] if not precedes(full_graph, number, other)}
             for number in candidates}
    graph = {number: required[number] | after[number] for number in candidates}
    before = {number: [] for number in candidates}
    for number, parents in graph.items():
        for parent in parents:
            before[parent].append(number)

    lane, remaining, step = {}, set(graph), 0
    while remaining:
        roots = {number for number in remaining if not graph[number] & remaining}
        if not roots:
            break
        step += 1
        lane.update(dict.fromkeys(roots, step))
        remaining -= roots

    overlaps = {number: [] for number in candidates}
    for (left, right), paths in pairs.items():
        ordered = precedes(graph, left, right) or precedes(graph, right, left)
        reviewed = (annotations.get(left) and annotations.get(right) and (
            left in pr_numbers(annotations[right], "reviewedWith")
            or right in pr_numbers(annotations[left], "reviewedWith")
        ))
        relation = ("ordered" if ordered else "reviewed" if reviewed
                    else "separate" if separate_hunks(candidates[left].get("patchEvidence"),
                                                      candidates[right].get("patchEvidence"), paths)
                    else "unresolved")
        overlaps[left].append(dict(number=right, paths=sorted(paths), relation=relation))
        overlaps[right].append(dict(number=left, paths=sorted(paths), relation=relation))

    missing = {number for number, row in candidates.items() if row["files"] is None}
    result = {}
    for number in candidates:
        collisions = sorted(overlaps[number], key=lambda item: item["number"])
        conflict = proposed[number] != after[number]
        reason = annotations.get(number, {}).get("orderReason")
        result[number] = dict(
            lane=lane.get(number), after=sorted(after[number]), before=sorted(before[number]),
            overlaps=collisions, missingFiles=sorted(missing - {number}),
            fileEvidence=number not in missing, dependencyCycle=number in remaining,
            orderConflict=conflict, orderReason=reason if isinstance(reason, str) and (
                after[number] or any(item["relation"] == "reviewed" for item in collisions)
            ) else None,
            orderKnown=(number in lane and not missing and not conflict
                        and not any(item["relation"] == "unresolved" for item in collisions)),
        )
    return result


def matching_row(pr, assessment):
    row = ((assessment or {}).get("prs") or {}).get(str(pr["number"]))
    if isinstance(row, dict) and row.get("head") == pr["head"] and row.get("base") == pr["base"]:
        return row
    return {}


def assess(row, assessment, snapshot):
    if (not assessment or assessment.get("scopeOid") != snapshot["scopeOid"] or not snapshot["scopeOid"]
            or row.get("verdict") not in {"MERGE", "REBASE+MERGE", "PARK", "CLOSE"}
            or not row.get("scope") or not row.get("rationale")):
        return None
    result = {key: row[key] for key in ("scope", "rationale", "verdict")}
    for key in ("hold", "next"):
        if isinstance(row.get(key), str) and row[key].strip():
            result[key] = row[key]
    if safe_web_link(row.get("scopeUrl")):
        result["scopeUrl"] = row["scopeUrl"]
    return result


def landing_plan(snapshot, requested, labels):
    catalog = snapshot["projects"]
    if requested and snapshot.get("linearError"):
        raise EvidenceError(snapshot["linearError"])
    project_ids = set(resolve_projects(requested, catalog))
    labels = set(labels)
    rows = {pr["number"]: pr for pr in snapshot["prs"]
            if (not project_ids or project_ids.intersection(p["id"] for p in pr["projects"]))
            and labels.issubset(pr["labels"])}
    assessment = snapshot.get("assessment")
    annotations = {number: matching_row(pr, assessment) for number, pr in rows.items()}
    judgments = {number: assess(row, assessment, snapshot) for number, row in annotations.items()}
    ranked = {number for number, row in judgments.items() if not row or row["verdict"] in {"MERGE", "REBASE+MERGE"}}
    candidates = {number: rows[number] for number in ranked}
    dependencies = {number: set() for number in ranked}
    # Scope verdicts gate mergeability. A revision-bound overlap assessment
    # can establish ordering even when a scope verdict is still pending.
    order_annotations = annotations if assessment and snapshot["scopeOid"] and (
        assessment.get("scopeOid") == snapshot["scopeOid"]
    ) else {}
    visible = []
    for number, pr in rows.items():
        holds = []
        prereqs = []
        for dependency in pr["dependencies"]:
            other = dependency["number"]
            in_plan = dependency["repo"] == snapshot["repo"].casefold() and other in ranked
            hidden = dependency["repo"] != snapshot["repo"].casefold() or other not in rows
            prereqs.append(dict(dependency, hidden=hidden))
            if dependency["state"] == "open" and in_plan and number in ranked:
                dependencies[number].add(other)
            if dependency["state"] != "merged":
                subject = f"#{other}" if dependency["repo"] == snapshot["repo"].casefold() else (
                    f"{dependency['repo']}#{other}"
                )
                suffix = " (outside view)" if hidden else ""
                if dependency["state"] == "open":
                    holds.append(f"Wait for {subject}{suffix}")
                else:
                    holds.append(f"Verify {subject}{suffix} ({dependency['state']})")
        holds.extend(pr["holds"])
        judgment = judgments[number]
        if judgment and judgment.get("hold"):
            holds.insert(0, judgment["hold"])
        if pr["files"] is None:
            holds.append("Changed-file evidence incomplete")
        if number in ranked and not judgment:
            holds.append("Scope assessment needed")
        elif judgment and judgment["verdict"] == "REBASE+MERGE":
            holds.append(judgment.get("next") or "Recheck the triage prerequisite")
        elif judgment and number not in ranked:
            holds.insert(0, judgment["rationale"])
        summary = annotations[number].get("summary")
        if not isinstance(summary, str) or not summary.strip():
            summary = pr.get("summary")
        visible.append(dict(pr, holds=holds, dependencies=prereqs, summary=summary, judgment=judgment))

    steps = merge_steps(candidates, dependencies, order_annotations)
    for row in visible:
        number = row["number"]
        order = steps.get(number)
        if order:
            row.update(order)
            if row["dependencyCycle"]:
                row["holds"].insert(0, "Verify circular dependencies")
            elif row["orderConflict"]:
                row["holds"].append("Review conflicting merge-order advice")
            row["holds"].extend(f"Recheck shared changes after #{other}" for other in row["after"])
            if not row["holds"] and any(item["relation"] in {"unresolved", "separate"}
                                        for item in row["overlaps"]):
                row["holds"].append("Check overlapping changes")
        else:
            row.update(lane=None, after=[], before=[], overlaps=[], missingFiles=[],
                       fileEvidence=True, dependencyCycle=False, orderConflict=False,
                       orderReason=None, orderKnown=False)
        row["next"] = row["holds"][0] if row["holds"] else "Ready for merge decision"
        row["state"] = ("parked" if number not in ranked else "held" if row["holds"] else "ready")
        known_blocker = (row.get("confirmedBlocker") or row["state"] == "parked"
                         or bool((row["judgment"] or {}).get("hold"))
                         or any(item["state"] in {"open", "closed"} for item in row["dependencies"]))
        row["mergeNow"] = "Yes" if row["state"] == "ready" else "No" if known_blocker else "Unknown"

    ordered = sorted(visible, key=lambda row: (row["lane"] is None, row["lane"] or 0,
                                               row["state"] != "ready", row["number"]))
    unverified = (sum(row["membership"] in {"unknown", "suggested"} and labels.issubset(row["labels"])
                      for row in snapshot["prs"]) if project_ids else 0)
    return dict(rows=ordered, projectIds=sorted(project_ids), unverified=unverified)
