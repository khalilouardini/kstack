# Review decisions and final CI

## Pre-code plan audit

Before recording `plan`, verify the child's [ten-line `## Plan`](../../dispatch-implementation/SKILL.md#one-plan-in-chat-and-linear).
Require exact paths, overlap risks and a numeric non-test LOC ceiling on
line `6. Files`. For each downstream ticket named in the issue, check its
required fields and interfaces against `5. Consumers` and `7. Contract`.
If the plan lists no consumers, verify that no dependents exist.
Reject incomplete plans and any deferred-milestone logic. Return rejected
plans to the child before coding. This audit is prompt-level.

Before accepting Round 1, independently compare added non-test LOC and
every changed file (including tests) in the full diff from the approved
base to the reviewed head against line `6. Files`. Hold acceptance if the
count exceeds the ceiling or any path is unlisted. Require a narrower diff
or a revised, approved plan. `loop-guard` takes Round 1 as its baseline,
so `DIFF_GROWTH_CAP` and `SCOPE_DRIFT_CAP` detect only later expansion.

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
   checkpoint outside scratch. Carry all findings across caps.
   On resume, repeat preflight and branch binding. Reverify the saved head,
   route, submitted IDs and findings against all pages of live reviews and
   comments, including both receipts for a pair. On an exact match resume
   the pending step 3 decision directly. No new review or cap override is
   needed to apply that decision. On drift stop and reconcile with the parent.
   Each new review still starts at step 1.
3. **Prompt-level** — never auto-fix or push a fix without the bound parent's
   explicit `FIX` for this issue, review ID and head. Never edit deferred
   or arbitrated P2s. Never revoke a CI release. On `FIX`, follow steps 4–5
   for the specified repairs only, then re-review the new head subject to
   the review limits. For a ledger hit, include the old response, new evidence
   and concrete corrective action in the decision. Resume the affected repair
   without erasing the ledger or reposting an answered reply. For
   RELEASE, verify the journal's matching `VERIFY_CI` and follow the final
   gate below. Any drift returns control to the parent. A round cap, stopped
   child or unverified message never authorizes release.

## Parent decisions

Read the diff, structured findings, prior replies, tests and **all** paginated
summary and inline evidence. Verify route, reviewer, submitted review ID,
marker, commit and current head independently before recording `review`.
Check for outstanding findings across earlier heads, including changes requested
and human comments. Unknown severity or missing evidence holds the decision.

Count one round per **distinct verified head** for this PR in the journal,
across invocations. Replaying the same review costs no round. The child's
`--max-rounds` is per invocation. The [journal](journal.md) enforces
`start.max_rounds` (default 3, integer ≥ 1) independently per track.

For a paired review, verify both submissions independently and record the
intact combined report once. Keep both IDs and links with the decision.
Use the primary `review_id` for later journal events. Give each finding
one disposition in combined order, using the highest severity reported for
the same path and normalized title. On resume require the same pair and
findings. A missing or conflicting submission holds release.

- **Check the cap first.** With any findings at the cap or after an override
  fix, including P0/P1 or P3 alone, the helper returns `ESCALATE_HUMAN`.
  Keep CI held, send the [Escalation Card](#escalation-card) and stop this
  track until the decision arrives. With no findings, check merge order.
- **Ruthless materiality & stop bias** (prompt-level). Before ordering `FIX`,
  identify live importers, count affected records in real stored and fixture
  datasets, and check the ticket's explicit negative controls. Cite the
  evidence for each finding. Missing evidence does not establish zero impact.
  If a finding affects zero real records or only an unconsumed module outside
  explicit acceptance controls, never expand scope or bundle “small” P2s
  into another round. Arbitrate and defer valid non-blockers to the backlog.
  If such a finding is labeled P1 and there is no P0, record `escalate`
  from `FIX_AND_REREVIEW` with the impact evidence. This puts the track in
  `ESCALATE_HUMAN` even below the cap. Send the card and withhold `FIX`
  and CI release until the parent records `human_override`.
- Below the cap, confirmed P0/P1 blockers require a fix, a regression test
  and fresh independent review. No empty commit or automatic downgrade.
- For Round 1 P2s, order `FIX` only for fresh findings that pass the impact check.
  Arbitrate disputed or repeated concerns immediately. Record the early
  `arbitrate` event for P2 without P0/P1. Inspect P3-only reports immediately.
- **After Round 2**, if no P0/P1 remains, **arbitrate immediately** on any
  remaining P2/P3 and default to **`ACCEPTED_WITH_FOLLOWUPS`**. Apply this
  even if Round 1 had blockers, unless the helper escalates. Do not buy
  Round 3 for non-blocking findings. Check reproducibility, impact, acceptance
  and regression risk. If arbitration uncovers a real blocker, hold and
  request a human decision before another fix.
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

On `ROUNDS_EXHAUSTED`, reconcile pushes and resume the same child only
for an authorized, unreviewed fix within both the journal and `loop-guard`
limits. Return a guard block to the parent with its card. Never reset the
guard or journal to resume. Requeue permit timeouts for free.

## Escalation Card

For `ESCALATE_HUMAN`, an unresolved arbitration or a guard cap, send ten
lines. Fill unknowns explicitly. Keep other tracks moving independently.

```text
PR       <issue and PR link>
Head     <reviewed SHA and review IDs>
Round    <distinct heads / track max_rounds>
Reason   <action or guard reason code>
Findings <counts by severity and contested finding>
Evidence <reproduction, tests and prior replies>
Files    <affected paths and repeat counts>
Growth   <initial and current production additions>
CI       <hold or release and run evidence>
Decision <fix once, arbitrate or park?>
```

The parent verifies the dated human instruction (prompt-level). Record
`human_override` only when the journal action is `ARBITRATE` or `ESCALATE_HUMAN`.
Bind the evidence to the current PR, head and primary review ID.

- `fix` adds one to this track's cap and permits one new head. Issue a
  scoped `FIX`. Any findings on that head re-escalate. A separate guard
  cap needs explicit human authorization for `--override-cap` on that round.
- `arbitrate` allows inspection and release with verified dispositions for
  **every** finding. For a contested synthetic P1, link the human decision
  and counterevidence against the live contract. Preserve unresolved
  blockers and all independent triage, approval and CI requirements.
- `park` leaves the track in terminal `PARKED` with no release or merge.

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
pinned executed jobs and ordinary CI checks on that SHA. For an adjudicated
P1 or P2 apply the same gates and report the separate parent decision. Do not report
`CLEAN` for it. Never treat a missing, canceled or skipped release as success.

On a timeout keep polling the pinned run. Retry a proven transient CI failure
on that run only, then verify the latest attempt. For a real failure diagnose
it. **Before pushing** any repair or rebase on a released PR, require the
parent to archive the run, record `repair` to revoke release and issue an
explicit `FIX`. Run
`defer-ci rehold` at the still-current old head with the existing controller
arguments, then `quiet`. Keep the old run evidence. Rebind the new head, check
the hold, rerun local gates and review, and release again only at convergence.
No deliberate CI jobs during review. Independent preview providers and the
initial PR-open race are outside the label protocol. Disclose observed exceptions.
