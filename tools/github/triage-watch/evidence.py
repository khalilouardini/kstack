"""Read-only GitHub, Linear and controller evidence for the watch."""

import json
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from overlap import old_ranges

PAGE = "pageInfo { hasNextPage endCursor }"
REVIEW_FIELDS = "state submittedAt url commit { oid } author { login __typename }"
THREAD_FIELDS = """
  id isResolved isOutdated path line
  first: comments(first: 1) { nodes { body url commit { oid } author { login } pullRequestReview { state } } }
  last: comments(last: 1) { nodes { url publishedAt author { login } pullRequestReview { state } } }
"""
PR_FIELDS = """
  number title body url isDraft state merged updatedAt changedFiles
  headRefName headRefOid baseRefName baseRefOid mergeable mergeStateStatus reviewDecision
  author { login }
  headRepository { nameWithOwner } baseRepository { nameWithOwner }
  labels(first: 100) { nodes { name } pageInfo { hasNextPage } }
  reviews(first: 24) { nodes { %s } %s }
  reviewThreads(first: 24) { nodes { %s } %s }
  commits(last: 1) { nodes { commit { oid statusCheckRollup {
    contexts(first: 40) { nodes {
      ... on CheckRun { name status conclusion detailsUrl }
      ... on StatusContext { context state targetUrl }
    } pageInfo { hasNextPage } }
  } } } }
""" % (REVIEW_FIELDS, PAGE, THREAD_FIELDS, PAGE)
ISSUE = "identifier url team { id } project { id name slugId }"


class EvidenceError(RuntimeError):
    pass


def data_or_error(result, source):
    if not isinstance(result, dict) or result.get("errors") or not result.get("data"):
        raise EvidenceError(f"{source} returned incomplete evidence")
    return result["data"]


def read_pages(load):
    cursor = None
    seen = set()
    while True:
        connection = load(cursor)
        yield from connection["nodes"]
        info = connection["pageInfo"]
        if not info["hasNextPage"]:
            return
        cursor = info.get("endCursor")
        if not cursor or cursor in seen:
            raise EvidenceError("Pagination stopped before evidence was complete")
        seen.add(cursor)


