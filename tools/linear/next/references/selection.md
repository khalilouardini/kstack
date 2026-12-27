# Shared selection assessment

`/next` and `/dispatch-implementation` read the scope contract, Linear issues and
native blockers, active work and file scopes. The selector compares the cited
observations. It cannot verify them or approve a plan.

Resolve newer owner decisions against older exclusions before declaring scope
blocked. Read full relevant scope sections and keep the original acceptance.
Count only blocking relations as Linear blockers. Mark missing evidence UNKNOWN.

For selection, named dispatch and resume, follow upstream decision gates
through direct and transitive blockers and explicit prerequisites. Read the
specific decision rows and dated owner evidence. Even on a completed issue,
a required founder decision still `Pending` blocks dispatch. Cite the gate ID
and missing decision. Set `scope_plan` to UNSATISFIED (UNKNOWN if evidence
cannot be verified) to exclude both planning and building. Ignore unrelated
pending items and honor explicit superseding decisions. For a prerequisite
that only applies to build, use `scope_build` and permit only separately
authorized planning. Retain merge, enablement, evaluation signoff and
release conditions at their own stage. An open native blocker still excludes planning.

Active ownership prevents a duplicate start. Only an `ACTIVE` disposition
permits resume. A failed `scope_plan` or `native` check returns `BLOCKED`,
and missing proof returns `UNKNOWN` unless another planning check fails.
Report the cited gap without a resume instruction. Build checks still
apply before edits.

## Collect once, explain every candidate

Use next's complete paginated project/milestone pool and existing scope filters.
Dispatch collects the same facts for its named issue; it need not fetch unrelated
candidate issues. Refresh mutable evidence before writes. Reuse only immutable
content by revision; a saved assessment is an audit, not later authorization.

Save the input and helper output outside the repository under
`${KSTACK_STATE:-$HOME/.kstack}/selection/<unique-run-id>/`. Do not put private
issue bodies in the summary. No selection PR or tracker mutation is needed.

Run `node <stack-root>/tools/linear/next/bin/select-candidates <input.json>`.
Exit 2 means invalid/incomplete input; show the error, never report an empty pool.
The JSON input contains:

- `schema_version: 2`, `complete: true` only after all requested pages and required
  dependencies have been read; `snapshot_id` identifying the saved observations;
  `source_revision` (40-character installed skill commit), `command` (exact
  selection argument tokens), `main_sha`, `checked_at` (UTC observation time).
- `requested`: positive integer up to the selector's `limit` (1–12, default 12).
  Use 3 for bare `--parallel` and 1 for default mode or named dispatch.
  This only limits recommendations.
  `search_budget`: optional deterministic search-node cap, default 100000, max
  1000000. At most 1000 candidates per assessed pool; a larger pool needs narrower
  explicit filters, never silent truncation. Output length is not pool size.
- `candidates`: every considered engineering leaf, each with `issue_id`, canonical
  `project` UUID or null, authorized `milestone` identifier, nonnegative integer
  `priority` (lower preferred), `active_release` boolean, `file_scope` (concrete
  path array or null), `ownership: {state, source}` with state ACTIVE, INACTIVE or
  UNKNOWN. Active means verified branch/worktree/PR ownership, not assignee alone.
- Each candidate's `checks` must include `scope_plan`, `scope_build`, `native`
  and `foundation`. Each is `{state, source, detail}`, where state is SATISFIED,
  UNSATISFIED or UNKNOWN. Cite scope and current repository blockers for
  planning and implementation separately. Verify every native Linear blocker
  before planning. Verify any required foundation on the default branch before
  recommending implementation. Check actual inputs and outputs at the
  remote default SHA. Missing or incompatible producers fail `foundation`,
  even when the cited PR merged. A narrower approved planning boundary can
  permit mapping files while implementation prerequisites remain unresolved.
- `external_overlaps`: per-candidate array of `{work, files, source}` naming
  external PRs/worktrees and exact paths, or empty after checking. Unknown external
  paths are a warning with empty `files` and a cited explanation in `source`.
  Unknown ownership/dependencies still fail their checks independently.
- `pairs`: one `{a, b, relation, source, detail}` for every pair of individually
  build-eligible candidates. Relation is INDEPENDENT, DEPENDENCY, INCOMPATIBLE or
  UNKNOWN. Check transitive blocking paths and actual interface behavior, not
  just filenames. An incomplete pair matrix refuses. UNKNOWN prevents that pair
  from being selected together; it does not fabricate a one-ticket blocker.

The helper returns all per-candidate plan/build states, cited reasons, warnings,
dispositions, selected IDs, planning IDs, and capacity accounting. It maximizes
cardinality first, then active-release count and priority/ID order. Bounded search
reports `optimal: false` with an upper bound when optimality is unproved. Never
describe that result as the maximum. Do not replace its IDs with a greedy choice.

## Shared paths and planning capacity

Shared paths alone warn for both candidate pairs and external active work. They
do not create a hard conflict. Incompatible changes or real dependencies do.
Report that an overlapping batch is parallelizable with integration work, not
file-disjoint. Keep exact paths in plans and PR Pending overlap sections. Before
merge, fetch and rebase onto current default main, resolve conflicts, rerun gates
and review the changed head. Never base on an unrelated open PR. A same-file
warning does not authorize a new shared interface or a dependency on unmerged code.

`--accept-overlap` remains a compatibility annotation: validate named PR numbers
and read their evidence, but flags do not change eligibility. Unknown external
diffs warn; invalid explicit PR arguments still refuse. Keep all overlap evidence
even when the selected set is empty or the summary exceeds one screen.

Show separately: selected builds, eligible planning, queued planning, active work,
decisions/blockers and unknown evidence. Print requested, selected, planning and
unfilled counts, with the reason and search bound. Native or plan-blocked work
cannot enter planning. Unknown files can be mapped by a bounded read-only planner
when planning is authorized; dispatch still coordinates workspace/status writes.
The planning queue is limited to N additional plans and never consumes build slots.
A planning proposal grants no implementation authority. Recheck the issue
and its prerequisites before any later implementation and obtain approval
for the exact plan.
