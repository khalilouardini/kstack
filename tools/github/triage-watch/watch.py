# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6,<7"]
# ///
"""Serve a read-only live triage table over localhost."""

import argparse
import json
import mimetypes
import os
import re
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit


from evidence import EvidenceError, GitHub, Linear, direct_issue_keys, gh, parallel
from overlap import shared_paths
from planning import branch_dependencies, landing_plan, project_list, safe_web_link
from triage_view import description_summary, open_findings, project_labels, review_overview

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pr-loop" / "lib"))
from loop_status import inspect as inspect_loop, state_root  # noqa: E402

WATCH_ERRORS = (EvidenceError, OSError, ValueError, TypeError, KeyError)


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def load_config(root):
    import yaml

    try:
        with (root / ".agents" / "stack.yml").open() as handle:
            config = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise EvidenceError("Cannot read the repository's .agents/stack.yml") from exc
    if not isinstance(config, dict):
        raise EvidenceError("Expected repository settings in .agents/stack.yml")
    return config


def check_state(check):
    if "context" in check:
        return {"SUCCESS": "Passed", "PENDING": "Running", "EXPECTED": "Running",
                "FAILURE": "Failed", "ERROR": "Failed"}.get(check["state"], "Unknown")
    if check.get("status") != "COMPLETED":
        return "Running"
    conclusion = check.get("conclusion")
    return {"SUCCESS": "Passed", "SKIPPED": "Skipped", "NEUTRAL": "Skipped",
            "CANCELLED": "Cancelled", "STALE": "Failed", "FAILURE": "Failed",
            "TIMED_OUT": "Failed", "ACTION_REQUIRED": "Failed",
            "STARTUP_FAILURE": "Failed"}.get(conclusion, "Unknown")


def observed_checks(pr):
    nodes = pr["commits"]["nodes"]
    if not nodes or nodes[0]["commit"]["oid"] != pr["headRefOid"]:
        return "Unknown", []
    rollup = nodes[0]["commit"]["statusCheckRollup"]
    if not rollup:
        return "Missing", []
    contexts = rollup["contexts"]
    items = [dict(name=item.get("name") or item.get("context"), state=check_state(item),
                  url=safe_web_link(item.get("detailsUrl") or item.get("targetUrl")))
             for item in contexts["nodes"] if item]
    states = {item["state"] for item in items}
    for state in ("Failed", "Cancelled", "Running", "Unknown"):
        if state in states:
            return state, items
    if contexts["pageInfo"]["hasNextPage"]:
        return "Unknown", items
    if "Skipped" in states:
        return ("Checks skipped" if "Passed" in states else "Skipped"), items
    return ("Passed" if items else "Missing"), items


def ci_for(pr, labels, config, loop, state, github):
    settings = config.get("ci") or {}
    hold_label = (settings.get("defer") or {}).get("label", "ci:hold")
    observed, checks = observed_checks(pr)
    if hold_label in labels:
        return "Held", checks
    if settings.get("checks") == "none":
        return "Disabled", checks
    state_verified = (isinstance(state, dict) and state.get("head") == pr["headRefOid"]
                      and state.get("owner_repo", "").casefold() == github.slug.casefold()
                      and state.get("pr") == pr["number"])
    if state_verified and state.get("phase") in {"acquiring", "holding", "releasing"}:
        return "Release unverified", checks
    if state_verified and state.get("phase") == "released":
        try:
            released, runs = github.released_ci(pr, state)
        except (EvidenceError, ValueError, TypeError, KeyError):
            return "Release unverified", checks
        if released != "Passed":
            return released, runs + checks
        return observed, runs + checks
    if loop["deferCi"]:
        return "Release unverified", checks
    return observed, checks


def pr_projects(pr, snapshot, prefix):
    if not snapshot:
        return [], [], "unknown"
    keys = direct_issue_keys(pr, prefix)
    attached = {issue["identifier"]: issue for issue in snapshot["attachments"].get(pr["url"], [])}
    issues = attached.copy()
    issues.update({key: snapshot["issues"][key] for key in keys if key in snapshot["issues"]})
    projects = {}
    links = []
    for issue in issues.values():
        if issue["team"]["id"] != snapshot["team"]:
            continue
        project = issue.get("project")
        if project:
            projects[project["id"]] = dict(id=project["id"], name=project["name"])
        links.append(dict(key=issue["identifier"], url=safe_web_link(issue.get("url"))))
    complete = pr["url"] in snapshot["attachments"] and keys.issubset(snapshot["issues"])
    attached_projects = {issue["project"]["id"] for issue in attached.values() if issue.get("project")}
    if projects:
        coverage = "linked" if projects.keys() <= attached_projects else "suggested"
    else:
        coverage = "unlinked" if complete else "unknown"
    return list(projects.values()), links, coverage