def gh(root, *args, payload=None):
    command = ["gh", *args]
    if payload is not None:
        command += ["--input", "-"]
    try:
        process = subprocess.run(
            command, cwd=root, input=json.dumps(payload) if payload is not None else None,
            capture_output=True, text=True, timeout=30, check=True,
        )
        return json.loads(process.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise EvidenceError("GitHub read failed. Check gh authentication and repository access.") from exc


class GitHub:
    def __init__(self, root, slug):
        self.root, self.slug = root, slug
        self.owner, self.repo = slug.split("/")
        self.files_cache = {}
        self.patch_cache = {}
        self.merge_base_cache = {}
        self.release_cache = {}
        self.permission_cache = {}

    def query(self, query, **variables):
        payload = {"query": query, "variables": variables}
        return data_or_error(gh(self.root, "api", "graphql", payload=payload), "GitHub")

    def get(self, endpoint):
        return gh(self.root, "api", endpoint)

    def pages(self, endpoint, key=None):
        pages = gh(self.root, "api", endpoint, "--paginate", "--slurp")
        return [row for page in pages for row in (page[key] if key else page)]

    def inventory(self):
        query = """
          query ($owner: String!, $repo: String!, $cursor: String) {
            repository(owner: $owner, name: $repo) {
              defaultBranchRef { name target { oid } }
              pullRequests(first: 20, states: OPEN, after: $cursor) {
                totalCount nodes { %s } %s
              }
            }
          }
        """ % (PR_FIELDS, PAGE)
        default = total = None

        def load(cursor):
            nonlocal default, total
            repo = self.query(query, owner=self.owner, repo=self.repo, cursor=cursor)["repository"]
            if default and default != repo["defaultBranchRef"]:
                raise EvidenceError("The default branch moved during the GitHub inventory read")
            default = repo["defaultBranchRef"]
            pulls = repo["pullRequests"]
            if total is not None and total != pulls["totalCount"]:
                raise EvidenceError("The open PR count changed during the GitHub inventory read")
            total = pulls["totalCount"]
            return pulls

        prs = list(read_pages(load))
        numbers = {pr["number"] for pr in prs}
        if len(numbers) != len(prs) or len(prs) != total or any(
                pr["labels"]["pageInfo"]["hasNextPage"] for pr in prs):
            raise EvidenceError("GitHub inventory or labels were incomplete")
        return default, prs

    def files(self, pr):
        key = (pr["number"], pr["headRefOid"], pr["baseRefOid"])
        if key in self.files_cache:
            return self.files_cache[key]
        endpoint = f"repos/{self.slug}/pulls/{pr['number']}"
        try:
            files = self.pages(endpoint + "/files?per_page=100")
            observed = self.get(endpoint)
        except EvidenceError:
            return None
        if (len(files) != pr["changedFiles"] or observed["head"]["sha"] != key[1]
                or observed["base"]["sha"] != key[2] or observed["state"] != "open"):
            return None
        paths = {row[field] for row in files for field in ("filename", "previous_filename") if row.get(field)}
        self.files_cache[key] = paths
        self.patch_cache[key] = {row["filename"]: ranges for row in files if (ranges := old_ranges(row))}
        return paths

    def patch_evidence(self, row, paths):
        key = (row["number"], row["head"], row["base"])
        ranges = {path: patch for path, patch in self.patch_cache.get(key, {}).items() if path in paths}
        if not ranges:
            return None
        if key not in self.merge_base_cache:
            try:
                result = gh(self.root, "api", f"repos/{self.slug}/compare/{key[2]}...{key[1]}?per_page=1",
                            "--jq", "{base: .merge_base_commit.sha}")
            except EvidenceError:
                return None
            base = result.get("base")
            if not isinstance(base, str) or not re.fullmatch(r"[a-f0-9]{40}", base):
                return None
            self.merge_base_cache[key] = base
        return dict(base=self.merge_base_cache[key], ranges=ranges)

    def prune_files(self, current):
        for cache in (self.files_cache, self.patch_cache, self.merge_base_cache):
            for key in cache.keys() - current:
                del cache[key]

    def review_data(self, pr):
        reviews = self.review_connection(pr, "reviews", REVIEW_FIELDS)
        threads = self.review_connection(pr, "reviewThreads", THREAD_FIELDS)
        return reviews, threads

    def review_connection(self, pr, name, fields):
        query = """
          query ($owner: String!, $repo: String!, $number: Int!, $cursor: String) {
            repository(owner: $owner, name: $repo) {
              pullRequest(number: $number) {
                state headRefOid baseRefOid
                %s(first: 100, after: $cursor) { nodes { %s } %s }
              }
            }
          }
        """ % (name, fields, PAGE)

        def load(cursor):
            if cursor is None:
                return pr[name]
            pull = self.query(query, owner=self.owner, repo=self.repo, number=pr["number"],
                              cursor=cursor)["repository"]["pullRequest"]
            if (not pull or pull["state"] != "OPEN" or pull["headRefOid"] != pr["headRefOid"]
                    or pull["baseRefOid"] != pr["baseRefOid"]):
                raise EvidenceError("PR changed during the review evidence read")
            return pull[name]

        try:
            return list(read_pages(load))
        except (EvidenceError, KeyError, TypeError):
            return None

    def can_review(self, login):
        now = time.monotonic()
        observed = self.permission_cache.get(login)
        if observed and now - observed[0] < 120:
            return observed[1]
        try:
            result = self.get(f"repos/{self.slug}/collaborators/{quote(login, safe='')}/permission")
        except EvidenceError:
            return False
        allowed = result.get("permission") in {"write", "admin"}
        self.permission_cache[login] = now, allowed
        return allowed

    def prerequisite(self, slug, number):
        try:
            pr = self.get(f"repos/{slug}/pulls/{number}")
        except EvidenceError:
            return "unknown"
        return "merged" if pr.get("merged") else pr.get("state", "unknown")

    def released_ci(self, pr, state):
        """Observe only. The controller owns pinning the run and releasing the hold."""
        workflows = state.get("workflows") or []
        if not workflows:
            return "Unknown", []
        head = pr["headRefOid"]
        title = f"kstack-ci-release pr:{pr['number']} head:{head}"
        result = []
        prefix = f"repos/{self.slug}/actions"

        def belongs(run, workflow):
            return (run.get("event") == "pull_request" and run.get("head_sha") == head
                    and run.get("display_title") == title
                    and run.get("path", "").split("@", 1)[0] == ".github/workflows/" + workflow
                    and any(item.get("number") == pr["number"] for item in run.get("pull_requests", [])))

        for workflow in workflows:
            run_id = (state.get("runs") or {}).get(workflow)
            if run_id:
                run = self.get(f"{prefix}/runs/{int(run_id)}")
            else:
                runs = self.pages(
                    f"{prefix}/workflows/{quote(workflow, safe='')}/runs"
                    f"?event=pull_request&head_sha={head}&per_page=100", "workflow_runs",
                )
                baseline = (state.get("baseline") or {}).get(workflow)
                if baseline is None:
                    return "Unknown", result
                candidates = [r for r in runs if belongs(r, workflow) and r["id"] not in baseline]
                if not candidates:
                    result.append({"name": workflow, "state": "Awaiting release run", "url": None})
                    continue
                run = max(candidates, key=lambda item: item["id"])
            if not belongs(run, workflow):
                return "Unknown", result
            status = "Running"
            if run["status"] == "completed":
                status = "Failed"
                if run["conclusion"] == "success":
                    key = (run["id"], run.get("run_attempt"), run.get("updated_at"))
                    if key not in self.release_cache:
                        jobs = self.pages(f"{prefix}/runs/{run['id']}/jobs?filter=latest&per_page=100", "jobs")
                        self.release_cache[key] = bool(jobs) and all(
                            job["status"] == "completed" and job["conclusion"] == "success"
                            and job.get("started_at") and any(step.get("conclusion") == "success"
                                                            for step in job.get("steps", []))
                            for job in jobs
                        )
                    if self.release_cache[key]:
                        status = "Passed"
            result.append({"name": workflow, "state": status, "url": run.get("html_url")})
        states = {item["state"] for item in result}
        return ("Failed" if "Failed" in states else "Passed" if states == {"Passed"} else "Running"), result


def body_lines(body):
    fence = None
    for line in (body or "").splitlines():
        stripped = line.lstrip()
        match = re.match(r"(`{3,}|~{3,})", stripped)
        if match:
            marker = match[1]
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
        elif fence is None and not stripped.startswith(">") and not line.startswith(("    ", "\t")):
            yield line


def direct_issue_keys(pr, prefix):
    issue = rf"{re.escape(prefix)}-\d+"
    lead = re.compile(rf"^(?:\[[^]]+\]\s*|[a-z]+:\s*)?\[?({issue})(?!\d)", re.I)
    tail = re.compile(rf"[([]({issue})[)\]]\s*$", re.I)
    branch = re.compile(rf"(?:^|/)({issue})(?=$|[-_/])", re.I)
    close = re.compile(rf"^\s*(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|implements?)\s*:?\s+"
                       rf"(?:\[?(?:https://linear\.app/[^\s/]+/issue/)?)({issue})(?!\d)", re.I)
    # A branch key alone is a hint. Require an owning title, a closing line, or an attachment.
    title = lead.search(pr["title"]) or tail.search(pr["title"])
    branch_key = branch.search(pr["headRefName"])
    keys = {match[1].upper() for line in body_lines(pr["body"]) if (match := close.match(line))}
    if title and branch_key and title[1].casefold() == branch_key[1].casefold():
        keys.add(title[1].upper())
    return keys


class Linear:
    def __init__(self, token, prefix):
        self.token, self.prefix = token, prefix

    def query(self, query, **variables):
        request = Request(
            "https://api.linear.app/graphql",
            data=json.dumps({"query": query, "variables": variables}).encode(),
            headers={"Authorization": self.token, "Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=25) as response:
                return data_or_error(json.load(response), "Linear")
        except (OSError, URLError, ValueError) as exc:
            raise EvidenceError("Linear read failed. Check LINEAR_API_KEY and workspace access.") from exc

    def snapshot(self, prs, requested=()):
        team_query = """query ($key: String!, $cursor: String) {
          teams(first: 50, after: $cursor, filter: {key: {eq: $key}}) {
            nodes { id key } %s
          } }""" % PAGE
        teams = list(read_pages(lambda cursor: self.query(team_query, key=self.prefix, cursor=cursor)["teams"]))
        if len(teams) != 1 or teams[0]["key"].upper() != self.prefix:
            raise EvidenceError(f"Could not verify Linear team {self.prefix}")
        team = teams[0]["id"]
        projects_query = """query ($team: String!, $cursor: String) {
          team(id: $team) { projects(first: 100, after: $cursor, includeArchived: true) {
            nodes { id name slugId } %s
          } } }""" % PAGE
        projects = list(read_pages(lambda cursor: self.query(
            projects_query, team=team, cursor=cursor)["team"]["projects"]))
        for term in requested:
            if re.fullmatch(r"P-[A-Z0-9]+-\d+", term, re.I):
                project = self.query(
                    "query ($id: String!) { project(id: $id) { id } }", id=term,
                )["project"]
                for item in projects:
                    if item["id"] == project["id"]:
                        item["identifier"] = term.upper()
        keys = set().union(*(direct_issue_keys(pr, self.prefix) for pr in prs))
        issues = {}
        if keys:
            issues_query = """query ($team: ID!, $keys: [ID!]!, $cursor: String) {
              issues(first: 100, includeArchived: true, after: $cursor, filter: {
                team: {id: {eq: $team}}, id: {in: $keys}
              }) { nodes { %s } %s }
            }""" % (ISSUE, PAGE)
            issues = {item["identifier"]: item for item in read_pages(lambda cursor: self.query(
                issues_query, team=team, keys=sorted(keys), cursor=cursor)["issues"])}
            if any(issue["team"]["id"] != team or key not in keys for key, issue in issues.items()):
                raise EvidenceError("Linear returned issues outside the requested team and identifiers")

        attachments = {}
        # Alias multiple exact PR URLs in one call. Large connections retain their own cursor.
        for start in range(0, len(prs), 20):
            chunk = prs[start:start + 20]
            declarations = ", ".join(f"$u{i}: String!" for i in range(len(chunk)))
            selections = "\n".join(
                f"p{i}: attachmentsForURL(url: $u{i}, first: 20) {{ nodes {{ issue {{ {ISSUE} }} }} {PAGE} }}"
                for i in range(len(chunk))
            )
            batch = self.query(f"query ({declarations}) {{ {selections} }}",
                               **{f"u{i}": pr["url"] for i, pr in enumerate(chunk)})
            for i, pr in enumerate(chunk):
                def load(cursor):
                    if cursor is None:
                        return batch[f"p{i}"]
                    query = """query ($url: String!, $cursor: String) {
                      attachmentsForURL(url: $url, first: 100, after: $cursor) {
                        nodes { issue { %s } } %s
                      } }""" % (ISSUE, PAGE)
                    return self.query(query, url=pr["url"], cursor=cursor)["attachmentsForURL"]
                attachments[pr["url"]] = [row["issue"] for row in read_pages(load)
                                          if row.get("issue") and row["issue"]["team"]["id"] == team]
        linked_keys = {row["identifier"] for rows in attachments.values() for row in rows}
        blockers = self.blockers(linked_keys)
        return dict(projects=projects, issues=issues, attachments=attachments, blockers=blockers,
                    team=team, teamKey=self.prefix, observedAt=time.time(), source="Linear API")

    def blockers(self, keys):
        def blockers_for(key):
            query = """query ($key: String!, $cursor: String) {
              issue(id: $key) { inverseRelations(first: 50, after: $cursor) {
                nodes { type issue { identifier url state { type } } } %s
              } } }""" % PAGE
            relations = read_pages(lambda cursor: self.query(query, key=key, cursor=cursor)
                                   ["issue"]["inverseRelations"])
            active = [relation["issue"] for relation in relations if relation["type"] == "blocks"
                      and relation["issue"]["state"]["type"] not in {"completed", "canceled", "duplicate"}]
            return key, active

        return dict(parallel(sorted(keys), blockers_for))


def parallel(items, fn):
    with ThreadPoolExecutor(max_workers=4) as executor:
        return list(executor.map(fn, items))
