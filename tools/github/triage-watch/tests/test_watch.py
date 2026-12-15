import os
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evidence import EvidenceError, direct_issue_keys, read_pages
from overlap import old_ranges, separate_hunks
from planning import branch_dependencies, landing_plan, project_list, resolve_projects
from triage_view import description_summary, open_findings, project_labels, review_overview
from watch import Watch, ci_for, main, options, pr_projects
from loop_status import inspect, write_status

REPO = "example/app"
HEAD = "a" * 40
BASE = "b" * 40
PROJECTS = [{"id": "p1", "name": "MVP 3.0 Monitor"}, {"id": "p2", "name": "MVP 2.6"}]


def row(number, project, labels, dependencies=(), files=()):
    return dict(number=number, labels=list(labels), dependencies=list(dependencies),
                files=set(files), holds=[], membership="linked", projects=[project],
                head=HEAD, base=BASE)


def assessment(prs, scope="scope"):
    return {"scopeOid": scope, "prs": {
        str(number): dict(head=HEAD, base=BASE, scope="Scope §1", rationale="Approved work", verdict="MERGE")
        for number in prs
    }}


class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.parent = row(10, PROJECTS[0], ["ui", "fix"], files=["renamed.py"])
        dependency = dict(number=10, repo=REPO, state="open", url="https://github.com/example/app/pull/10")
        self.child = row(11, PROJECTS[1], ["ui"], [dependency], ["renamed.py"])
        self.free = row(12, PROJECTS[1], ["ui", "fix"], files=["other.py"])
        self.snapshot = dict(repo=REPO, projects=PROJECTS, prs=[self.parent, self.child, self.free],
                             scopeOid="scope", assessment=assessment([10, 11, 12]))

    def plan(self, projects=(), labels=()):
        return landing_plan(self.snapshot, projects, labels)["rows"]

    def test_comma_and_repeat_are_one_union_and_labels_are_and(self):
        selection = options(["--project", "MVP 3.0, MVP 2.6", "--project", "MVP 2.6"])
        self.assertEqual(selection.project, ["MVP 3.0", "MVP 2.6"])
        self.assertEqual(resolve_projects(selection.project, PROJECTS), ["p1", "p2"])
        visible = self.plan(selection.project, ["ui", "fix"])
        self.assertEqual({pr["number"] for pr in visible}, {10, 12})
        with self.assertRaises(EvidenceError):
            project_list(["MVP 3.0, "])
        with self.assertRaisesRegex(EvidenceError, "Ambiguous"):
            resolve_projects(["MVP 3.0"], PROJECTS + [{"id": "p3", "name": "MVP 3.0 Reports"}])

    def test_hidden_prerequisite_still_blocks_until_merged(self):
        full = {pr["number"]: pr for pr in self.plan(["MVP 3.0, MVP 2.6"])}
        self.assertEqual([full[n]["lane"] for n in (10, 11, 12)], [1, 2, 1])
        self.assertTrue(full[10]["overlaps"])
        narrow = {pr["number"]: pr for pr in self.plan(["MVP 2.6"])}
        self.assertEqual(narrow[11]["next"], "Wait for #10 (outside view)")
        self.assertEqual(narrow[11]["mergeNow"], "No")
        self.assertTrue(narrow[11]["dependencies"][0]["hidden"])
        self.assertEqual(narrow[11]["overlaps"], [])
        self.child["dependencies"][0]["state"] = "merged"
        self.assertEqual(self.plan(["MVP 2.6"])[0]["state"], "ready")

    def test_semantic_order_is_revision_bound(self):
        self.child["dependencies"] = []
        judgments = self.snapshot["assessment"]["prs"]
        judgments["10"]["reviewedWith"] = [11]
        judgments["11"]["after"] = [10]
        rows = {pr["number"]: pr for pr in self.plan()}
        self.assertEqual((rows[10]["lane"], rows[10]["state"]), (1, "ready"))
        self.assertEqual(rows[11]["lane"], 2)
        self.assertTrue(rows[11]["orderKnown"])
        self.child["base"] = "c" * 40
        rows = {pr["number"]: pr for pr in self.plan()}
        self.assertEqual(rows[11]["next"], "Scope assessment needed")
        self.assertEqual(rows[11]["lane"], 1)
        self.assertFalse(rows[11]["orderKnown"])
        self.assertEqual(rows[11]["mergeNow"], "Unknown")
        self.assertEqual(rows[10]["next"], "Check overlapping changes")

    def test_summary_can_be_supplied_before_scope_assessment(self):
        self.free["summary"] = "Live PR description."
        self.snapshot["assessment"]["prs"]["12"] = {
            "head": HEAD, "base": BASE, "summary": "Triage summary.",
        }
        visible = {pr["number"]: pr for pr in self.plan()}
        self.assertEqual(visible[12]["summary"], "Triage summary.")
        self.assertIsNone(visible[12]["judgment"])
        self.free["head"] = "e" * 40
        self.assertEqual({pr["number"]: pr for pr in self.plan()}[12]["summary"], "Live PR description.")

    def test_selected_merge_order_uses_evidence_without_a_scope_verdict(self):
        self.snapshot["assessment"] = None
        self.child["dependencies"] = []
        scoped = {pr["number"]: pr for pr in self.plan(["MVP 2.6"])}
        self.assertTrue(scoped[11]["orderKnown"])
        self.assertEqual(scoped[11]["next"], "Scope assessment needed")
        broad = {pr["number"]: pr for pr in self.plan()}
        self.assertFalse(broad[11]["orderKnown"])
        self.assertEqual(broad[11]["overlaps"][0]["relation"], "unresolved")
        self.assertTrue(broad[12]["orderKnown"])

    def test_revision_bound_order_advice_without_a_verdict(self):
        self.child["dependencies"] = []
        self.snapshot["assessment"]["prs"] = {
            "10": dict(head=HEAD, base=BASE),
            "11": dict(head=HEAD, base=BASE, after=[10], orderReason="Uses the shared schema."),
        }
        rows = {pr["number"]: pr for pr in self.plan()}
        self.assertEqual((rows[10]["before"], rows[11]["after"], rows[11]["lane"]), ([11], [10], 2))
        self.assertEqual(rows[11]["orderReason"], "Uses the shared schema.")
        self.assertIsNone(rows[11]["judgment"])
        self.assertEqual(rows[11]["state"], "held")
        self.parent["head"] = "d" * 40
        fresh = {pr["number"]: pr for pr in self.plan()}
        self.assertEqual(fresh[11]["after"], [])
        self.assertEqual(fresh[11]["overlaps"][0]["relation"], "unresolved")

    def test_conflicting_order_cannot_supersede_explicit_prerequisite(self):
        judgments = self.snapshot["assessment"]["prs"]
        judgments["10"]["after"] = [11]
        visible = {pr["number"]: pr for pr in self.plan()}
        self.assertLess(visible[10]["lane"], visible[11]["lane"])
        self.assertEqual(visible[10]["state"], "held")
        self.assertFalse(visible[10]["after"])
        self.assertTrue(visible[10]["orderConflict"])

    def test_cycle_does_not_invent_step(self):
        self.parent["dependencies"] = [dict(number=11, repo=REPO, state="open", url=None)]
        result = {pr["number"]: pr for pr in self.plan()}
        self.assertIsNone(result[10]["lane"])
        self.assertEqual(result[10]["next"], "Verify circular dependencies")
        self.assertEqual(result[12]["lane"], 1)