class Watch:
    def __init__(self, args):
        self.args = args
        self.root = Path(args.repo).resolve()
        self.config = load_config(self.root)
        github_repo = gh(self.root, "repo", "view", "--json", "nameWithOwner")
        self.slug = github_repo["nameWithOwner"]
        self.gh = GitHub(self.root, self.slug)
        self.state = state_root()
        storage = self.state / "triage-watch" / self.slug.casefold()
        self.linear_path = args.linear_snapshot or storage / "linear.json"
        self.plan_path = args.assessment or storage / "assessment.json"
        self.prefix = str(self.config.get("issue_prefix") or "").upper()
        token = os.environ.get("LINEAR_API_KEY")
        self.linear = Linear(token, self.prefix) if token and self.prefix else None
        self.linear_snapshot = None
        self.linear_key = None
        self.linear_attempt = 0.0
        self.snapshot = None
        self.error = None
        self.scope_key = None
        self.scope_oid = None
        self.wake = threading.Event()

    def linear_evidence(self, prs):
        if not self.prefix:
            return None, "Set issue_prefix in .agents/stack.yml to use Linear project filters."
        if self.linear:
            key = tuple(sorted((pr["number"], pr["headRefOid"], pr["title"], pr["body"] or "") for pr in prs))
            now = time.monotonic()
            if key != self.linear_key or now - self.linear_attempt > self.args.linear_interval:
                self.linear_key, self.linear_attempt = key, now
                try:
                    self.linear_snapshot = self.linear.snapshot(prs, self.args.project)
                    self.linear_error = None
                except (EvidenceError, TypeError, KeyError) as exc:
                    self.linear_error = str(exc)
            return self.linear_snapshot, self.linear_error
        cached = read_json(self.linear_path)
        if (isinstance(cached, dict) and cached.get("team") and cached.get("teamKey") == self.prefix
                and str(cached.get("repo", "")).casefold() == self.slug.casefold()
                and all(isinstance(cached.get(key), kind)
                        for key, kind in (("projects", list), ("issues", dict), ("attachments", dict)))):
            return cached, None
        return None, "Linear project filters need LINEAR_API_KEY or a verified Linear connector snapshot."

    def scope_revision(self, default):
        path = self.config.get("scope_doc")
        if not path:
            return None
        revision = default["target"]["oid"]
        key = (path, revision)
        if key != self.scope_key:
            try:
                result = self.gh.get(f"repos/{self.slug}/contents/{quote(path, safe='/')}?ref={revision}")
            except EvidenceError:
                return None
            self.scope_oid = result.get("sha")
            self.scope_key = key
        return self.scope_oid

    def normalize(self, pr, linear, dependencies, linked_states):
        number = pr["number"]
        labels = sorted(label["name"] for label in pr["labels"]["nodes"])
        projects, issues, membership = pr_projects(pr, linear, self.prefix)
        repo_name = self.slug.replace("/", "-")
        ci_state = read_json(self.state / "pr-loop" / f"{repo_name}-{number}.ci-hold.json")
        loop = inspect_loop(self.state, self.slug, number, pr["headRefOid"])
        ci, checks = ci_for(pr, labels, self.config, loop, ci_state, self.gh)
        refs, prerequisite_holds = dependencies[number]
        prereqs = [dict(repo=repo, number=other, state=linked_states[repo, other],
                        url=f"https://github.com/{repo}/pull/{other}") for repo, other in sorted(refs)]
        reviews, threads = self.gh.review_data(pr)
        findings = open_findings(threads)
        review = review_overview(pr, reviews, findings, loop, self.config.get("identities") or {},
                                 self.gh.can_review)
        counts = review["counts"]
        blocking_findings = sum(counts.get(level, 0) for level in ("P0", "P1", "P2")) if counts is not None else 0
        holds = list(prerequisite_holds)
        from_linear = (linear or {}).get("blockers", {})
        blockers = {blocker["identifier"]: blocker for issue in issues
                    for blocker in from_linear.get(issue["key"], [])}
        for key in sorted(blockers):
            holds.append(f"Check blocking Linear issue {key}")
        if pr["isDraft"]:
            holds.append("Mark PR ready for review")
        if pr["mergeable"] == "CONFLICTING":
            holds.append("Resolve merge conflicts")
        elif pr["mergeable"] != "MERGEABLE":
            holds.append("Verify GitHub mergeability")
        # A failed check can require another commit. Surface it before asking
        # for a fresh review when the review loop is not already active.
        fix_ci_first = ci == "Failed" and loop["state"] != "active"
        if fix_ci_first:
            holds.append("Fix failing CI")
        if loop["state"] in {"blocked", "exhausted", "interrupted"}:
            holds.append(loop["stage"])
        if pr.get("reviewDecision") == "CHANGES_REQUESTED":
            holds.append("Address requested changes")
        if loop["state"] == "active":
            holds.append(loop["stage"])
        if pr.get("reviewDecision") == "REVIEW_REQUIRED":
            holds.append("Obtain required review")
        if loop["state"] != "active" and review["status"] in {"asap", "verify"}:
            holds.append("Verify review on current commit")
        if findings is None:
            holds.append("Verify unresolved review threads")
        elif blocking_findings:
            holds.append(f"Reconcile {blocking_findings} blocking review {'thread' if blocking_findings == 1 else 'threads'}")
        if counts and counts.get("Unknown"):
            holds.append("Verify severity of unresolved review threads")
        policy = (self.config.get("ci") or {}).get("checks")
        if policy not in {"required", "all", "none"}:
            holds.append("Verify repository CI policy")
        elif policy == "required" and loop["state"] != "clean":
            holds.append("Verify required CI coverage")
        if not fix_ci_first and ci not in {"Passed", "Disabled"}:
            holds.append({"Held": "Wait for deferred CI release", "Running": "Wait for CI result",
                          "Failed": "Fix failing CI", "Cancelled": "Check cancelled CI",
                          "Skipped": "Verify CI execution", "Checks skipped": "Check skipped jobs"
                          }.get(ci, "Verify CI result"))
        if pr["mergeStateStatus"] in {"BLOCKED", "BEHIND", "UNKNOWN", "UNSTABLE"}:
            holds.append({"BLOCKED": "Check GitHub merge requirements", "BEHIND": "Update from the base branch",
                          "UNKNOWN": "Verify GitHub status", "UNSTABLE": "Check GitHub status"}[
                             pr["mergeStateStatus"]
                         ])
        confirmed_blocker = bool(
            pr["isDraft"] or pr["mergeable"] == "CONFLICTING" or blockers or blocking_findings
            or ci in {"Held", "Running", "Failed", "Cancelled", "Skipped", "Checks skipped"}
            or review["status"] in {"asap", "followup"}
            or pr["mergeStateStatus"] in {"BLOCKED", "BEHIND"}
        )
        return dict(number=number, title=pr["title"], url=safe_web_link(pr["url"]),
                    head=pr["headRefOid"], base=pr["baseRefOid"], baseBranch=pr["baseRefName"],
                    updated=pr["updatedAt"], labels=labels, projects=projects, issues=issues,
                    projectLabels=project_labels(labels, self.config), summary=description_summary(pr.get("body")),
                    membership=membership, files=self.gh.files(pr), loop=loop, ci=ci, checks=checks,
                    review=review, findings=findings, confirmedBlocker=confirmed_blocker,
                    holds=list(dict.fromkeys(holds)), dependencies=prereqs,
                    blockers=[dict(key=key, url=safe_web_link(blockers[key].get("url")))
                              for key in sorted(blockers)])

    def poll(self):
        default, prs = self.gh.inventory()
        linear, linear_error = self.linear_evidence(prs)
        dependencies = branch_dependencies(prs, self.slug, default["name"])
        open_refs = {(self.slug.casefold(), pr["number"]) for pr in prs}
        needed = set().union(*(refs for refs, _ in dependencies.values()))
        linked_states = {ref: "open" for ref in needed & open_refs}
        linked_states.update(parallel(sorted(needed - open_refs),
                                      lambda ref: (ref, self.gh.prerequisite(*ref))))
        rows = parallel(prs, lambda pr: self.normalize(pr, linear, dependencies, linked_states))
        current = {(row["number"], row["head"], row["base"]) for row in rows}
        self.gh.prune_files(current)
        paths_by_pr = {}
        for (left, right), paths in shared_paths({row["number"]: row for row in rows}).items():
            paths_by_pr.setdefault(left, set()).update(paths)
            paths_by_pr.setdefault(right, set()).update(paths)
        overlapping = [row for row in rows if row["number"] in paths_by_pr]
        patches = parallel(overlapping, lambda row: self.gh.patch_evidence(row, paths_by_pr[row["number"]]))
        for row, patch in zip(overlapping, patches):
            row["patchEvidence"] = patch
        assessment = read_json(self.plan_path)
        if not isinstance(assessment, dict) or assessment.get("repo", "").casefold() != self.slug.casefold():
            assessment = None
        elif not isinstance(assessment.get("prs"), dict):
            assessment = None
        self.snapshot = dict(repo=self.slug, prs=rows, projects=(linear or {}).get("projects", []),
                             linear={key: linear.get(key) for key in ("source", "observedAt")} if linear else None,
                             linearError=linear_error, scopeOid=self.scope_revision(default),
                             assessment=assessment, at=time.time())
        self.error = None

    def run(self):
        while True:
            try:
                self.poll()
            except WATCH_ERRORS as exc:
                self.error = str(exc)
            self.wake.wait(self.args.interval)
            self.wake.clear()

    def response(self, query):
        snapshot = self.snapshot
        if not snapshot:
            return dict(repo=self.slug, loading=self.error is None, error=self.error)
        defaults = self.args
        requested = query.get("project", defaults.project) if "filters" not in query else query.get("project", [])
        labels = query.get("label", defaults.label) if "filters" not in query else query.get("label", [])
        try:
            plan = landing_plan(snapshot, requested, labels)
        except EvidenceError as exc:
            plan = dict(rows=[], projectIds=[], unverified=0, filterError=str(exc))
        # Never offer a ready recommendation from a last-known snapshot after a failed poll.
        if self.error:
            for row in plan["rows"]:
                if row["state"] == "ready":
                    row.update(state="held", mergeNow="Unknown", next="Refresh stale GitHub evidence")
        for row in plan["rows"]:
            del row["files"]
            row.pop("patchEvidence", None)
        return dict(plan, repo=self.slug, at=snapshot["at"], total=len(snapshot["prs"]),
                    projects=snapshot["projects"], scopeOid=snapshot["scopeOid"], linear=snapshot["linear"],
                    githubInterval=self.args.interval,
                    linearError=snapshot["linearError"], requested=requested, selectedLabels=labels,
                    availableLabels=sorted({label for row in snapshot["prs"] for label in row["labels"]}),
                    error=self.error)


