---
name: next
version: 0.15.0
description: Recommend one scoped Linear issue or a compatible parallel batch using live blockers, active work and file overlaps. Selection is read-only. Propose fresh child sessions and delegate merges only for an explicitly authorized small batch. Use when asked to "pick my next ticket", "what should I work on next", or "what can I run in parallel". (kstack)
---

# next — what to pick up now

## When to invoke

Someone needs to decide what starts now, and the tracker holds more open work
than fits in one head. Invoke as
`/next [<milestone-id>|any] [--project "<name-or-id>"]... [--parallel [N]] [--accept-overlap <PR#>]... [--fast] [--executor claude|codex|antigravity] [--model <name>] [--effort <level>]`.
Use `/triage` for unfinished GitHub work, `/spec` for a new idea's scope
and `/linear-steward` for tracker repairs.

Recommend **one** issue and show up to two runners-up for context. With
`--parallel [N]`, recommend the largest compatible batch of up to N issues
(default 3), naming any integration obligations.

## Parent handoff

Read [references/dispatch.md](references/dispatch.md) on every invocation.
Selection is read-only. Propose a fresh child session under this `/next`
parent for each new engineering kickoff. Resolve and announce its executor,
model and effort from explicit flags, then the project's `dispatch` block,
then documented defaults. Keep ranking and reviewer settings independent.
Apply the completion check even for a single issue or a planning proposal.

After authorized dispatch, follow [After launch](references/dispatch.md#after-launch).
Ordinary dispatch leaves plan approval and merging with the human. Run
[orchestrate](../orchestrate/SKILL.md) in the Claude Desktop parent only for
an explicitly authorized batch of 2–3 implementation tickets, once all
selected children have started.

`/pr-loop` defaults to Fast mode for Codex reviewers. `/next --fast` still
carries an explicit request in the current recommendation and its handoffs.
Fast mode uses additional Codex credits. See **Implementation kickoff** for
the review command.

## Project filters — `--project "<name-or-id>"` (repeatable)

Read `tools/linear/next/references/project-resolution.md` from the physical
stack root and follow it top to bottom, using **open issues** as the state
restriction. If unreadable, stop. It owns argument validation, access/team
resolution, canonical project-ID union, membership verification and pagination.

With filters and no positional milestone (or `any`), consider each issue under
**its own authorized milestone**; do not narrow the pool to the active milestone
or let a winner seed one milestone. With an explicit positional milestone, apply
it as an additional restriction across the selected projects. Project names are
selection boundaries, **not scope authorization**: neither a release-looking
name nor membership makes an issue IN. Map `projectMilestone.id` plus project ID
to the scope doc's milestone and ratified IN line. If tracker milestones use a
different vocabulary, use an explicit mapping in the scope/workspace contract;
never equate a project with a milestone or guess from similar names. An issue
with null or unresolved milestone is ineligible unless the contract explicitly
assigns its scope to a milestone. Report unmapped issues and TBD/non-binding IN
lists as unauthorized; fail closed if the mapping data could not be fetched.

Without `--parallel` (including `--parallel 1`), project filters still yield one
recommendation and at most two runners-up. With `--parallel`, select **one
combined batch**, using the cross-project checks below. Without project filters,
the existing single-milestone resolution remains unchanged.

Examples:

```text
/next --project "Road to MVP-2" --project "MVP-2 stretch" --project "MVP 2.3" --parallel 5
/next <milestone-id> --project "Road to MVP-2" --project "MVP-2 stretch" --parallel 3
/next --project "<project-id>"                  # one recommendation
/next any --parallel 3                        # legacy single-milestone batch
/next <milestone-id>                          # legacy single recommendation
```

For focused offline validation, use [references/validation.md](references/validation.md).

## Shared eligibility and overlap policy

Read [references/selection.md](references/selection.md) before assessing candidates.
Use the same checks as `/dispatch-implementation`. Collect the complete
filtered pool, run its deterministic selector, and retain all exclusion reasons.
Use the returned IDs; priority is a tie-break after feasible cardinality.

Shared file paths warn equally for candidates selected together and already-active
work. Real dependencies, required unmerged foundations and incompatible changes
remain constraints. Preserve exact overlap paths in plan risks and Pending overlap
PR sections, with fresh-main rebase, gates and changed-head review before merge.
`--accept-overlap <PR#>` is an optional compatibility annotation, not permission
needed for ordinary overlaps. Each explicit value must be a positive decimal PR
number, OPEN at observation. Require complete evidence for every explicitly
named PR. Refuse missing, invalid, closed or nonexistent values. Deduplicate
reads without discarding original command tokens. Read
`tools/linear/next/references/pr-file-snapshot.md` from the physical stack
root for complete diffs. For other external work, missing diff evidence is
an unverified warning. Still establish ownership and technical dependencies.

## Configuration — read `.agents/stack.yml` first

Read `.agents/stack.yml` at the consuming repo's root (schema: kstack
`CONVENTIONS.md` §2) before touching the tracker:

