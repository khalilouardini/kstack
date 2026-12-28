# Offline behavioral validation

Replay these cases against `SKILL.md` using only the frozen facts below. Do not
query Linear/GitHub, create worktrees, or mutate tracker state. Judge the selected
IDs and stated refusal/sequencing reasons, not wording or headings. The skill is
an agent procedure; these are behavioral cases, not executable API tests.

## Frozen facts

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
search, named dispatch parity, exhaustive small-pool oracle comparisons,
dispatch defaults, override precedence and malformed input.

On the frozen pool above, A and B may now share a batch if their changes are
technically compatible: the common path is a warning. With a five-track limit,
active-release count then priority breaks equal-cardinality ties. Declare a real
INCOMPATIBLE pair to test sequencing instead of using the filename as a proxy.
Default single-milestone and explicit repeated-project filters retain their scope
boundaries. Related/duplicate links alone never become native blockers. External
PR overlap warns without flags; required unmerged code remains a foundation gate.
Unknown candidate files route to authorized planning; unknown external diff paths
remain an integration warning. No branch or tracker writes occur during next.

Repeat with an open native blocker outside the project for A. A cannot be
recommended for planning or implementation. Replace the blocker with a related
link and verify A is eligible again. A truncated relations page prevents
ranking. A missing IN line excludes G even with top tracker priority.

## Implementation handoff cases

- Recommend A alone, then with a compatible runner-up, then with `--parallel 2`,
  and finally with only A eligible under `--parallel 2`. Every emitted
  implementation paragraph instructs its receiving session to open its own PR
  through `/land`, start `/pr-loop` for that PR immediately in the same worktree,
  and report its result. Preserve commit attribution and leave the issue open.
  No implementation child receives merge authority.
- Check that each multi-session implementation handoff includes
  `--review-slots 1` by default. With an explicit request for two slots, expect
  `--review-slots 2` in every loop. A single implementation kickoff omits
  the slot argument by default.
- Simulate A opening PR #101 with CI pending while B is still coding. With the
  default permit, A starts `/pr-loop 101 --review-slots 1` immediately. B
  starts its own loop when its PR opens. If A's reviewer is still running,
  only B's paid reviewer waits for the permit. If B never opens a PR, it
  reports the blocker and starts no loop.
- A planning kickoff still stops at the plan. A human action gets no PR loop.
  Only `ACTIVE` receives a resume instruction. Never duplicate a live session.
- Repeat with `/next --fast` and `/next --parallel 2 --fast`. Selection stays
  the same. Each implementation kickoff, pasted on its own, requests `--fast`
  on its `/pr-loop` command when that PR routes to Codex, preserving any
  review-slot arguments. With a Claude reviewer the ordinary command
  applies. The same rule applies to an active PR handoff that requests review.
  Plan-only and human kickoffs omit the flag. Repeat without `--fast` after an
  opted-in invocation and verify that the new handoffs omit the request.

## Ticket contracts and plan publication (prompt-level)

- Replay a completed upstream decision ticket with a required `Pending` row
  through selection, direct dispatch and resume. Expect no launch, workspace
  or status change, plan comment or edits. Repeat with a dated approval and
  an unrelated pending row. Only the applicable decision matters.
- A merged producer supplies just one side of a required join. A consumer's
  acceptance names a field absent from the new contract. Neither case permits
  implementation. Remove each heading in turn, then remove the entire first
  section including its v2 marker. Each partial contract stops. With no
  headings, marker or v2 record, reconstruct verified legacy requirements
  in the plan only. Unresolved gaps still stop.
- Give an authorized batch parent a plan for three named consumers. Omit
  a field required only by the third from `7. Contract`. Expect the parent
  to return the plan for revision before recording a `plan` approval.
- Compare the ten numbered lines in chat and the issue's `## Plan` comment.
  Replaying a verified write or recovering a timeout creates no duplicate.
  A changed base requires a new revision and approval. A wrong issue, lost
  line or no-write restriction prevents implementation. `/next` never posts.
