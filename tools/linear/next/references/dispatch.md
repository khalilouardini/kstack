# Mandatory /next dispatch proposal

Every `/next` result that hands off new engineering work must explicitly propose
one separate child session per issue, nested under the main `/next` session,
with fresh context and explicit executor, model and effort. This applies to
default mode, `--parallel 1`, safe runner-up kickoffs, every parallel track,
single-track collapse and planning proposals outside the batch. Include the
proposal even when the user only asks for a recommendation.

## Resolve the implementation settings

Resolve each setting independently for this invocation of `/next`. Explicit
flags override the corresponding key in the consuming repo's `.agents/stack.yml`.

| Flag | Project key | Missing or null |
|---|---|---|
| `--executor` | `dispatch.implementation_engine` | `claude` |
| `--model` | `dispatch.implementation_model` | Selected host's frontier model |
| `--effort` | `dispatch.implementation_effort` | `high` |

Run the installed skill's `bin/resolve-dispatch` with only the explicit flags
above. Pass the entire parsed `dispatch` block as JSON on stdin, or `null` for
a missing or null block. Reject duplicate keys while parsing the YAML. Keep
each value in one argument, including model names with spaces.
Never evaluate project data as shell text. For example, with `STACK_ROOT` set
to the physical kstack checkout, this requests Codex at medium effort.

```bash
printf '%s\n' '{"implementation_effort":"medium"}' | \
  node "$STACK_ROOT/tools/linear/next/bin/resolve-dispatch" --executor codex
```

A failed command, unknown key or repeated flag blocks dispatch. Report the
requested values and sources.
For a null model, identify the selected host's current frontier model from its
available models. Resolve aliases to concrete IDs. Check support for the
executor (`claude`, `codex` or `antigravity`), model and effort together.
Changing executor alone preserves any model and effort pins. Block if the
combination is unsupported or ambiguous. Keep `--fast` and review model
settings separate.

Before launching a build, verify the installed
[independent review route](../../../github/pr-loop/references/routing.md)
supports the executor. Without a route, retain the blocked proposal. A
planning-only request can still proceed if all its own checks pass.

## Proposal and receiving session

For each engineering kickoff, include this self-contained dispatch envelope in
its paragraph, resolving values when the host exposes them:

> Propose a separate <executor> child for <issue> under this `/next` coordinator
> (<parent session ID/link>), fresh context (no inherited conversation),
> model <request and resolved ID or pending>, effort <level>. Include the
> source of each setting. In that child run
> `/dispatch-implementation <issue> --from-next <parent-session-id> --executor <executor> --model "<resolved-id>" --effort "<level>"`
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

Selection alone grants no launch, workspace, tracker or implementation
authorization. When the user authorizes dispatch, use the host's documented
session launcher, create the fresh child first, and
run the named dispatcher inside it. Verify and report actual child ID/link,
parent ID, context inheritance disabled, executor, concrete model ID and
effort against the proposal before the dispatcher makes workspace/status
writes. Record any explicit later user override and recheck support.

For `--plan-only`, "current agent" in the dispatcher means this verified ticket
child, never the `/next` coordinator. Ordinary dispatch also plans in that same
child and resumes it only after approval of its exact plan; do not introduce a
grandchild with different settings. In an orchestrated batch the parent reviews
and approves the exact plan. Outside it retain the human plan checkpoint.
Children never merge or certify completion.

If the host cannot create nested fresh sessions or set and verify the
requested executor, model or effort, retain the proposal and mark
**Dispatch blocked: <missing capability/evidence>**. Unresolved parent/model IDs
are pending fields, never invented IDs or launch-ready commands. Do not
substitute a different executor, model, effort, inherited context or local
execution. Launch and verification are prompt-level. The resolver selects
only the requested settings.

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
context, executor, model, effort and their sources, and the named dispatcher
with `--from-next`, `--executor`, `--model` and `--effort`. Require plan publication,
the approval stop and the reply check in every engineering envelope.
Check that each implementation kickoff carries any explicit Fast mode request under
**Implementation kickoff** in `SKILL.md`, so a fresh child can apply it from
the kickoff alone. Include planning IDs. Exclude
sequenced and merely ranked issues without kickoffs. Fix missing envelopes before
answering. The output's usual length target never permits dropping them.

Human-only actions keep their human kickoff. Only an `ACTIVE` disposition
gets a session/branch/PR resume instruction. Include dispatch §§1 and 4 rechecks
before edits and §5 before review. Never create a duplicate to satisfy this
rule. If there is no new engineering kickoff, explicitly report
`Dispatch: none — <human action / resume existing work / no eligible work>`.
