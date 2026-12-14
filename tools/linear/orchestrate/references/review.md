# Review decisions and final CI

## Checkpoint in the implementation child

Use the installed [pr-loop](../../../github/pr-loop/SKILL.md) with
`--orchestrated <absolute-journal-path>` only for a verified child. This
changes the step 3 handoff. Keep route, identity, authorship, graph checks,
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

- **P0 or P1 always requires correction and another independent round.** This
  wins over every other outcome, even after repeated disagreements or a cap.
  Require a reproducer and regression coverage. On a contested report isolate
  the failure, correct the underlying assumption or add a meaningful test
  proving the invariant, then review the resulting head. No waiver, empty
  commit, ticket substitution or automatic downgrade.
- For fresh P2 findings default to FIX. At the third consecutive P2/P3-only
  reviewed head, a repeated concern (even reworded), a disagreement or an
  oscillating fix, arbitrate before spending another round. Record an
  `arbitrate` event for an early P2 disagreement or semantic repeat, including
  the new evidence. Inspect P3-only
  reports immediately. Three is an inspection trigger, never a merge rule.
  Compare supported inputs, reachable failure, frequency, impact, regression
  risk, acceptance, contracts and reliability of the failing proof. Look for
  earlier fixes undoing one another. Prefer one invariant and regression tests
  covering both sides. A real blocker, including a misclassified P3, gets FIX
  and a fresh review. Every changed head requires review, even the last fix
  after `ROUNDS_EXHAUSTED`.
- For disproved findings retain counterevidence. For a real but nonblocking
  concern record the residual impact, why safe to ship now, and the verified
  ticket or dependent repair. Record one disposition per finding in original
  order. Never buy another round solely for cosmetic P3 churn. Never call
  a review containing P2 findings `CLEAN`. A parent acceptance is a separate
  `ACCEPTED_WITH_FOLLOWUPS` decision. It can account only for those exact
  adjudicated findings, never erase triage history, a requested change,
  unresolved blocking thread or a required approval.
- The child replies under its verified implementer identity. The parent may
  resolve an agent finding thread as maintainer only after checking the actual
  fix or documented disposition, the complete replies and the absence of newer
  objections. Verify the resulting thread state. Never bulk-resolve, dismiss
  a review or assume an outdated or answered thread is resolved. Preserve
  independent holds. An ignored finding never counts as disposition.

`ROUNDS_EXHAUSTED` is a checkpoint. Reconcile what was pushed, then resume
the same child and command immediately on an unreviewed fix. For `BLOCKED`,
diagnose the exact cause. Resolve repeats as above. Repair local gates,
evidence or integration gaps before re-entry. Requeue a permit timeout without
charging a round. A same-head review retry reuses submitted evidence.

## Dependent repairs and backlog

Fix acceptance failures and release blockers in place. If a necessary, important
repair is independently shippable **after** the source and shipping the source
alone is safe, create a scoped bug in the same project with a native dependency
and clear acceptance test. Register it with `fix` in this batch. Use a fresh
verified child under the same parent. Keep it waiting for the verified source
merge before dispatching implementation. Apply the same admission, plan, CI,
triage and merge rules. Never create circular dependencies. A prerequisite
cannot be postponed downstream.

For other valid follow-ups use the source project's Linear backlog under its
workspace contract. Search all states for duplicates using project, source
PR, path and root cause. Reuse an existing issue when appropriate. For a new
one include evidence links, severity, impact, reproduction, expected behavior
and regression test. Record a mutation ledger, resolve actual team/project and
status IDs, write once and read back links and relations. On uncertain writes
query before retrying. Record the ticket against the decision. Never promote
unrelated backlog work or file disproved findings as bugs.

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
