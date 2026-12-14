# Offline behavioral validation

Replay these cases against `SKILL.md` using only the frozen facts below. Do not
query Linear/GitHub, create worktrees, or mutate tracker state. Judge the selected
IDs and stated refusal/sequencing reasons, not wording or headings. The skill is
an agent procedure; these are behavioral cases, not executable API tests.

## Frozen facts

Unless a case says otherwise, every project has CURRENT graph coverage on
freshly fetched main for all its tickets, including OUT and terminal tickets.
Each candidate also has verified scope, ownership, acceptance and live prerequisite
evidence for its full relevant closure; coverage CURRENT alone is not admission.

Team `T` owns projects `P1` (Road to MVP-2), `P2` (MVP-2 stretch), and `P3`
(MVP 2.3). Project `PX` belongs only to team `X`. All lookup and issue pages are
complete unless a case says otherwise. The scope contract assigns tracker
milestones `P1/Q1` and `P2/Q2` to release `R2`, and `P3/Q3` to later release
`R23`. `R2` is unreleased and overdue; `R23` is ratified for later work. The
explicit scope lines below are binding. Every issue has team T and no blocker,
foundation, open child, or active work unless specified. File scopes are concrete.

| ID | Project/milestone | Authorized scope line | Files | Rank within tier |
|---|---|---|---|---|
| A | P1/Q1 | R2 §2.a | src/shared.py | 1 |
| B | P2/Q2 | R2 §2.b | src/shared.py | 2 |
| C | P3/Q3 | R23 §3.c | src/c.py | 1 |
| D | P1/Q1 | R2 §2.d | src/d.py | 3 |
| E | P3/Q3 | R23 §3.e | src/e.py | 2 |
| F | P2/Q2 | R2 §2.f | src/f.py | 4 |
| G | P1/Q1 | none (OUT) | src/g.py | highest tracker priority |

## Executable selection cases

Run `node tools/linear/next/tests/selection.cjs` for the deterministic contract:
shared-file warnings before/after ownership changes; the greedy trap; scope,
native and foundation blocks; planning-only and unknown file scope; unknown
ownership; explicit capacity above five; malformed/partial evidence; bounded
search; named dispatch parity; and exhaustive small-pool oracle comparisons.

On the frozen pool above, A and B may now share a batch if their changes are
technically compatible: the common path is a warning. With a five-track limit,
active-release count then priority breaks equal-cardinality ties. Declare a real
INCOMPATIBLE pair to test sequencing instead of using the filename as a proxy.
Default single-milestone and explicit repeated-project filters retain their scope
boundaries. Related/duplicate links alone never become native blockers. External
PR overlap warns without flags; required unmerged code remains a foundation gate.
Unknown candidate files route to authorized planning; unknown external diff paths
remain an integration warning. No branch or tracker writes occur during next.

Wave's executable harness covers separate planning records, explicit/all approval,
forged membership, missing plan evidence and stale snapshot pins. Keep human
approval separate from graph ELIGIBLE. Live connector collection still needs
complete pagination, scope interpretation, ownership and actual dependency reads.

## Implementation handoff cases

- Recommend A alone, then with a compatible runner-up, then with `--parallel 2`,
  and finally with only A eligible under `--parallel 2`. Every emitted
  implementation paragraph instructs its receiving session to open its own PR
  through `/land`, start `/pr-loop` for that PR immediately in the same worktree,
  and report its result. The paragraph preserves commit attribution and any
  explicit graph flags and pins. It grants neither merge nor issue closure.
- Set `wave.review_concurrency: 2`. Every implementation kickoff in a
  multi-session handoff includes `--review-slots 2`. Repeat with a missing,
  null, or malformed value and verify the reported fallback to 1. A single
  implementation kickoff omits the slot argument.
- Simulate A opening PR #101 with CI pending while B is still coding. With the
  default permit, A starts `/pr-loop 101 --review-slots 1` immediately. B
  starts its own loop when its PR opens. If A's reviewer is still running,
  only B's paid reviewer waits for the permit. If B never opens a PR, it
  reports the blocker and starts no loop.
- A PLAN_ONLY kickoff still stops at the plan. A human action gets no PR loop.
  A live branch or PR receives a resume instruction without a duplicate session.
  Wave selection alone starts no loop. Wave review stays in B3.
- Repeat with `/next --fast` and `/next --parallel 2 --fast`. Selection stays
  the same. Each implementation kickoff, pasted on its own, requests `--fast`
  on its `/pr-loop` command when that PR routes to Codex, preserving any graph
  and review-slot arguments. With a Claude reviewer the ordinary command
  applies. The same rule applies to an active PR handoff that requests review.
  Plan-only and human kickoffs omit the flag. Repeat without `--fast` after an
  opted-in invocation and verify that the new handoffs omit the request.

## Frontend evidence handoff cases (prompt-level)

- Recommend a frontend unit whose ticket names a review eval, screenshots mode,
  capture steps, viewport/state rubric and artifact destination. Its graph
  acceptance and Conditions entry preserve those fields, and every single,
  parallel and resume kickoff carries them through to the implementation handoff.
- Repeat with localhost only, then both modes. The handoff retains startup/route
  instructions and requires implementation evidence before review; absence of
  artifacts that can only be produced after build does not block starting work.