- **`scope_doc`** — the scope/priority contract every candidate is gated against.
  Missing, null, or unreadable → **refuse**, naming `scope_doc`. There is no
  fallback: without it this skill ranks on tracker priority alone and calls the
  result a decision, which is exactly the drift it exists to catch.
- **`workspace_contract`** — the tracker's own rules doc (access path, status
  vocabulary, what `Done` requires, milestone semantics). Read it when set, and
  prefer its access and verification path over anything restated here — one path
  for every Linear skill beats a second set of rules maintained per skill. Null
  or missing is **not** a refusal: use the access path below and say in the output
  that no workspace contract was configured.
- **`issue_prefix`** — the issue-key prefix (e.g. a three-to-five letter team
  code). Used only to sanity-check that the rows you got back belong to the team
  you asked for (trap 1). Missing or null is a sanctioned degradation: skip that
  check and say so.

Missing `.agents/stack.yml` altogether → refuse and name the file.

## Hard rule: read-only

> **Never create, close, re-open, reassign, re-estimate, or comment on an issue,
> and never write a status update.** This skill reads the tracker and writes
> nothing to it.

**Enforcement honesty:** this is **prompt-level** — the Linear write tools
(`save_issue`, `save_comment`, `save_status_update`, or the equivalent GraphQL
mutations) are reachable from most hosts and nothing blocks the call. A host that
runs this skill with those tools withheld makes it tool-list-enforced; say which
case you are in if the user asks.

## How this differs from `triage`

| | `triage` | `next` |
|---|---|---|
| Source | GitHub — PRs (default), branches/worktrees on request; optional Linear project selection | Linear — issues, cycles, projects |
| Direction | Backward. What did we leave unfinished? | Forward. What should start now? |
| Output | A scored roster of everything | One recommendation plus two runners-up — or, under `--parallel`, an N-track batch |

If the answer is "finish something already in flight," say so and hand off to
`triage` — but say *which* thing, not "check your open PRs."

## Reaching Linear

For access and canonical team resolution, follow
`tools/linear/next/references/project-resolution.md` (Access and team), including
when no project filter was supplied. The connector may additionally need cycle
and milestone reads for the ranking below.

Read **open issues across the team**, not just the active cycle, and paginate.
With project filters, restrict the candidate queries to the resolved project IDs
as well. Verify IDs and membership using the project-filter procedure; a connector
name filter is not proof. Fetch blocking neighbors outside those projects (and
outside the team when linked) to establish their state and transitive dependencies.
The project union limits recommendations, not the dependency evidence.

Apply the resolved canonical team constraint to every candidate query. For
the example below, resolve `TEAM_KEY` from that verified team; never use a
workspace-wide state-only query.

```bash
# Base query without project filters; TEAM_KEY resolved above — never unscoped
curl -s https://api.linear.app/graphql \
  -H "Authorization: $LINEAR_API_KEY" -H "Content-Type: application/json" \
  -d '{"query":"query($after:String,$team:String!){ issues(first:100, after:$after, filter:{team:{key:{eq:$team}}, state:{type:{nin:[\"completed\",\"canceled\"]}}}) { pageInfo { hasNextPage endCursor } nodes { id identifier team { id key } title priority estimate dueDate state { name type } assignee { name } cycle { name endsAt isActive } project { id name } projectMilestone { id name targetDate } labels { nodes { name } } relations { pageInfo { hasNextPage endCursor } nodes { type relatedIssue { identifier state { type } } } } inverseRelations { pageInfo { hasNextPage endCursor } nodes { type issue { identifier state { type } } } } } } }","variables":{"after":null,"team":"'"$TEAM_KEY"'"}}'
```

