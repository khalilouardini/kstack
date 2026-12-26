---
name: dispatch-implementation
version: 0.9.0
description: Start one approved Linear issue in an isolated branch and worktree, update its tracker status only after that evidence exists, and route a plan-only executor before implementation. Use when asked to "start this ticket", "tackle ISSUE-123", "dispatch this issue", or "/dispatch-implementation ISSUE-123". Not for choosing the next issue or certifying completion. (kstack)
---

# dispatch-implementation — one issue, one workspace, one truthful start

## When to invoke

An existing, approved Linear issue is ready for an implementation session.
Invoke as:

```text
/dispatch-implementation <ISSUE-ID> [--executor claude|codex|antigravity] [--model <name>] [--effort <level>] [--from-next <parent-session-id>] [--plan-only]
```

The exact issue identifier is required. Invoking this skill is explicit authorization
to create its isolated branch/worktree and perform the bounded start-status write
defined below. It is not authorization to merge, mark the issue complete, change
scope, or create another issue.

Not for deciding what to work on next (`next`), admitting a new feature (`spec` and
`linear-feature-intake`), repairing historical tracker drift (`linear-steward`), or
starting work that has no approved issue.

## Configuration and required access

For a `/next` handoff (`--from-next <parent-session-id>`), first read
`tools/linear/next/references/dispatch.md` from the physical stack root. Require
explicit `--executor`, `--model` and `--effort` matching the authorized proposal
or a recorded explicit user override. Keep each source with the handoff.
Before any workspace/status write, verify that this is the separate fresh ticket
child of the named `/next` session. Read back and report the actual executor,
concrete model ID, effort and context against the request.
Missing values, a mismatch or unavailable verification → stop with Dispatch blocked;
never choose a substitute or execute in the coordinator. Omitting the origin flag
does not waive this contract when the kickoff identifies a `/next` handoff.
For ordinary invocations, follow §4. Before writes, check that any explicit
executor, model and effort can be honored. With `--plan-only`, verify them
against the current session. Block unsupported or unverifiable requests
without substituting another executor or settings.

Read `.agents/stack.yml` from the consuming repository, then read the file named by
`workspace_contract` in full. Verify scope against `scope_doc` when configured
and the recorded owner decisions for the issue.

- Missing, null, or unreadable `workspace_contract` → **refuse**, naming the key.
- The contract must unambiguously identify the unstarted status for approved active
  work and the started status meaning "a branch or worktree exists". If it does not,
  stop and name the ambiguity; never guess a status name.
- Linear read/write access and local git worktree access are required. If either is
  unavailable, refuse before creating anything.

Use the contract's own mutation and evidence rules. This skill adds one narrow
authorization boundary: an invocation carrying an exact issue identifier authorizes
the single `unstarted → started` write after its branch/worktree exists. The ledger
and read-back remain mandatory; a second approval prompt for that one row is not.

## 1. Resolve the issue and prove it is startable

Before any git or tracker write, read
`tools/linear/next/references/selection.md` from the physical stack root.

1. Fetch the exact Linear issue with full acceptance, all relation pages, parent,
   children and project/milestone fields. Match the work to its ratified scope.
   Resolve newer owner decisions against older exclusions.
2. List the team's issue statuses and resolve their ids. Judge lifecycle by status
   type plus the workspace contract's meaning, never by a remembered name.
3. Inspect `git worktree list --porcelain`, local branches, and any visible open PRs
   for the issue identifier or its tracker-provided branch name.
4. Verify native Linear blockers, including those outside the project, and
   current repo blockers. Require the workspace contract's completion evidence.
   Check file overlaps with live work and reachability of required foundations
   on the default branch. Shared paths warn. Real dependencies constrain work.
5. Run the shared selector on that issue (`requested: 1`, no pairs). Preserve
   the assessment and exact overlapping paths. If a current workspace owns
   the issue, verify its identity and resume only that workspace. For a new
   start, require plan eligibility. Never start with unresolved native blockers,
   unknown ownership or unauthorized scope.

Then classify exactly one path:

| Observed state | Action |
|---|---|
| Active-milestone unstarted issue; no unresolved blocker; no existing branch/worktree | Start path below |
| Active-milestone unstarted issue; matching branch/worktree already exists | Reconcile its status to started, then resume that workspace |
| Started issue with matching branch/worktree or PR | Resume it; create nothing and do not rewrite the status |
| Started issue with no defensible implementation evidence | Stop and route to `linear-steward`; do not manufacture evidence |
| Backlog/future work | Stop; dispatch may not silently promote scope |
| Completed, canceled, or duplicate | Stop and report the terminal state |
| Unresolved blocker or ambiguous issue match | Stop and name the exact blocker or ambiguity |

One issue means one issue. Never create an executor-only tracking row, and never use
a parent/meta issue when an implementation child is the independently mergeable unit.

## 2. Create or recover the isolated workspace

Prefer the issue's tracker-provided branch name. Otherwise derive a readable branch
containing the issue identifier. Resolve the repository's default branch instead of
hardcoding one.

- If the branch is already attached to a worktree, reuse that exact worktree.
- If the branch exists but has no worktree, attach it to one; do not create a second
  branch for the issue.
- Otherwise create one branch and one sibling worktree from the resolved default
  branch.
- Refuse an occupied path, a branch claimed by unrelated work, or a dirty base whose
  state would leak into the new workspace.

