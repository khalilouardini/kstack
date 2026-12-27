# Review decisions and final CI

## Checkpoint in the implementation child

Use the installed [pr-loop](../../../github/pr-loop/SKILL.md) with
`--orchestrated <absolute-journal-path>` only for a verified child. This
changes the step 3 handoff. Keep route, identity, authorship,
permits, independent review, local gates, branch binding and push guards.
Never combine it with `--merge` or `--no-defer-ci`. For a verified no-CI
repository (`ci.checks: none`), skip all hold operations. Still require the
parent decision, frontend evidence where applicable and a final head check.

1. On PR creation send the number, owner/repo, branch, issue, workspace and
   full head to the parent for binding. Start the hold immediately through
   the existing controller, except in a verified no-CI repository. Do not add a
   bare label during PR creation. That would be an unowned hold. The PR-open
   event can start jobs before the hold. After `hold`, run `defer-ci quiet`
   with the same arguments until `CI_HELD`, before starting any review or
   fix. Recheck before each push. Never count canceled or skipped jobs as green.
2. At step 3, **before** an implementer pass or CI release, send the parent
   the verified `run-review` JSON, links, round/cap, ledger hits, current SHA
   and hold-state path. Yield the child while the parent decides. Persist the
   checkpoint outside scratch. On resume rebind and use the exact-head skip
   check, never pay twice for the same review. Carry all findings across caps.
3. Accept only the bound parent's decision for this issue, review ID and head.
   On FIX, follow steps 4–5 for the specified repairs and re-review the new
   head. For a ledger hit, include the old response, new evidence and concrete
   corrective action in the decision. Resume the affected repair under that
   decision without erasing the ledger or reposting an answered reply. For
   RELEASE, verify the journal's matching `VERIFY_CI` and follow the final
   gate below. Any drift returns control to the parent. Never release on a
   round cap, a stopped child, or an unverified message.

## Parent decisions

Read the diff, structured findings, prior replies, tests and **all** paginated
summary and inline evidence. Verify route, reviewer, submitted review ID,
marker, commit and current head independently before recording `review`.
Check for outstanding findings across earlier heads, including changes requested
and human comments. Unknown severity or missing evidence holds the decision.

Count one round per **distinct verified head** for this PR in the journal,
across invocations. Replaying the same review costs no round. The child's
`--max-rounds` budget never delays the parent's decision.

For a paired review, verify both submissions independently and record the
intact combined report once. Keep both IDs and links with the decision.
Use the primary `review_id` for later journal events. Give each finding
one disposition in combined order, using the highest severity reported for
the same path and normalized title. On resume require the same pair and
findings. A missing or conflicting submission holds release.

- **P0/P1 always block.** Require a fix and a fresh independent review of the
  new head, even past the cap. On disagreement isolate the failure and require
  a meaningful correction and regression test. No waiver, empty commit,
  automatic downgrade or ticket substitution.
- Round 1 defaults to FIX for a fresh P2. Arbitrate disputed or repeated
  concerns immediately, recording an early `arbitrate` event with the evidence.
  Inspect P3-only reports immediately. With no findings, check merge order.
- **After Round 2**, if no P0/P1 remains, **arbitrate immediately** on any
  remaining P2/P3 and default to **`ACCEPTED_WITH_FOLLOWUPS`**. Apply this
  even if Round 1 had blockers and on every later reviewed head. Do not buy
  Round 3 for non-blocking findings. Check reproducibility, impact, acceptance
  and regression risk. A real blocker or acceptance failure requires a fix
  and fresh review regardless of its reported severity.
- Record one disposition per finding in review order. Cite counterevidence
  for disproved reports and note cosmetic P3s once. For each valid non-blocking
  P2, explain why shipping is safe and file or reuse a bounded Linear follow-up.
  Before release, verify the link and give triage the decision, evidence and
  matching PR, head, review ID and finding. Parent acceptance never makes a
  P2 review `CLEAN` or waives required approvals, requested changes, unresolved
  blocking threads or other holds.
- Have the child reply under its verified implementer identity. Resolve an
  agent thread as maintainer only after checking the fix or disposition,
  complete replies and absence of newer objections. Verify the resulting
  thread state. Never bulk-resolve or dismiss reviews.

On `ROUNDS_EXHAUSTED`, reconcile pushes. Resume the same child immediately
for a required fresh review of an unreviewed fix. On `BLOCKED`, diagnose and
repair the specific hold before re-entry. Requeue permit timeouts for free.

## Linear follow-ups

Keep follow-ups in the source project's backlog under its workspace contract.
Search all states by project, PR, path and root cause. Reuse existing issues,
otherwise file one bounded issue per distinct cause with evidence links,
severity, impact, reproduction, expected behavior and a regression test.
For new or amended implementation, contract and documentation follow-ups,
apply the [standalone delivery checks](../../linear-roadmap-create/references/linear-writes.md#delivery-sections-and-read-back)
to proposed and saved bodies. A follow-up can depend on the reviewed PR
only as an unavailable prerequisite until verified on the default branch.
Verify team, project and status IDs, record each mutation, write once and read
back links and relations. Query uncertain writes before retrying. Never file
disproved findings, postpone prerequisites or expand this batch.

## Final CI

The parent alone authorizes release **per PR**, once its final integrated head
is next in the triage order, all review decisions are recorded and the frontend
gate passes. Send the child the exact review ID, head, base and evidence.
Run pr-loop step 3a using its existing saved state, release once, verify the
pinned executed jobs and ordinary CI checks on that SHA. For an adjudicated P2
apply the same gates and report the separate parent decision. Do not report
`CLEAN` for it. Never treat a missing, canceled or skipped release as success.

On a timeout keep polling the pinned run. Retry a proven transient CI failure
on that run only, then verify the latest attempt. For a real failure diagnose
it and, **before pushing** any repair or rebase on a released PR, archive
the run and record `repair` in the journal to revoke release. Run
`defer-ci rehold` at the still-current old head with the existing controller
arguments, then `quiet`. Keep the old run evidence. Rebind the new head, check
the hold, rerun local gates and review, and release again only at convergence.
No deliberate CI jobs during review. Independent preview providers and the
initial PR-open race are outside the label protocol. Disclose observed exceptions.
