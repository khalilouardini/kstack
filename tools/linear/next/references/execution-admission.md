# Execution admission from Linear

Use this contract for next, dispatch, wave, and their implementation, land and
review handoffs. Start with the requested issue and its incoming Linear
blockers. An in-scope issue with cleared prerequisites can proceed without a
roadmap entry, graph refresh, graph PR, or project-wide coverage audit. Keep the
existing scope, ownership, independence, exact-plan approval, review, merge and
release checks. This procedure grants no approval.

## Collect current evidence

1. Read the workspace contract, the relevant scope sections (including
   exclusions), the exact issue body and project or milestone, original owner
   decisions, and the project's documented approval and release criteria. Use
   the same authority for scope as before. A native relation or a selected
   ticket's status cannot authorize a scope change. Recheck unmerged
   implementation foundations using GitHub.
2. Follow every incoming `Blocked by` edge transitively, even across project or
   team boundaries. Use both relation directions as needed to establish the
   actual direction. Ignore related/duplicate edges for sequencing. Fetch
   complete relation pages for the closure only. Resolve each blocker using
   current completion evidence required by the workspace contract. For an
   engineering prerequisite that requires a merge, cite the merged PR and
   verify its merge commit is in the implementation base. Done or Canceled
   alone does not establish resolution. Include proof of applicable approvals or
   acceptance that the blocker’s completion requires. Missing evidence cannot
   satisfy a gate.
3. Check whether any documented policy covering this issue or its blocker
   closure requires additional approvals, evidence, stage-specific ordering or
   release checks. Read the original sources cited by the issue, scope and
   project rules. For legacy prose roadmaps, check the exact issue and applicable
   shared gates in the authoritative roadmap. Follow explicit cross-repository
   ownership. Consult the current owning graph for any such conditions if the
   source lives outside the implementation repository. Check local or pending
   gate references in authorized source material, even before publication.
   An absent mapping, an unrelated gate or project membership alone is not a
   gate. Unknown applicability from an unreadable authoritative source stops
   the affected candidate. Do not treat an optional viewer snapshot as policy.

Use the default helper for the selected candidates (or the considered pool when
assessing a batch). Fetch canonical main first. The helper also reads the
published typed index at that revision, if present, to detect relevant graph
conditions without a coverage audit. It recognizes a ticket-to-ticket
merge-before-start edge backed by the same live blocker as an ordinary dependency.
A graph-only prerequisite, a condition on an issue's merge, or draft graph
authorization routes that candidate to the existing graph check. An unaffected
candidate can proceed independently.

```text
python3 <stack-root>/tools/linear/next/bin/linear-admission check --repo <implementation-root> --ref <fresh-main> --transition <plan|build|merge> <snapshot.json>
```

The snapshot contains:

- `complete: true`, `checked_at` (UTC), `selected` (unique issue UUIDs) and
  `issues` (selected issues and their incoming blocker closures). Each issue
  has `id`, `identifier`, `project_id` (canonical UUID or null), `description`
  (full body, empty string if empty), `relations_complete: true` and
  `blocked_by` (unique UUIDs).
- Every selected issue has `policy: {state, source}`. Use `LINEAR` with
  citations only after the gate-source check above. Use `GRAPH_REQUIRED` when
  an applicable condition still relies on an existing roadmap, including a
  legacy or external graph. Unknown applicability is `UNKNOWN`.
- Every selected issue has `scope` keyed by phase. Each phase observation has
  `state` (`SATISFIED`, `UNSATISFIED` or `UNKNOWN`), `source` (original
  citation) and `condition` (the relevant authorized boundary, acceptance,
  approvals and merge/release conditions, with resolved evidence for gates
  due by that phase). Include future gates and their exact conditions while
  evaluating satisfaction only when due. Keep `condition` stable across rereads
  of unchanged evidence. A future release gate alone cannot delay planning.
- Each blocker has `completion: {state, source, kind}`, with the same states
  and a stable citation including merged PR/SHA or the other completion
  evidence required by the workspace contract. Use kind `MERGED` for a verified
  implementation merge.

The report contains separate candidate results. Use `ELIGIBLE` only with the
remaining checks for the current phase. `BLOCKED` and `UNKNOWN` cannot be
promoted to ready. For `GRAPH_REQUIRED`, or for an explicitly requested graph
source, apply [the existing graph publication contract](../../linear-roadmap/references/publication-gate.md#fresh-baseline-and-project-coverage)
to the affected candidate and refresh its live blockers too. If an applicable
condition is present only in a local or pending graph, use the authorized
explicit source procedure or stop that candidate. Full graph admission remains
available through the existing graph options.

Save the underlying observations and report outside the repository. Carry the
candidate's `conditions_digest` and the approved plan into the next phase.
Immediately before any write, re-read mutable evidence and run the applicable
phase check. Compare the approved **build** conditions with a fresh build report
before implementation or fixes. A changed condition or admission mode requires
reassessment and approval of the affected plan. Ordinary status updates, elapsed
time and unrelated main or tracker changes are not plan changes. Evaluate merge
and release conditions at those checkpoints. A Linear check cannot authorize a
review, merge or release.

For project-less work linked to a Linear issue, the same native blocker check
applies. Preserve the prior graph path for saved graph-based wave approvals.
Read-only review and investigation do not require execution admission.