After creation, read `git worktree list --porcelain` again and verify that the
expected branch and absolute worktree path are paired. The command returning zero is
not proof if the read-back disagrees.

## 3. Automatically mark the truthful start

Only after §2 proves the branch/worktree exists, print this one-row start ledger:

```text
| Issue | Field | From | To | Evidence | Reversible |
| <ID> | status | <unstarted> | <started> | branch <branch> in worktree <absolute-path> | yes |
```

Then, without a second approval prompt:

1. Resolve the target started-status id from Linear's status list and the workspace
   contract.
2. Update only the issue's status with the Linear issue-write tool.
3. Fetch the issue again and compare the returned status id/type to the target.
4. On mismatch, stop before launching an executor. Preserve the created branch and
   worktree, report that tracker state is stale, and make no further writes.

If the issue was already truthfully started, print an `Unchanged` row with the branch
or worktree evidence instead. If a matching branch/worktree existed while the issue
was unstarted, the same automatic ledger/write/read-back sequence applies.

This transition is **prompt-level orchestration**, not a hook: work started outside
this skill is not intercepted. The read-back is the proof that this invocation's
write landed; it is not a global guarantee about other sessions.

## 4. Route plan-only, then stop for approval

**`--plan-only` (prompt-level)** runs §1–3 unchanged, including the isolated
workspace and status ledger/write/read-back. Write the acceptance-cited plan
in the current session and stop. Launch no separate executor, implement
nothing and open no PR. A later implementation requires fresh checks and
approval of that exact plan.

**`/next` child (`--from-next`):** plan in this already verified ticket session
with the same plan-only boundary; launch no additional executor. Return the plan
and stop for approval, then resume this same child for its exact approved plan.
The `--plan-only` current-agent path above also means this child, not its parent.
Reuse verified approval for an unchanged exact plan instead of asking again;
changed scope, plan or evidence requires the existing approval checks anew.

For a verified implementation child in an explicitly authorized 2–3 ticket
`/orchestrate` batch, send the plan to the original `/next` parent. Its recorded
approval of the exact plan digest for this issue, session, worktree, base and
evidence satisfies this step. Verify the journal and parent message and recheck
build eligibility before resuming without a user prompt. Report revisions,
blockers, PR binding and loop checkpoints to that parent. Never approve your
own plan. This exception cannot promote a planning-only child to implementation,
expand scope or authorize child merges.

For ordinary non-`/next` invocations only, select the executor, model and effort
from explicit flags when supplied; set and read back the actual settings before
planning. Otherwise choose by
risk, ambiguity, relevant strengths, and expected horizon, and state the choice in
one sentence. Do not choose by task size alone.

For these ordinary invocations, launch the executor in the verified worktree
with a hard read-only/plan-only boundary:

- Claude: plan permission mode in the isolated worktree.
- Codex: read-only sandbox with a plan-only output contract.
- Antigravity requires a verified host-enforced read-only mode for this
  standalone launch. If unavailable, block and report the limitation.

The plan must cite the issue's acceptance criteria and name the files, tests, and
risks it expects to touch. It may refine the technical approach; it may not reopen
the product verdict or rewrite acceptance criteria.

Follow the [frontend review contract](../../../docs/frontend-review-evidence.md).
For frontend or mixed work, carry the ticket's review eval, chosen
localhost/screenshots mode(s), setup/navigation, representative states, pass
condition and evidence destination into the plan. Resolve missing contract details
before calling it complete; report gaps without silently rewriting acceptance.
Planning names future evidence; it does not require screenshots before work starts.

Return the plan. Unless verified approval for the unchanged exact plan already
exists, wait for the applicable approver above (user by default). Resume the
same scoped executor with write access only after rechecking scope, native
blockers, file scope and foundations against the approved plan. Verify that
the workspace still belongs to this issue. Do not create a replacement session
whose context can drift from the approved plan.

## 5. Lifecycle after the start

The implementation session owns code and tests, not tracker truth beyond evidence it
has actually produced.

- It opens a PR only as `identities.maintainer`, after the host-local check with
  `bin/resolve-identities` (CONVENTIONS.md §2), through `/land` or with that
  account's verified token bound via `GH_TOKEN` — never as the implementer or
  reviewer account, and never by relying on the active global `gh` account.
- If it opens a PR and the workspace contract defines a review status for that
  evidence, apply that transition with the same resolve → ledger → write → read-back
  discipline.
- For frontend or mixed work, produce the planned localhost demo and/or
  screenshots at the implemented revision before requesting review. Link the
  reproducible demo and/or retained screenshots from the ticket and PR, with
  observed results against the review eval. Passing tests or CI alone is
  insufficient. Affected UI changed by later fixes needs refreshed evidence.
- Never mark the issue completed. Completion remains governed by the workspace
  contract and an independent review, evaluation, or steward reconciliation.
- Never merge automatically.

The completion handoff reports: issue id and URL, executor/model/effort, branch, absolute
worktree path, current Linear status with read-back result, plan approval state, PR
if any, tests run, acceptance evidence (including frontend demo/screenshot links
and revision when applicable), blockers, and the next parent or human checkpoint.

## Refusals

- No exact existing issue → no dispatch.
- No unambiguous workspace status contract → no tracker write.
- No verified branch/worktree → no started status.
- Status write mismatch → no executor launch.
- Existing active workspace → resume, never duplicate.
- No plan approval → no implementation permissions.
- No independent completion evidence → never completed.
- Never create a second issue, rewrite scope, merge, delete, or archive.