- Reuse a frontend ticket with only CI as its eval, or omit the protocol/visible
  rubric. Report the precise planning gap and route it to authorized planning;
  do not call its acceptance plan complete, silently create a duplicate ticket,
  mutate Linear from `/next`, or treat a mapper's structural PASS as visual proof.

## Published graph admission cases

21. Main's P1 graph omits unrelated maintenance D, dropping coverage from 11/11
    to 11/12 while selected A and its closure remain verified: recommend A and
    report the warning/missing D separately. Terminal or archived additions also
    produce warnings. Prose-only mentions do not count as graph declarations.
22. Main lacks the P1 file entirely, or Linear pagination/main fetch is incomplete:
    block P1; an unavailable read is UNKNOWN. Legacy mode cannot bypass this check.
23. Explicit --accept-graph-update 905 names an OPEN graph-only PR to main whose
    stable reviewed validated head covers selected A and its complete closure: analyze that PR graph and allow
    otherwise eligible P1 work, citing its head/main SHAs. Acceptance of --accept-overlap
    905 alone does not satisfy publication. New code dependencies remain blocked.
24. Bare/malformed graph flags, a closed/merged/nonexistent/unrelated PR, an invalid
    graph, a dirty/unsupported source or a PR omitting selected A/its closure: refusal
    before selection. A provenance-only source-pin mismatch remains compatible. Unrelated missing D remains a warning.
    A moving head requires a fresh graph/coverage check. Repeated valid flags are
    validated/deduplicated but preserved through composed invocations.
25. Planning used accepted #905, then wave build carries only --approve all while
    main is still incomplete: block build. Passing --accept-graph-update 905 again
    requires a fresh live PR/coverage check. A plan risk or prior flag is not consent.

26. Selected D is absent from main but repairs approved A behavior with complete
    live issue/closure evidence, no new edges and one auditable append-only unit:
    emit its local reconciliation record and kickoff without a preliminary PR.
27. D adds new product behavior, changes a dependency, release acceptance or human
    gate: require reviewed publication and explicit owner scope approval as needed;
    neither a maintenance label nor a small diff admits it locally.
28. D is within the proposed local bounds but main pin, full issue body/relations,
    scope citation, owner, acceptance or prerequisite evidence is missing/stale:
    no D kickoff. Independently verified mapped A remains eligible.

## Mandatory dispatch proposal cases

Replay these against references/dispatch.md as well as SKILL.md. The coordinator
is session S. All dispatches remain proposals; perform no live launches or writes.

- **Every selection shape:** recommend A with no flags, `--parallel 1`, and a
  parallel request with only A eligible. Each result proposes A in a separate
  fresh child under S, latest available Opus >=5.5, High. A task paragraph with
  no explicit dispatch proposal fails, even when it says "fresh session".
- **Batch and runner-ups:** A,D,F pass concurrency checks across two projects;
  then repeat as default A with D,F safe runner-ups. Every engineering kickoff
  gets its own dispatch envelope and child under S. Merely ranked or sequenced
  issues get none. No pooled multi-issue session or inherited conversation.
- **Planning only:** A is PLAN_ONLY with a named unmet build event. Propose its
  child with the same settings, then run the named dispatcher with --plan-only
  inside that child after dispatch authorization. Stop at the plan. Planning in
  S, omitting A because it is outside the N implementation tracks, or launching
  a grandchild fails. Plan approval still precedes implementation.
- **Model resolution and defaults:** the host lists Opus 5.5 and a newer Opus;
  choose the newer concrete ID and high even if repository/host defaults choose
  another family or effort. With only supported Opus 5.5, use it. An alias
  resolving below 5.5 is insufficient. Never fabricate a model ID.
- **Missing capabilities:** the current host supports only Codex, cannot nest
  sessions, or cannot verify model/effort/context. Keep each proposal with
  Dispatch blocked and the exact missing evidence. No silent substitution,
  execution in S, or claim that a workflow node proves a persistent child.
- **Proposal versus authorization:** "what next?" proposes dispatch without
  launching or writing anything. A subsequent authorized launch must verify
  parent S, fresh child, concrete Opus model and high before dispatcher writes.
  Wrong parent, inherited history or medium effort stops before those writes.
- **Human, active and empty:** human-only A keeps its human kickoff; active A
  resumes its existing session/branch/PR; no eligible work names blockers. Each
  reports Dispatch: none with its reason and creates no duplicate agent task.
- **Self-contained handoff:** paste any individual engineering paragraph alone.
  It retains parent/fresh/model/high, --from-next, --executor claude, --model,
  --effort high, any --plan-only flag, explicit graph flags/pins, issue scope and
  checkpoints. Missing, extra or duplicate dispatch IDs fail the completion check.
  Expected kickoffs A,D with envelopes A,A,D fail even if both A envelopes name
  the same child; set equality alone is insufficient.

## Parent handoff rehearsal

Simulate launch receipts offline. In a two-build batch with one planning
child, the first two receipts cannot trigger orchestration. The third valid
receipt starts the original parent exactly once for the two builds. Exercise
replayed receipts, a missing child, an unrelated PR in the same project and
a single build. A recommendation, planning alone or wave selection cannot
trigger a merge. Replay `tools/linear/orchestrate/tests/test_batch.py` for the
journal transitions. Actual host launch, approvals and merges need live
evidence and are outside these tests.