class EvidenceTests(unittest.TestCase):
    def test_only_complete_modified_patches_on_the_same_base_are_comparable(self):
        file = dict(status="modified", patch="@@ -12,2 +12,2 @@\n before\n-old\n+new",
                    additions=1, deletions=1)
        ranges = old_ranges(file)
        self.assertEqual(ranges, [(12, 13)])
        self.assertIsNone(old_ranges(dict(file, additions=2)))
        self.assertIsNone(old_ranges(dict(file, status="renamed")))
        left = dict(base=BASE, ranges={"shared.py": ranges})
        right = dict(base=BASE, ranges={"shared.py": [(20, 23)]})
        self.assertTrue(separate_hunks(left, right, {"shared.py"}))
        self.assertFalse(separate_hunks(left, dict(right, base=HEAD), {"shared.py"}))
        self.assertFalse(separate_hunks(left, right, {"shared.py", "image.png"}))
        self.assertFalse(separate_hunks(left, dict(right, ranges={"shared.py": [(13, 16)]}), {"shared.py"}))

    def test_summary_prefers_description_and_project_labels_keep_exact_spelling(self):
        body = "Part of EX-3\n\n## Summary\n\nKeeps each export row tied to its source. Additional context."
        self.assertEqual(description_summary(body), "Keeps each export row tied to its source.")
        self.assertIsNone(description_summary("Part of EX-3\n\n```\nThis description is in a fenced example.\n```"))
        config = {"pr_labels": {"rules": [{"label": "release", "linear_project": ["Alpha"]}]}}
        self.assertEqual(project_labels(["bug", "MVP 3.0", "mvp-2.6", "release"], config),
                         ["MVP 3.0", "mvp-2.6", "release"])

    def test_review_distinguishes_stale_approval_missing_evidence_and_followup(self):
        pr = dict(headRefOid=HEAD, author={"login": "author"}, reviewDecision="APPROVED")
        prior = dict(state="APPROVED", submittedAt="2026-12-01T10:00:00Z", commit={"oid": BASE},
                     author={"login": "reviewer", "__typename": "User"}, url="https://github.com/review")
        loop = {"state": "unknown"}
        can_review = lambda login: True
        view = review_overview(pr, [prior], [], loop, {}, can_review)
        self.assertEqual((view["status"], view["latest"]["current"]), ("asap", False))
        self.assertEqual(view["stage"], "Awaiting re-review")
        current = dict(prior, commit={"oid": HEAD})
        view = review_overview(pr, [current], [], loop, {}, can_review)
        self.assertEqual((view["status"], view["stage"]), ("clear", "Human approved"))
        view = review_overview(pr, None, [], loop, {}, can_review)
        self.assertEqual((view["status"], view["stage"]), ("verify", "Unknown"))
        self.assertEqual(review_overview(pr, [current], [{"priority": "P2"}], loop, {}, can_review)["status"],
                         "followup")
        self.assertEqual(review_overview(pr, [current], [{"priority": "P3"}], loop, {}, can_review)["status"],
                         "clear")

    def test_unresolved_findings_keep_severity_provenance_and_published_reply(self):
        first = dict(body="**[P2] Keep the source link**", url="https://github.com/finding",
                     commit={"oid": HEAD}, author={"login": "reviewer"})
        reply = dict(url="https://github.com/reply", author={"login": "author"}, publishedAt="2026-12-01")
        thread = dict(id="thread", isOutdated=True, isResolved=False, path="app.py", line=10,
                      first={"nodes": [first]}, last={"nodes": [reply]})
        finding, = open_findings([thread, thread, dict(thread, id="resolved", isResolved=True)])
        self.assertEqual((finding["priority"], finding["head"], finding["reply"]["url"]),
                         ("P2", HEAD, reply["url"]))

    def test_body_code_and_quoted_tickets_are_not_links(self):
        pr = dict(title="Pipeline pages (EX-2)", body="> Closes EX-7\n```\nCloses EX-3\n```\nCloses EX-4",
                  headRefName="owner/ex-2-pages", baseRefName="main",
                  number=12, headRepository={"nameWithOwner": REPO})
        self.assertEqual(direct_issue_keys(pr, "EX"), {"EX-2", "EX-4"})
        pr["body"] = "> Depends-On: #99\nDepends-On: #9, https://github.com/example/other/pull/23"
        refs, holds = branch_dependencies([pr], REPO, "main")[12]
        self.assertEqual(refs, {(REPO, 9), ("example/other", 23)})
        self.assertEqual(holds, [])
        pr["body"] = "Depends-on: https://other.example/example/other/pull/99 example/..#40"
        refs, holds = branch_dependencies([pr], REPO, "main")[12]
        self.assertFalse(refs)
        self.assertEqual(holds, ["Verify the declared prerequisite"])

    def test_issue_hints_are_suggested_without_attachment(self):
        pr = dict(title="Change", body="Closes EX-3", headRefName="feature",
                  url="https://github.com/example/app/pull/8")
        issue = dict(identifier="EX-3", team={"id": "team"}, project=PROJECTS[1], url=None)
        snapshot = dict(team="team", issues={"EX-3": issue}, attachments={pr["url"]: []})
        self.assertEqual(pr_projects(pr, snapshot, "EX")[2], "suggested")
        snapshot["attachments"][pr["url"]].append(issue)
        self.assertEqual(pr_projects(pr, snapshot, "EX")[2], "linked")

    def test_once_reports_malformed_snapshot_issue_without_traceback(self):
        pr = dict(title="Change", body="Closes EX-3", headRefName="feature",
                  url="https://github.com/example/app/pull/8")
        snapshot = dict(team="team", issues={"EX-3": {}}, attachments={pr["url"]: []})
        stderr = StringIO()
        with patch("sys.argv", ["triage-watch", "--once"]), patch("watch.Watch") as watch:
            watch.return_value.poll.side_effect = lambda: pr_projects(pr, snapshot, "EX")
            with redirect_stderr(stderr):
                self.assertEqual(main(), 2)
        self.assertIn("triage-watch: 'team'", stderr.getvalue())

    def test_pagination_refuses_nonadvancing_cursor(self):
        with self.assertRaises(EvidenceError):
            list(read_pages(lambda cursor: {"nodes": [1], "pageInfo": {"hasNextPage": True, "endCursor": "one"}}))

    def test_hold_and_skipped_checks_cannot_pass(self):
        pr = dict(number=1, headRefOid=HEAD, commits={"nodes": [{"commit": {
            "oid": HEAD, "statusCheckRollup": {"contexts": {"nodes": [
                dict(name="lint + tests", status="COMPLETED", conclusion="SKIPPED"),
            ], "pageInfo": {"hasNextPage": False}}}
        }}]})
        loop = {"deferCi": False}
        gh = SimpleNamespace(slug=REPO)
        config = {"ci": {"checks": "all"}}
        self.assertEqual(ci_for(pr, ["ci:hold"], config, loop, None, gh)[0], "Held")
        self.assertEqual(ci_for(pr, [], config, loop, None, gh)[0], "Skipped")
        state = dict(pr=1, owner_repo=REPO, head=HEAD, phase="released")
        gh.released_ci = lambda *_: ("Running", [])
        self.assertEqual(ci_for(pr, [], config, loop, state, gh)[0], "Running")
        pr["headRefOid"] = "c" * 40
        self.assertEqual(ci_for(pr, [], config, {"deferCi": True}, state, gh)[0], "Release unverified")

    def test_failed_checks_take_priority_before_a_fresh_review(self):
        pr = dict(number=1, title="Example PR", url="https://github.com/example/app/pull/1",
                  headRefOid=HEAD, baseRefOid=BASE, baseRefName="main", updatedAt="2026-12-03",
                  labels={"nodes": []}, isDraft=False, mergeable="MERGEABLE", mergeStateStatus="UNSTABLE")
        github = SimpleNamespace(review_data=lambda pr: ([], []), files=lambda pr: set(),
                                 can_review=lambda login: False)
        with tempfile.TemporaryDirectory() as temp:
            watch = SimpleNamespace(slug=REPO, prefix="EX", state=Path(temp), gh=github,
                                    config={"ci": {"checks": "all"}})
            with patch("watch.ci_for", return_value=("Failed", [])), patch("watch.inspect_loop") as inspect_loop:
                inspect_loop.return_value = {"state": "unknown", "stage": "Unknown"}
                row = Watch.normalize(watch, pr, None, {1: ([], [])}, {})
                self.assertEqual(row["holds"][:2], ["Fix failing CI", "Verify review on current commit"])
                inspect_loop.return_value = {"state": "active", "stage": "Fixing findings"}
                row = Watch.normalize(watch, pr, None, {1: ([], [])}, {})
                self.assertEqual(row["holds"][0], "Fixing findings")
                self.assertIn("Fix failing CI", row["holds"])

    def test_controller_terminal_and_interruption_are_distinct(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = dict(repo=REPO, pr=1, head=HEAD, run="d" * 32, controller=os.getpid(),
                            round=2, max_rounds=5, defer_ci=True)
            write_status(root, Namespace(**settings, stage="reviewing"))
            live = inspect(root, REPO, 1, HEAD)
            self.assertEqual((live["stage"], live["round"], live["maxRounds"]), ("Reviewing", 2, 5))
            self.assertEqual(inspect(root, REPO, 1, BASE)["state"], "stale")
            with patch("loop_status.controller_stamp", return_value=None):
                self.assertEqual(inspect(root, REPO, 1, HEAD)["state"], "interrupted")
            write_status(root, Namespace(**settings, stage="clean"))
            self.assertEqual(inspect(root, REPO, 1, HEAD)["state"], "clean")
            self.assertEqual(inspect(root, REPO, 1, BASE)["state"], "unknown")


if __name__ == "__main__":
    unittest.main()