For project-filtered GraphQL reads, extend the base query with a project-ID
variable/filter using the available schema, or run one ID-filtered query per
resolved project and union the verified results. Do not run this team-only
example unchanged and present it as a project-filtered query.

Follow `pageInfo.hasNextPage` / `endCursor` until exhausted, including
separate pagination for both relation lists on each issue. Restrict blockers
to relations of blocking type. `relations` gives what this issue blocks and
`inverseRelations` gives what blocks it. Related and duplicate links alone
never block work.

**Fail closed on any missing ranking input.** If pagination is truncated, or
relations, project, or milestone data is unavailable for the candidate set, say
which input is missing and that the ranking is unreliable. Do not rank on the
subset you happened to receive — a confident recommendation from partial state is
worse than no recommendation, because nothing in the output shows what was absent.

If neither path is available, **stop and say so**. Do not recommend a next step
from the repo alone and present it as if it came from the tracker — that is a
fabricated source, and it is the one failure mode that makes this skill worse
than useless.

### Two Linear traps, both load-bearing

1. **Name resolution fails OPEN.** Filtering by a team, project, or cycle *name*
   can return HTTP 200 with the filter field silently unset — you get everything,
   ranked as if it were the filtered set. `&amp;`-containing names never resolve
   at all. **Always verify the filter applied**: check the returned rows actually
   belong to what you asked for before you reason over them (with `issue_prefix`
   set, every identifier should carry that prefix).
2. **Milestone `progress` derives from issue closure**, not from real completion.
   A milestone reading 100% means its issues are closed, which is not the same
   claim. Never quote milestone progress as evidence that something works.

## Procedure

1. **Read the file named by `scope_doc`, in full, every run.** Do not answer from
   memory of a previous run, and do not carry a section map in your head — owners
   amend the document and section numbers move. Read the headings you actually
   find and cite them as the document numbers them. You need, by role rather than
   by number:

   | Role | What it holds |
   |---|---|
   | **Gates and their dates** | The milestones and when each is due |
   | **Active-milestone IN list** | The lines a recommendation for the active milestone must cite |
   | **Later-milestone IN list(s)** | Real work, wrong milestone |
   | **Known blockers** | Repo-level blockers the tracker does not know about |
   | **Decision log** | The dated log of ratified decisions and releases |

   If the document's structure disagrees with this table, **the document wins**
   and you say so.

   **Without project filters, resolve the target milestone** from the argument — a milestone id the scope
   doc defines, or `any` (whichever milestone the winning candidate serves). With
   no argument, the target is the **active** milestone: the earliest gate the
   decision log does not record as released. **A passed date does not advance it**
   — an unreleased gate whose date has gone is *overdue* and still active. Compute
   days to *that* gate; if it is negative, write `overdue by N days`, never "soon"
   or "coming up".

   With project filters, resolve each candidate as described under **Project
   filters**; only an explicit positional milestone restricts that union.

   A gate whose entry carries no date, or whose IN list the document marks as
   under redefinition or TBD, is reported as such rather than given an invented
   one.

2. **Pull tracker state — all of it.** Every open issue on the team (not only the
   active cycle), restricted to the verified project union when filters are set, paginated to exhaustion, each carrying priority, estimate,
   state, assignee, due date, cycle, **project, project milestone and its target
   date, and both directions of its blocking relations**. Verify the filter
   actually applied (trap 1). If any of those inputs is missing, fail closed per
   "Reaching Linear" rather than ranking on what arrived.

   Fetch descriptions, acceptance, parent and children. Check branch,
   worktree and PR ownership, required foundations on the current default
   branch, and file overlaps with active work. An assignee or status alone
   cannot establish ownership. Missing file scope permits authorized planning
   to map files, never a claim of implementation independence.

