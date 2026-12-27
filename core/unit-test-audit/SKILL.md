---
name: unit-test-audit
version: 0.1.0
description: Audit unit tests for duplicate cases, redundant constant and private helper checks, brittle assertions or checks that cannot fail, stale mocks, flaky timing, shared state and expensive fixtures, with optional fixes that preserve regression coverage. Use when asked to "audit the unit tests", "find test bloat", "trim redundant tests", "clean up flaky or slow tests" or "/unit-test-audit". (kstack)
---

# Unit test audit

## When to invoke

Use `/unit-test-audit [path] [--fix]` to review a file, directory or the
project's unit suites. For one unexplained failure use `/investigate`.
For project gate results use `/health`.

- **Default** — report findings without editing the checkout. Run any probes
  that write files in a disposable copy.
- **`--fix` or an explicit request to fix** — apply verified changes to the
  requested tests and test fixtures only. Leave product code, CI, external
  services and publication alone. These limits are prompt-level.

## Establish what runs

1. Read the project instructions, testing guide, runner configuration and
   `.agents/stack.yml` when present. Record the revision, local changes,
   allowed commands and which checks belong to CI. Respect local resource
   limits and changed-file rules throughout, including during probes.
2. Inventory test files in scope, including new files. Compare discovery rules
   with actual test IDs from available reports or permitted focused collection.
   Check for shadowed names, unselected markers, missing extras, skips, expected
   failures and changed-file commands that selected nothing. Count definitions,
   parameter cases and executed tests separately.
3. With Python 3.9+, run `python3 <skill-dir>/bin/scan-python <path>` on each
   test root or file using the project's Python launcher. `<skill-dir>` is the
   directory containing this SKILL.md. The script compares definitions in
   the same module or class, including simple pytest parameter subsets, without
   importing tests. Directory scans select `test_*.py` and `*_test.py`. A
   nonzero exit means the scan was incomplete. Treat matches as candidates. Compare
   across files, generated tables and other languages with the project's tools
   or by inspection. Report any unexamined scope.

## Identify what each test protects

Group tests by behavior. For each suspect case trace the entry point, inputs
and fixture state through the implementation to the observable result. Name
the defect that should fail the test. Check its history and any references in
specs, regression records, scripts and CI before proposing a change. Use the
[worked examples](references/examples.md) for close decisions.

| Finding to check | Evidence to seek and possible repair |
|---|---|
| Duplicate or subset | Match the complete input tuples, defaults, marks, setup, side effects and assertions. Merge only equivalent cases. Preserve meaningful IDs and distinct boundaries. |
| Private helper or constant | Trace the same inputs through a public call. Keep unique threshold, format, compatibility and regression checks. A private name alone proves nothing. |
| Passes for the wrong reason | Look for comparisons of identical calls, expectations computed by the code under test, empty loops, mocks doing the work or a different guard rejecting the input first. Exercise the real path with independent expected values and a positive control. |
| Brittle assertion | Check the documented contract. Assert the relevant field, behavior or error cause. Preserve exact text, order or structure where required. Confirm intentional changes before updating any expected value. |
| Order, environment or timing failure | Reproduce alone, then with the triggering predecessor, seed, clock boundary or event order. Patch where looked up. Isolate databases, files and globals. Control clocks and await observable events. Restore patches and timers per case. |
| Slow cases | Use existing timings to separate collection, setup, call and teardown. Remove unintended live calls, real waits and repeat work. Share only immutable preparation and give each test fresh mutable state. Keep checks that exercise real production settings. |
| Apparently retired tests | Check non-test consumers, CLI and dynamic entry points, docs and promised contracts. Transfer live assertions to the current entry point first. Flag suspected dead code separately. Keep its coverage while its status is unresolved. |

## Prove each decision

- **Removal** requires a named surviving test for every protected behavior.
  For exact duplicates or strict subsets, show the case mapping and confirm
  the survivor actually runs. For other overlaps, introduce a narrow plausible
  defect in an isolated copy or in memory. Show the candidate and survivor
  both fail for the intended reason, then rerun the survivor with the candidate
  absent. A collection error, unrelated failure or unchanged coverage percentage
  proves no equivalence. For a check that cannot fail, restore the intended
  assertion if there is a contract to test. Otherwise show why it protects no
  behavior before dropping it.
- **Try to disprove overlap.** Vary just the differing input, source, boundary
  or configuration. Change a constant in both directions. If only the candidate
  catches a fault, keep it or transfer that case first. Keep unresolved cases.
  Check the final set together so two removals never rely on each other.
- **Repair** a weak check by showing a defect it misses, then showing that the
  repaired check detects it and passes against correct behavior. For flakes,
  reproduce the failing conditions before and after. For speed, compare
  repeated equivalent runs with the same selection and worker count. Separate
  measured savings from run-to-run variation.
- Never mutate the user's source tree for a probe. Use the same inputs and
  revision, including relevant local edits. Confirm the runner loads the copy.
  Discard temporary faults even after failure. If the real implementation
  violates the contract, preserve the reproducer and report the product defect.

## Apply and verify in fix mode only

Establish the focused baseline before editing. Make the smallest supported
changes. Preserve user edits. Never hide failures with skips, retries,
looser timeouts, blanket snapshot updates or weaker assertions.

Run the affected files and retained cases, including replacements outside a
deleted file when allowed. Run the project's permitted `gates.lint` and
`gates.test`. Name missing or null required keys and withhold that gate verdict.
Check what actually ran. Leave full-suite confirmation to CI where required.
Compare case IDs and available per-file line and branch coverage, investigate
any unexplained loss, and revert only your own unverified changes. Check the
final diff and references to moved or deleted tests.

## Report in both modes

Lead with the verdict and scope reviewed. For each finding give `file:line`
or test ID, the defect, evidence, and action taken or proposed. Include the
surviving test for removals and why any disputed cases stayed. Give commands,
results, before/after counts or timings where measured, and outstanding checks.
If no change is justified, say so. End with the next action or state completion.
