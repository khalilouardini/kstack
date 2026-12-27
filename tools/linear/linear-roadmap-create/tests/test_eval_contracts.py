"""Black-box checks for the roadmap's eval publication gate."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((SKILL / "references/eval-example.json").read_text())
CONTRACT_FIELDS = ("upstream_seams", "downstream_consumers", "out_of_scope")


class EvalContracts(unittest.TestCase):
    def run_check(self, plan, *args, body=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps(plan))
            command = [sys.executable, str(SKILL / "bin/check-evals"), str(path), *args]
            if body is not None:
                saved = Path(directory) / "body.md"
                saved.write_text(body)
                command.append(str(saved))
            return subprocess.run(command, capture_output=True, text=True)

    def assert_rejected(self, plan, *args, body=None):
        result = self.run_check(plan, *args, body=body)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_unit_release_and_frontend_contracts_are_supported(self):
        result = self.run_check(EXAMPLE, "--for-publication")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("3/3", result.stdout)
        self.assertIn("1 proposed", result.stdout)

    def test_every_ticket_explicitly_classifies_frontend_scope(self):
        for value in (None, "false", 0, 1, []):
            with self.subTest(value=value):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"][0]["frontend"] = value
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 1)
                self.assertIn("frontend", result.stderr)
        plan = copy.deepcopy(EXAMPLE)
        del plan["tickets"][0]["frontend"]
        self.assertEqual(self.run_check(plan).returncode, 1)

    def test_frontend_requires_visual_review_even_with_complete_generic_evals(self):
        plan = copy.deepcopy(EXAMPLE)
        plan["tickets"][0]["frontend"] = True
        result = self.run_check(plan)
        self.assertEqual(result.returncode, 1)
        self.assertIn("frontend_review", result.stderr)
        self.assertIn("2/3", result.stdout)

    def test_localhost_screenshots_or_both_satisfy_review_modes(self):
        for modes in (["localhost"], ["screenshots"], ["localhost", "screenshots"]):
            with self.subTest(modes=modes):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"][2]["frontend_review"]["modes"] = modes
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_and_invalid_frontend_review_contracts_are_rejected(self):
        for review in (None, {}, "screenshots", {"eval_id": "review-import-status"}):
            with self.subTest(review=review):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"][2]["frontend_review"] = review
                self.assertEqual(self.run_check(plan).returncode, 1)

    def test_frontend_review_must_reference_its_own_eval(self):
        for eval_id in ("missing", "retry-once", None, [], "TBD"):
            with self.subTest(eval_id=eval_id):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"][2]["frontend_review"]["eval_id"] = eval_id
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 1)
                self.assertIn("frontend_review.eval_id", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_empty_unknown_and_malformed_review_modes_are_rejected(self):
        for modes in ([], None, "screenshots", ["ci"], ["localhost", "ci"], [{}], [True]):
            with self.subTest(modes=modes):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"][2]["frontend_review"]["modes"] = modes
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 1)
                self.assertIn("frontend_review.modes", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_legacy_backend_needs_no_visual_review_but_cannot_publish(self):
        ticket = copy.deepcopy(EXAMPLE["tickets"][0])
        for field in CONTRACT_FIELDS:
            del ticket[field]
        plan = {"tickets": [ticket]}
        result = self.run_check(plan)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("legacy", (result.stdout + result.stderr).lower())
        for flag in ("--for-publication", "--contracts-only"):
            self.assert_rejected(plan, flag)
        del ticket["evals"]
        self.assert_rejected(plan)

    def test_publication_cannot_downgrade_contracts(self):
        plan = copy.deepcopy(EXAMPLE)
        del plan["schema_version"]
        self.assert_rejected(plan, "--for-publication")
        for version in (None, "2", 3):
            self.assert_rejected(dict(EXAMPLE, schema_version=version))
        self.assert_rejected(dict(EXAMPLE, main_sha="main"))
        self.assert_rejected(dict(EXAMPLE, requirements=[]))

    def test_all_delivery_kinds_require_each_section_even_without_flags(self):
        for kind in ("unit", "implementation", "contract", "doc", "documentation", "eval-infrastructure"):
            plan = copy.deepcopy(EXAMPLE)
            ticket = plan["tickets"][0]
            ticket["kind"] = kind
            with self.subTest(kind=kind):
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 0, result.stderr)
            for field in CONTRACT_FIELDS:
                with self.subTest(kind=kind, field=field):
                    original = ticket.pop(field)
                    self.assert_rejected(plan)
                    ticket[field] = original
        plan = copy.deepcopy(EXAMPLE)
        plan["tickets"][0]["kind"] = "contrcat"
        self.assert_rejected(plan)

    def test_malformed_or_placeholder_entries_fail(self):
        for field, bad in (
            ("upstream_seams", [{"source": "TBD"}]),
            ("upstream_seams", {"none_because": "?"}),
            ("downstream_consumers", [{"consumer": [], "interfaces": {}}]),
            ("out_of_scope", []),
            ("out_of_scope", [{"exclude": "Automatic retries", "until": "TBD"}]),
        ):
            with self.subTest(field=field, bad=bad):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"][0][field] = bad
                self.assert_rejected(plan)
        plan = copy.deepcopy(EXAMPLE)
        del plan["tickets"][2]["upstream_seams"][0]["prerequisite"]
        self.assert_rejected(plan)

    def test_consumer_requirements_catch_loss_even_with_nonempty_interfaces(self):
        for interfaces in (
            {"ImportResult.state": "interrupted or completed"},
            {"ImportResult.state": "interrupted or completed", "ImportResult.record_count": "str"},
            {**EXAMPLE["requirements"][0]["interfaces"], "ImportResult.history": "list"},
        ):
            with self.subTest(interfaces=interfaces):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"][0]["downstream_consumers"][0]["interfaces"] = interfaces
                self.assert_rejected(plan)
        plan = copy.deepcopy(EXAMPLE)
        plan["tickets"][0]["downstream_consumers"] = {"none_because": "The import is terminal."}
        self.assert_rejected(plan)
        self.assert_rejected(dict(EXAMPLE, requirements=EXAMPLE["requirements"] * 2))
        plan = copy.deepcopy(EXAMPLE)
        del plan["requirements"][0]["source"]
        self.assert_rejected(plan)

    def test_contracts_only_supports_isolated_tickets_and_declared_external_consumers(self):
        ticket = {
            "key": "import-guide", "kind": "doc",
            "upstream_seams": {"none_because": "This guide defines the first import format."},
            "downstream_consumers": {"none_because": "Readers use the guide directly."},
            "out_of_scope": [{"exclude": "Export guide", "until": "An export feature ships."}],
        }
        plan = dict(EXAMPLE, tickets=[ticket], requirements=[])
        result = self.run_check(plan, "--contracts-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_rejected(plan, "--for-publication")
        self.assertEqual(self.run_check(plan, "--contracts-only", "--for-publication").returncode, 2)
        self.assert_rejected(EXAMPLE, "--contracts-only")
        consumer = {"consumer": "TEAM-42", "interfaces": {"guide": "CSV header table"}}
        ticket["downstream_consumers"] = [consumer]
        plan["requirements"] = [dict(consumer, producer=ticket["key"], source="TEAM-42 / acceptance")]
        self.assert_rejected(plan, "--contracts-only")
        plan["external_consumers"] = ["TEAM-42"]
        result = self.run_check(plan, "--contracts-only")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_matrix_consumer_cannot_claim_to_have_no_upstream(self):
        plan = copy.deepcopy(EXAMPLE)
        consumer = plan["tickets"][2]
        self.assertEqual(consumer["key"], plan["requirements"][0]["consumer"])
        plan["tickets"] = [plan["tickets"][0], consumer]
        plan["requirements"] = plan["requirements"][:1]
        consumer["downstream_consumers"] = {"none_because": "The status is shown directly to users."}
        for flag in ("--for-publication", "--contracts-only"):
            with self.subTest(flag=flag):
                self.assertEqual(self.run_check(plan, flag).returncode, 0)
                broken = copy.deepcopy(plan)
                broken["tickets"][1]["upstream_seams"] = {"none_because": "Root ticket."}
                result = self.run_check(broken, flag)
                self.assertEqual(result.returncode, 1)
                self.assertIn(consumer["key"] + ".upstream_seams", result.stderr)

    def test_scope_fence_ends_at_next_section_or_end_of_body(self):
        key = EXAMPLE["tickets"][0]["key"]
        block = self.run_check(EXAMPLE, "--render", key).stdout
        self.assertEqual(self.run_check(EXAMPLE, "--check-body", key, body=block).returncode, 0)
        for extra in ("Also allow retries.", "```text\nAlso allow retries.\n```", "### Exceptions"):
            with self.subTest(extra=extra):
                self.assert_rejected(EXAMPLE, "--check-body", key,
                                     body=f"{block}\n{extra}\n\n## Evals\nRetry once.")

    def test_saved_body_must_preserve_the_rendered_contract(self):
        key = EXAMPLE["tickets"][0]["key"]
        result = self.run_check(EXAMPLE, "--render", key)
        self.assertEqual(result.returncode, 0, result.stderr)
        block = result.stdout.strip()
        self.assertEqual([line for line in block.splitlines() if line.startswith("## ")], [
            "## Upstream seams", "## Downstream consumers & required fields/interfaces",
            "## Hard scope fence (OUT of this ticket)",
        ])
        self.assertIn(EXAMPLE["requirements"][0]["source"], block)
        self.assertIn("ImportResult.record_count", block)
        body = f"## Outcome\n\nRetry imports.\n\n{block}\n\n## Evals\n\nRetry once."
        result = self.run_check(EXAMPLE, "--check-body", key, body=body)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_rejected(EXAMPLE, "--check-body", key, body=body + "\n" + block)
        self.assert_rejected(EXAMPLE, "--check-body", "gate-import", body=body)
        normalized = body.replace("```text", "```").replace("\n", "\r\n")
        self.assertEqual(self.run_check(EXAMPLE, "--check-body", key, body=normalized).returncode, 0)
        for lost in ("ImportResult.record_count", "## Upstream seams", "Cross-workspace deduplication"):
            with self.subTest(lost=lost):
                self.assert_rejected(EXAMPLE, "--check-body", key, body=body.replace(lost, ""))

    def test_frontend_review_still_requires_complete_eval_fields(self):
        plan = copy.deepcopy(EXAMPLE)
        del plan["tickets"][2]["evals"][0]["procedure"]
        result = self.run_check(plan)
        self.assertEqual(result.returncode, 1)
        self.assertIn("procedure", result.stderr)

    def test_every_ticket_kind_requires_its_own_eval(self):
        for kind in ("unit", "release", "group", "decision", "documentation", "research"):
            with self.subTest(kind=kind):
                plan = copy.deepcopy(EXAMPLE)
                plan["tickets"].append({
                    "key": "missing", "kind": kind, "frontend": False,
                    "outcome": "Record the agreed decision.",
                })
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 1)
                self.assertIn("evals", result.stderr)

    def test_incomplete_eval_cannot_hide_behind_another_ticket(self):
        for field in ("inputs", "procedure", "pass_condition", "evidence", "failure_check", "runner", "baseline"):
            with self.subTest(field=field):
                plan = copy.deepcopy(EXAMPLE)
                del plan["tickets"][1]["evals"][0][field]
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 1)
                self.assertIn(field, result.stderr)

    def test_unknown_threshold_and_placeholder_are_rejected(self):
        plan = copy.deepcopy(EXAMPLE)
        plan["tickets"][1]["evals"][0]["threshold_source"] = {"status": "approved-later", "source": "TBD"}
        self.assertEqual(self.run_check(plan).returncode, 1)

    def test_duplicate_keys_and_eval_ids_are_rejected(self):
        plan = copy.deepcopy(EXAMPLE)
        plan["tickets"].append(copy.deepcopy(plan["tickets"][0]))
        self.assertEqual(self.run_check(plan).returncode, 1)
        plan = copy.deepcopy(EXAMPLE)
        plan["tickets"][0]["evals"].append(copy.deepcopy(plan["tickets"][0]["evals"][0]))
        self.assertEqual(self.run_check(plan).returncode, 1)

    def test_empty_and_malformed_inventories_fail_without_traceback(self):
        for plan in (None, [], {}, {"tickets": []}, {"tickets": [None]}, {"tickets": [{"evals": [False]}]}):
            with self.subTest(plan=plan):
                result = self.run_check(plan)
                self.assertEqual(result.returncode, 1)
                self.assertNotIn("Traceback", result.stderr)

    def test_missing_and_malformed_files_return_input_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            command = [sys.executable, str(SKILL / "bin/check-evals"), str(path)]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)
            path.write_text("{not json}")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