3. **Gate each candidate against the contract.** An issue that does not trace to a
   line in its resolved milestone's IN list is not that milestone's next step
   regardless of its tracker priority. **When tracker priority and contract scope
   disagree, say so loudly** — that disagreement is usually the most useful thing
   on the screen, because it means the board has drifted from what was ratified.
4. **Check blockers before recommending.** If the strongest candidate is blocked,
   recommend *the unblocking work* instead and name what it releases, only if
   that work passes the same project/team and scope gate. Otherwise report the
   external prerequisite without making it a selected track. Apply the
   [decision checks](references/selection.md) before selection and on resume,
   including when an upstream decision ticket is closed.

   - **Native Linear blockers** from `inverseRelations`. An open blocker
     excludes even a planning kickoff. Verify completion evidence under the
     workspace contract and follow transitive blockers outside the project.
   - **Repo-level blockers** in the scope doc's known-blockers section, which the
     tracker does not know about.

   > **Verify every known-blockers row against the current repository before it
   > changes a ranking.** That section is prose, not a query; it records what was
   > true when written and nothing invalidates a row when the work merges. Check
   > the cited file, or `gh pr list --state merged --search "<the PR it names>"`,
   > before treating a row as open.

   A stale blocker is not a harmless one. It makes this skill recommend unblocking
   work that is already merged, or de-prioritise a candidate that is in fact ready —
   and the output looks identical either way, because the citation is to a file that
   still exists.

   > **Worked example (OGUR).** A known-blockers row recorded that only one report
   > pack was served end to end. The PR that fixed it merged on 2026-08-05 and the
   > row still read as open five days later, so every run in that window
   > de-prioritised work that was in fact ready. Nothing in the output showed it,
   > because the row cited a file that still existed.

   If a row cannot be verified, say so and rank without it rather than assuming it
   still holds. Report any row found stale — that is a finding about the contract,
   and it is worth more than the recommendation it changed.
5. **With project filters, prefer authorized active release work** over later or
   stretch work: derive active/unreleased gates from the scope doc and decision
   log, not project names or passed dates. Within that release tier, prefer work
   that unblocks other work, then the critical path, then the rest. Without
   filters, **prefer work that unblocks other work**, then work on the critical path, then
   everything else. A two-hour task that releases four tickets beats a one-day
   task that releases none.
6. **Non-engineering items count.** If the binding constraint is "nobody has asked
   the customer who gets logins," that is the next step, and it is not a ticket.
   Say it anyway.

## Parallel mode — `--parallel [N]`

Bare `--parallel` means N = 3; `--parallel 5` overrides. The flag composes with the
milestone argument — `/next <milestone-id> --parallel 3` is valid.

Validate N as an integer from 1 to 12 before selection. Refuse any other
value and quote it. `--parallel 1` is default mode. This limit bounds
recommendations only. It grants no launch, test concurrency or merge authority.

### Resolving `any` for a batch without project filters

`any` is defined in step 1 as "whichever milestone the winning candidate serves,"
and parallel mode has no winning candidate — so that definition does not survive
the composition `/next any --parallel 3` unaided. Left undefined it is circular:
the target milestone must be known to gate candidates, but it would depend on a
candidate chosen after gating.

**Without project filters, a parallel batch is always single-milestone.** Under `any`, resolve the
milestone *before* selecting tracks: gate every candidate against each milestone's
IN list, rank the gated candidates by step 5's preference, and take the milestone
the top-ranked one serves. The batch is then drawn from that milestone alone, and
the output's single `Gate` and `Contract` line describes it truthfully. **Name the
resolved milestone and say it was resolved from `any`**, so the reader can see a
choice was made on their behalf.

This is the one place the top-ranked candidate does seed something, and it is not
the batch — it fixes the *scope*, after which cardinality is maximized within that
scope exactly as below. Without project filters, a batch spanning two milestones is never emitted: the
output cannot describe it in one gate line, and "these five things are next" across
two different gates is not a decision anyone can act on.

**Configuration and steps 1–4 of the Procedure are unchanged.** Read
`.agents/stack.yml`, read the file named by `scope_doc` in full, pull tracker state
to exhaustion, gate every candidate against its resolved milestone's IN list (one target
without project filters, per issue with them), verify
both kinds of blocker. Parallel mode changes what happens *after* the gating, never
the gating itself, and the hard read-only rule above covers it unchanged.

