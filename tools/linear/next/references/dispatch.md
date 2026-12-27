# Mandatory /next dispatch proposal

Every `/next` result that hands off new engineering work must explicitly propose
dispatch: one separate child session per issue, nested under the main `/next`
session, with fresh context, the latest available Claude Opus (minimum Opus 5.5),
and effort **High** (`high`). This applies to default mode, `--parallel 1`, safe
runner-up kickoffs, every parallel track, single-track collapse, and planning
proposals outside the implementation batch. It is mandatory even without a dispatch
request. A paste-ready task paragraph alone does not satisfy it.

## Proposal and receiving session

For each engineering kickoff, include this self-contained dispatch envelope in
its paragraph, resolving values when the host exposes them:

> Proposed dispatch for <issue>: a separate Claude child session under this
> `/next` coordinator (<parent session ID/link>), fresh context (no inherited
> conversation), latest available Opus >=5.5 (<resolved model ID, or resolution
> pending>), effort High (`high`). In that child run
> `/dispatch-implementation <issue> --from-next <parent-session-id> --executor claude --model <resolved-opus-id> --effort high`
> <add `--plan-only` for a planning proposal>. Reread all three ticket sections,
> verify upstream code, decisions and downstream issues, then return the same
> ten-line plan in chat and a Linear `## Plan` comment. Stop for approval.
> Check `## Plan Check` replies before edits per dispatch §4. <Bounded kickoff.>

Verify the parent relationship using host session metadata. Never substitute
a conversation fork, inherited transcript, same-session execution or shared
session. Give the child only the issue-specific outcome, acceptance criteria,
scope, evidence sources, prerequisites, overlap risks, workspace instruction
and checkpoints. It follows [dispatch-implementation](../../dispatch-implementation/SKILL.md)
§§1–4 from live sources. Only the verified dispatcher writes the comment.
Selection stays read-only. With a pending or unverified required decision,
apply [selection.md](selection.md) before proposing any kickoff.

Resolve the latest supported Opus from the destination host's available models;
do not guess a newer model ID or treat a moving alias as proof of its resolved
version. Opus 5.5 is the minimum. Set `high` explicitly even if the host defaults
to another effort. Risk/size heuristics, repository defaults, and generic
dispatcher model selection cannot override these settings for `/next` handoffs.

`/next` proposes this dispatch; selection alone grants no launch, workspace,
tracker or implementation authorization. When the user authorizes dispatch,
use the host's documented session launcher, create the fresh child first, and
run the named dispatcher inside it. Verify and report actual child ID/link,
parent ID, context inheritance disabled, resolved model and `high` before the
dispatcher makes workspace/status writes. An explicit later user override takes
precedence; identify the changed setting rather than silently inferring one.

For `--plan-only`, "current agent" in the dispatcher means this verified ticket
child, never the `/next` coordinator. Ordinary dispatch also plans in that same
child and resumes it only after approval of its exact plan; do not introduce a
grandchild with different settings. In an orchestrated batch the parent reviews
and approves the exact plan. Outside it retain the human plan checkpoint.
Children never merge or certify completion.

If the host cannot create nested fresh sessions, select/verify Opus >=5.5, set
High, or read back the required settings, retain the proposal and mark
**Dispatch blocked: <missing capability/evidence>**. Unresolved parent/model IDs
are pending fields, never invented IDs or launch-ready commands. Do not fall
back to Codex, another Claude family, inherited context, or local execution.
This is prompt-level enforcement; no persistent session launcher is implemented
by this document.

## After launch

Run the completion check below **before** dispatch. Record the exact launch
set separately from optional kickoffs. Verify one started child per authorized
issue and reconcile missing launches without duplicating live ones.

Ordinary dispatch keeps the human plan checkpoint and grants no merge
authority. Use [orchestrate](../../orchestrate/SKILL.md) only when the user
explicitly delegates plan approval, review and verified merges for a named
batch of **2–3 implementation tickets** to the Claude Desktop parent. A
recommendation, dispatch alone, or a no-merge instruction never delegates
these decisions. Exclude planning, human, sequenced and unrelated active
work from the roster.

Before launching an authorized batch, verify a Linear project ID for each
issue, including in single-milestone mode. Without it the parent cannot run
project-filtered triage. Hold orchestration and offer ordinary dispatch.
For a verified roster, reserve a unique private journal before launch at
`${KSTACK_STATE:-$HOME/.kstack}/orchestrate/<run-id>/batch.json`. Give every
batch child its parent ID and the absolute journal path. Have it return its
exact plan to this parent, then on approval run its kickoff with
`--orchestrated <journal-path>` appended to `/pr-loop`. At step 3 the child
must report the review to the parent before any fixes or CI release.

After the last verified start, run `/orchestrate` once in this parent. If
already initialized, resume it. Keep the original children, project gates,
reviewer options and permits. Never merge a partial roster or start a
coordinator per child.

## Completion check

Before returning, require exactly one dispatch envelope occurrence per new
engineering kickoff issue ID; reject duplicate IDs even when they name the same
child. Then compare the kickoff and proposal ID sets for exact equality, and
require one distinct child per issue. Check every envelope for parent, fresh
context, latest Opus >=5.5,
explicit High, and the named dispatcher with `--from-next`, `--model` and
`--effort high`. Require the plan publication, approval stop and reply
check in every engineering envelope. Check each implementation kickoff for
explicit Fast mode requests under **Implementation kickoff** in `SKILL.md`, so a fresh
child can apply it from the kickoff alone. Include planning IDs. Exclude
sequenced and merely ranked issues without kickoffs. Fix missing envelopes before
answering. The output's usual length target never permits dropping them.

Human-only actions keep their human kickoff. Only an `ACTIVE` disposition
gets a session/branch/PR resume instruction. Include dispatch §§1 and 4 rechecks
before edits and §5 before review. Never create a duplicate to satisfy this
rule. If there is no new engineering kickoff, explicitly report
`Dispatch: none — <human action / resume existing work / no eligible work>`.