- On resume place an applicable `## Plan Check` on a later reply page.
  Hold even an approved plan until resolved. A missing reply adds no wait.
  A passing check grants no approval. Repeat with an authorized batch parent.
  Before approval expect no `plan` event. If a check arrives after approval
  but before resume, expect no implementation message to the child.
- Add a validator excluded by OUT. Expect correction before `/land` with
  no extra reviewer round.

## Frontend evidence handoff cases (prompt-level)

- Recommend a frontend unit whose ticket names a review eval, screenshots mode,
  capture steps, viewport/state rubric and artifact destination. Every single,
  parallel and resume kickoff carries those fields into the implementation handoff.
- Repeat with localhost only, then both modes. The handoff retains startup/route
  instructions and requires implementation evidence before review; absence of
  artifacts that can only be produced after build does not block starting work.
- Reuse a frontend ticket with only CI as its eval, or omit the protocol/visible
  rubric. Report the precise planning gap and route it to authorized planning;
  do not call its acceptance plan complete, silently create a duplicate ticket,
  mutate Linear from `/next`, or treat CI success as visual proof.

## Mandatory dispatch proposal cases

Replay these against references/dispatch.md as well as SKILL.md. The coordinator
is session S. All dispatches remain proposals; perform no live launches or writes.

- **Every selection shape:** recommend A with no flags, `--parallel 1`, and a
  parallel request with only A eligible. Each result proposes A in a separate
  fresh child under S with explicit executor, model and effort. A paragraph with
  no explicit dispatch proposal fails, even when it says "fresh session".
- **Batch and runner-ups:** A,D,F pass concurrency checks across two projects;
  then repeat as default A with D,F safe runner-ups. Every engineering kickoff
  gets its own dispatch envelope and child under S. Merely ranked or sequenced
  issues get none. No pooled multi-issue session or inherited conversation.
- **Planning only:** A needs its file scope mapped before build. Propose its
  child with the same settings, then run the named dispatcher with --plan-only
  inside that child after dispatch authorization. Stop at the plan. Planning in
  S, omitting A because it is outside the N implementation tracks, or launching
  a grandchild fails. Plan approval still precedes implementation.
- **Model resolution and defaults.** With no dispatch settings, propose Claude,
  resolve its frontier model ID and request high effort. Pin a model and medium
  effort in the project. Override only effort and verify the model remains
  pinned. Repeat for Codex and Antigravity. An incompatible pin after an
  executor change blocks dispatch. Verify `--fast` stays with review.
- **Missing capabilities.** The host lacks the requested executor, cannot nest
  sessions, or cannot verify model/effort/context. Keep each proposal with
  Dispatch blocked and the exact missing evidence. No silent substitution,
  execution in S, or claim of a verified launch without a receipt. A missing
  independent review route blocks build dispatch even if planning is supported.
- **Proposal versus authorization:** "what next?" proposes dispatch without
  launching or writing anything. A subsequent authorized launch must verify
  parent S, fresh child, requested executor, concrete model ID and effort
  before dispatcher writes. A wrong parent, inherited history or mismatched
  setting stops before those writes.
- **Human, active and empty:** human-only A keeps its human kickoff; active A
  resumes its existing session/branch/PR; no eligible work names blockers. Each
  reports Dispatch: none with its reason and creates no duplicate agent task.
- **Self-contained handoff:** paste any individual engineering paragraph alone.
  It retains parent, fresh context, settings and sources, --from-next, --executor,
  --model, --effort, any --plan-only flag, issue scope and
  checkpoints. Missing, extra or duplicate dispatch IDs fail the completion check.
  Expected kickoffs A,D with envelopes A,A,D fail even if both A envelopes name
  the same child; set equality alone is insufficient.

## Parent handoff rehearsal

Simulate an explicitly authorized two-ticket batch. Only the second verified
start triggers `/orchestrate` in the original parent. Replayed receipts must
resume the same journal. Missing launches, standalone dispatches, a no-merge
instruction, planning alone, a single build or four builds grant no batch
merge authority. Exclude unrelated PRs in the same project. At step 3 require
the parent's decision before fixes or CI release. Replay
`tools/linear/orchestrate/tests/test_batch.py` for journal transitions.
Actual host launches, approvals and merges need live evidence.