### Selecting the tracks

Read active work across the repository and record ownership, dependencies and
external overlaps using references/selection.md. Throughout this handoff,
only the selector's `ACTIVE` disposition gets a resume instruction. Report
blocked or unknown work separately even when a live branch or PR exists.
Collect complete candidate and pair assessments, including semantic conflicts;
run `node <stack-root>/tools/linear/next/bin/select-candidates <input.json>`.
Unknown candidate scope permits authorized read-only planning but not an
implementation independence claim. Shared filenames alone are warnings.

From the gated, unblocked, inactive candidates, compute the **largest mutually-compatible
set of size ≤ N** — maximum cardinality, not merely a set nothing can be added
to. Step 5's preference (work that unblocks other work first, then the critical
path, then the rest) breaks ties **among the batches that are already largest**;
it does not choose the first track and let the rest fall out around it. With
project filters, compare equal-size batches first by the number of authorized
active-release tracks, then by step 5's remaining preferences. Later work fills
spare capacity only when independent; do not reserve one slot per project.

Check every pair across all projects and milestones. If a top-ranked issue
conflicts with two otherwise compatible issues, prefer the larger batch and
explain why the top issue was excluded. If the selector exhausts its search
budget, report the bound and uncertainty.

A pair is independent only when all four hold:

1. **Neither issue is blocked** by a native blocker or a repo blocker that
   survived re-verification. Check relation type as in **Reaching Linear**.
2. **No dependency path between them**, direct or transitive in either direction — again blocking type
   only, by the same reasoning. Follow blocking neighbors outside the selected
   projects too; missing relation pages or neighbor state cannot prove independence.
3. **No shared not-yet-merged foundation.** Two issues stacked on the same open PR
   are not independent: a stacked PR's `MERGED` state proves nothing about the
   default branch, because the base can merge out from under it and strand the
   code off it. Verify required foundation code is reachable from the current
   default branch; an open/unmerged foundation blocks starting even one dependent
   track. Do not substitute a stacked PR's merged label for reachability.
4. **Scopes executable in isolated worktrees.** Establish concrete file scopes
   from issue descriptions, parent/child structure, repository mapping and existing
   diffs. Assess actual incompatible changes as pair constraints. Sharing a file
   alone is an integration warning. If candidate scope is unknown, use the
   authorized planning queue to map it; do not invent a disjoint file list.

   **A container issue is not an executable track.** A parent carrying open
   children (workstream containers are exactly this shape) is a grouping, not a unit of work, and it
   is never isolated from its own children. Select the leaf, never the container,
   and never both.

**Never pad the batch to reach N.** Fewer tracks than requested is an expected
outcome and is reported as one — `3 requested, 2 passed` is a result, not a
failure. If exactly one candidate passes, say that parallel mode collapsed to a
single track and emit the ordinary default-mode output rather than a one-row batch.
If none passes, say so and name what they are all waiting on.

### Per-track handoff

Every rule in **Agent handoff** applies per track, and one paragraph per issue
still means one paragraph per issue. Additionally:

- **Each *engineering* track names its own branch and its own distinct worktree
  path in the kickoff.** Several
  agent sessions in one working directory is the concurrency hazard this mode
  exists to manage, not to create. A fresh worktree may need the repo's install
  step re-run before its checks pass.
- **Human actions** get a short execution kickoff without an invented issue
  ID, estimate, branch or worktree. Require an IN line and, with project
  filters, an explicit project and milestone assignment from the contract.
  Recheck known blockers. State why no other track depends on this action and
  why it depends on none of them. If uncertain, sequence it. Propose a title
  for untracked work without creating the issue.
- **`ACTIVE` work** gets a resume instruction for the named branch or PR.
  Do not count it as a new track.

## Agent handoff

After ranking, explicitly propose dispatch for the recommended engineering work
using the mandatory session contract in references/dispatch.md. Include its
self-contained dispatch envelope in every paste-ready kickoff paragraph.

- Write **one short paragraph for the #1 issue**. Include its tracker outcome,
  acceptance criteria, scope, prerequisites, validation and the
  **Implementation kickoff** instructions below. Use the same format per
  selected engineering track.