class Handler(BaseHTTPRequestHandler):
    def send(self, code, contents, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(contents)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(contents)

    def local(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.local():
            self.send_error(403)
            return
        url = urlsplit(self.path)
        if url.path == "/api/plan":
            data = self.server.watch.response(parse_qs(url.query, keep_blank_values=True))
            self.send(200, json.dumps(data).encode(), "application/json")
            return
        file = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}.get(url.path)
        if file:
            path = HERE / "web" / file
            self.send(200, path.read_bytes(), mimetypes.guess_type(file)[0] or "text/plain")
        else:
            self.send_error(404)

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if not self.local() or self.headers.get("Origin") != origin:
            self.send_error(403)
        elif self.path == "/api/refresh":
            self.server.watch.wake.set()
            self.send(202, b"", "text/plain")
        else:
            self.send_error(404)

    def log_message(self, *_):
        pass


def options(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Consuming repository checkout")
    parser.add_argument("--project", action="append", default=[], help="Comma-separated Linear project names or IDs")
    parser.add_argument("--label", action="append", default=[], help="GitHub label to require; repeat for AND")
    parser.add_argument("--interval", type=int, default=30, help="GitHub poll interval in seconds")
    parser.add_argument("--linear-interval", type=int, default=120, help="Linear poll interval in seconds")
    parser.add_argument("--port", type=int, default=0, help="Local port, assigned automatically by default")
    parser.add_argument("--no-open", action="store_true", help="Print the URL without opening the browser")
    parser.add_argument("--linear-snapshot", type=Path, help="Verified Linear connector export for this repo")
    parser.add_argument("--assessment", type=Path, help="Optional current /triage scope assessment")
    parser.add_argument("--once", action="store_true", help="Print the first scoped snapshot as JSON and exit")
    args = parser.parse_args(argv)
    try:
        args.project = project_list(args.project)
        if any(not label.strip() for label in args.label):
            raise EvidenceError("GitHub labels must be nonempty")
        if args.interval <= 0 or args.linear_interval <= 0 or not 0 <= args.port <= 65535:
            raise EvidenceError("Polling intervals must be positive and the port must be between 0 and 65535")
    except EvidenceError as exc:
        parser.error(str(exc))
    return args


def main():
    args = options()
    try:
        watch = Watch(args)
        if args.once:
            watch.poll()
            view = watch.response({})
            print(json.dumps(view))
            return 2 if view.get("filterError") else 0
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            server.watch = watch
            threading.Thread(target=watch.run, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/"
            print(url, flush=True)
            if not args.no_open:
                webbrowser.open(url)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except WATCH_ERRORS as exc:
        print(f"triage-watch: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