- For authorized planning outside the implementation set, include
  `--plan-only` in the dispatch command, name the gap to resolve and stop
  at the acceptance-cited plan. Recheck eligibility before a later build.
- With `--accept-overlap` and actual overlap, include each PR number, title,
  author and exact shared paths. Carry the [integration requirements](references/selection.md#shared-paths-and-planning-capacity)
  into each implementation kickoff. Planning lists risks only.
- If #1 has disposition `ACTIVE`, tell the agent to resume the named branch or
  PR instead of creating a duplicate session. If #1 is non-engineering, write an
  execution kickoff for the human action; do not manufacture an agent task or a
  tracker issue.
- For ranks 2 and 3, decide whether each can **actually run in parallel** with #1,
  using the four-criterion bar defined under **Parallel mode** — the same bar,
  applied to one pair instead of a whole batch. If concurrency is uncertain,
  sequence the work and do not emit a parallel kickoff.
- For every runner-up proven safe to run concurrently, write **its own separate
  short paragraph** under `Parallel kickoffs`. Never combine two issues into one
  paragraph. Include the **Implementation kickoff** instructions for each
  implementation runner-up and name any required rebase or final integration order.
- Do not emit a new-session kickoff for a runner-up already owned by a live branch
  or PR; say `already active` in its ranking line instead.

Read the [frontend review contract](../../../docs/frontend-review-evidence.md)
for frontend or mixed work. Every kickoff, including a resume or plan, carries its
review eval ID, chosen localhost/screenshots modes, protocol/visible criteria
and evidence destination or named planning gaps. Direct implementation to retain
and link the resulting evidence from the ticket and PR before requesting review.
Do not drop this requirement when shortening a parallel kickoff.

### Implementation kickoff

End every paste-ready implementation paragraph with direct instructions like
these, including when `--parallel` collapses to one track.

> After plan approval and implementation, compare the diff against the
> approved contract and OUT per dispatch §5 before landing.
> Credit the actual implementation engine in commits. Use `/land` to open your
> PR. Verify the PR number and open state for your branch on GitHub and immediately
> run `/pr-loop <PR#>` in this session and worktree. Start without waiting for
> sibling PRs, CI, or another prompt. Report the loop result with the PR. If
> landing stops before the PR opens, report the blocker. Omit `--merge` and
> leave the issue open.

For multiple implementation kickoffs, announce and include `--review-slots 1`
in every loop command unless the user specified another positive slot count.
This bounds paid reviewer processes. Each controller starts as soon as its PR
opens. Single implementation kickoffs omit the slot argument by default.
If the user supplies a local test limit, include it in the `/land` gate
instructions and pass `--test-slots N` on every loop invocation.

When this `/next` invocation includes `--fast`, put the request in every
paste-ready implementation kickoff and any active-PR handoff that asks for a
review. Instruct the receiving session to resolve the reviewer for the actual
open PR using `/pr-loop`'s routing preflight and add `--fast` to `/pr-loop`
when it selects Codex, preserving review slots. For a Claude
reviewer, use the ordinary loop command. Pass the flag only to `/pr-loop`.
Omit this request from plan-only and human kickoffs and from recommendations
where the current `/next` invocation omitted `--fast`.

Only for an explicitly authorized orchestrated batch, have `/land` link the
implementing issue in the PR body without closing it. Verify the link after
opening the PR so project-filtered triage can identify it. Append
`--orchestrated <journal-path>` to the child's loop command. Report to the
parent at step 3 before fixes or CI release, as defined in
[After launch](references/dispatch.md#after-launch). Planning and human
kickoffs omit the entire loop.

## Output

Keep the recommendation short, normally one screen. The full accepted-overlap
evidence list is the explicit exception; preserve every entry.

With `--accept-overlap`, the **Accepted overlaps** list names every selected
engineering track (and each default-mode parallel kickoff), with each PR's number, title,
author and exact overlapping files; write `none` when its scope is verified and
does not overlap, or `unverified` for an unknown scope. Include unused/unverified
accepted PRs and overlaps with sequenced/already-active candidates, even when no
track is selected. When `--accept-overlap` is absent, omit this list. Omit human
actions.

Every milestone-dependent field below is **derived from the issue's resolved milestone**,
never written literally. Under an explicit milestone argument the gate line
carries whatever the scope doc states for *that* milestone — including "scope and
date TBD, under redefinition" while such a banner stands — and cites its IN-list
section only if that list is binding; under `any`, name the milestone the winning
candidate actually belongs to. A run that emits one milestone's gate, date, and
section citation for a different milestone's request is wrong even if it picked
the right issue.

```
## Next: <issue id> — <title>

**Why this one:** <two sentences. The contract line it serves, and what it
unblocks or de-risks.>

**Project:** <project name and ID> · **Gate:** <MILESTONE> (<gate date>, N days) · **Contract:** <section, as the doc numbers it>
**Size:** <tracker estimate, or "unestimated — treat as unknown">
**Blocked by:** <nothing / what, and whether that is also worth doing first>

**First action:** <one concrete thing doable in under 30 minutes>

**Accepted overlaps** (omit when `--accept-overlap` is absent):
- `<selected/kickoff issue id>` — PR #<number> — <title> — @<author>: <exact overlapping files; implementation rebase policy / planning risk> (or `none` / `unverified`)
- PR #<number> — <title> — @<author>: <sequenced/already-active candidate ids and exact overlapping files, even if also selected elsewhere>
- PR #<number> — <title> — @<author>: unused — no gated-candidate overlap, all scopes verified (or unused status unverified — <unknown scope ids>)

**Kickoff:** <implementation, bounded planning, human action or resume instruction>
**Dispatch:** <one fresh child per engineering kickoff under this /next session, executor, model, effort and sources, verified IDs or pending/blocked fields, none with reason for human/resume/empty results>

---

**Runners-up** (context for the call above, not alternatives to weigh):
2. `<id>` — <title> — <one line: why it lost to #1>
3. `<id>` — <title> — <one line: why it lost to #1>

**Parallel kickoffs** (omit when none are proven safe):

**`<id>`:** <dispatch envelope and one short, paste-ready paragraph for this issue only>

**`<id>`:** <dispatch envelope and one short, paste-ready paragraph for this issue only>

**Not these, and why:**
- `<id>` — <six-word reason>
- `<id>` — <six-word reason>

**Board vs contract:** <any issue with high tracker priority that the contract
puts out of scope, or any IN line in the milestone's list with no tracker issue at
all. "Aligned" is a valid answer, but check before writing it.>
```

Rank 2 and 3 are optional — if only one candidate is genuinely viable, say so and
omit them rather than padding to three. Cap "not these" at three; if more than
three deserve mention, the board needs grooming and that is itself the finding.

### Parallel mode output

Used only under `--parallel`, and only when at least two tracks passed the bar.
Keep the summary concise; retain the full candidate report even when it exceeds one screen. Every milestone-derived field works identically. With
project filters, replace the shared Gate/Contract line with a Projects line listing
the resolved name/ID pairs, and render **Project, Milestone, Gate, and Contract
separately on every track**, including human actions. Never label a mixed batch
with one shared gate or date. A single-track collapse uses that track's own fields;
runner-up lines also name their project and milestone when filters are supplied.

```
## Parallel batch: <k> tracks (<N> requested, <k> passed the bar)

**Gate:** <MILESTONE> (<gate date>, N days) · **Contract:** <section, as the doc numbers it>

**Track 1 — `<id>` <title>**
Project: <name, ID> · Milestone: <name, ID> · Gate: <date/TBD/overdue>
<size> · <contract section> · branch `<name>`, worktree `<distinct path>`
<mandatory child-session dispatch envelope and paste-ready kickoff, this issue only>

**Track 2 — `(no issue)` <one-line action>**          ← untracked human action
Project: <contract assignment> · Milestone: <contract assignment> · Gate: <date/TBD/overdue>
untracked human action · <contract section> · no branch, no worktree
Proposed issue title: "<title>" — not created.
Independent because: <why this action neither blocks nor depends on any track>
<one short execution kickoff paragraph for the person>

**Track 3 — `<id>` <title>**
Project: <name, ID> · Milestone: <name, ID> · Gate: <date/TBD/overdue>
<size> · <contract section> · branch `<name>`, worktree `<distinct path>`
<mandatory child-session dispatch envelope and paste-ready kickoff, this issue only>

**Sequenced instead** (eligible work outside this batch):
- `<id>` — <incompatible edits, dependency, unmerged base or capacity limit>

**Planning only** (outside N, no implementation or PR):
- `<id>` — <unknown file scope or unmet prerequisite and its source>
  <mandatory child-session dispatch envelope; run /dispatch-implementation --plan-only inside that child; stop at plan>

**Already active:** <issue, project, milestone, branch/PR, resume or review action>

**Accepted overlaps** (omit when `--accept-overlap` is absent):
- `<selected engineering track id>` — PR #<number> — <title> — @<author>: <exact overlapping files; implementation rebase policy> (or `none` / `unverified`)
- PR #<number> — <title> — @<author>: <sequenced/already-active candidate ids and exact overlapping files, even if also selected elsewhere>
- PR #<number> — <title> — @<author>: unused — no gated-candidate overlap, all scopes verified (or unused status unverified — <unknown scope ids>)

**Integration order:** <which track's PR should land first, and why; "independent,
any order" is a valid answer>

**Not these, and why:**
- `<id>` — <six-word reason>

**Board vs contract:** <as in default mode>
```

`Sequenced instead` is what makes the batch checkable. A reader has to be able to
take a rejected candidate, look at the named file or edge, and disagree. "Possible
overlap" names nothing inspectable and is not a reason.

`Integration order` is **not** a place to park a dependency. If one track adds a
fixture, a schema, or a seam another consumes, the second track cannot be
implemented from the default branch alone — that is criterion 2 and criterion 3
failing, and the pair belongs in `Sequenced instead`. Recording it as a merge
order instead produces exactly the branch this mode exists to prevent: one that
fails on its own, or has to stack on the other's PR after the fact.

Reserve `Integration order` for preferences that create **no implementation
dependency** — one track is time-boxed to a date and should
merge first, or the reviewer wants the smaller diff landed first to keep review
bandwidth for the larger one. Shared-file warnings retain the rebase and changed-head review obligations.

Shared files may need an integration order and a rebase. If either track needs
unmerged code from the other to satisfy its own gates, that is a dependency and
must constrain selection. Explain the difference with cited evidence.

## Rules

- **Always propose dispatch for new engineering kickoffs.** One child per issue
  under the `/next` coordinator, fresh context, explicit executor, model and effort.
  Apply references/dispatch.md's completion check; a task paragraph alone fails.
- **Default mode: one recommendation, up to three ranked.** The #1 is the
  decision; 2 and 3 exist so the reader can see what it beat. Never present three
  as a menu. If two are genuinely tied, pick the smaller one and say it was a coin
  flip.
- **Parallel mode: up to N tracks, every pair assessed for real dependencies and incompatibility, and the
  *largest* such set — not the first one a priority-ordered pass happens to
  find.** Fewer than N is a result, not a failure — never pad the batch to reach
  the number asked for.
- **Independence is pairwise across the whole batch**, not each track against
  track 1.
- **Parallel mode is still read-only.** It names branches and worktrees; it
  creates neither, and runs no git command that writes.
- **One kickoff paragraph per issue.** Always hand off #1. Hand off a runner-up
  only when it is proven safe to run concurrently, and never combine issue
  kickoffs into one paragraph.
- **Do not duplicate active work.** Resume or review an existing branch or PR
  only for `ACTIVE`. Never launch a second writer.
- **Every milestone-dependent field is derived.** Gate name, gate date, days
  remaining, and contract section all follow each issue's resolved milestone.
- **Project filters form one union; authorization stays per issue.** Resolve IDs,
  verify membership, and check every pair across all projects and active work.
- **Fail closed on incomplete tracker state.** Name the missing input rather than
  ranking on a subset.
- **Never invent a ticket.** If the right next step has no tracker issue, say
  exactly that and propose the title — do not create it. This skill is read-only.
- **Never quote milestone progress as completion.** See trap 2.
- **A contract IN line with no tracker issue is a finding**, not a gap to fill
  silently. The contract is ratified; the board is not.
- **Do not write status updates, close issues, or reassign anything.** Read-only.
