# PR evidence and status — read only

Apply this to every scored PR, including CLOSE/PARK. Preserve source URLs,
collection time, errors and completeness per surface. Missing evidence is
UNKNOWN. Known counts from partial reads are lower bounds, not totals. Missing
configuration follows the **Triage reporting exception** in CONVENTIONS.md §2;
pr-loop's refusal policy remains unchanged for execution.

## Reuse the canonical contracts without executing them

Read `tools/github/pr-loop/SKILL.md` from the physical stack root. Follow only
the **read/interpretation rules** for configured identities/CI mode, the round
steps 1 and 3/3a, Exit gates, Resuming after ROUNDS_EXHAUSTED, and the conditions
in Merging. Skip its preflight mutations, process launches, waiting,
review/fix/reply steps and merge command. Do not invoke the loop.

Read `tools/github/review-claude-pr/SKILL.md` only for its exact-head marker,
submitted review identity verification and severity definitions. Read
`tools/github/pr-loop/references/routing.md` for read-only route resolution
and submitted-evidence rules. Read
`tools/github/review-comments/SKILL.md` only for **How to find the unanswered
comments**, stopping before its filtering rules: reuse its three read surfaces
and independent/nested pagination, but retain **all unresolved threads** rather
than selecting unanswered work. Skip every write/post/fix section in both.
If a reference is unreadable, report that assessment UNKNOWN; do not invent a
replacement rule. Triage can retain unrelated facts and scope scoring.

## Stable metadata, files and intent

Start with `gh pr view <n> --json` fields `number,url,title,body,state,isDraft,
headRefName,headRefOid,baseRefName,baseRefOid,mergeable,mergeStateStatus,
changedFiles,additions,deletions,updatedAt,labels`. State is OPEN/CLOSED/MERGED,
independent of draft. Keep GitHub `mergeStateStatus` (including CLEAN) separate from `mergeable`
(MERGEABLE/CONFLICTING/UNKNOWN) and from any review verdict or permission. Use
`additions + deletions` for the huge bucket (>5,000 lines); unknown counts stay
unknown, never use file count.

For complete file snapshots, read
`tools/linear/next/references/pr-file-snapshot.md` and follow it top to bottom.
If unreadable, mark file evidence UNKNOWN. Triage's failure policy retains the
state and missing evidence with affected fields/order UNKNOWN. State transitions
remain reportable. Include both `filename` and `previous_filename` for renames;
never use `gh pr view --json files` alone as completeness proof. Reuse a complete
mapping snapshot only after the state/head/base rechecks below still match.

Ground a short intent/main-changes paragraph in the current body and actual
files. Inspect relevant diff sections when the body is vague, stale or absent.
Describe resulting behavior, with links; label intent inferred from the diff.
If body/diff access is insufficient, say **intent UNKNOWN** and why. Do this for
CLOSE/PARK too; a scope verdict is not an intent summary.

After collecting files, CI, reviews and replies, re-read state, head/base
refs+SHAs, `changedFiles`, additions/deletions, body, labels and `updatedAt`.
If they changed, discard the combined assessment and retry the whole read, at most **two retries**
(three attempts total). Recheck again before finalizing the proposal. Persisting
movement means **UNSTABLE / UNKNOWN**, naming observed SHAs/state/times; do not
combine old review/files with new-head CI or claim a safe merge order. Retain
CLOSED/MERGED transitions as facts; retry those snapshots too and mark them
non-actionable. Also compare review/thread counts or last-update evidence when
available and refresh a surface that changed during collection. A multi-API
read is not atomic; disclose the final observation time and this limit.

## CI at the current head

Use pr-loop step 3a's `ci.checks` scope and bucket interpretation, but take one
read-only snapshot instead of waiting or running checks. Record check names,
URLs, buckets and commit SHA; stale-head checks never clear the current head.
Report CI as **success, failure, pending, missing, or unknown**:

- Failure: a selected current-head check is fail/cancel, per the source rule.
- Pending: selected checks are pending; name them and any missing expectations.
- Missing: no selected current-head checks, or known expected jobs never
  registered. A successful Cloudflare/deployment check alone is not proof that
  backend/frontend or other expected CI ran.
- Success: the selected checks pass per the source, and the expected set is
  accounted for. Inspect base protection/rulesets and applicable tracked CI
  workflows/job conditions to establish expectations; cite them. Apply the
  discovery/fallback procedure below. Do not demand jobs whose conditions
  legitimately exclude this PR. An unexplained absent job
  is a hold. If expectations cannot be established, use unknown rather than
  certifying a partial rollup.
- Unknown: access/error/partial pagination, ambiguous expectations, head drift,
  missing `ci.checks`, or unrecognized buckets. Preserve known red/pending facts
  alongside the coverage gap. `ci.checks: none` explicitly means **no CI gate**;
  report CI missing/skipped by configuration, not a successful suite.

Do not infer success from the command exit code. Follow all check/status pages;
record missing required checks even when `gh pr checks --required` lists only
checks already registered. CI selection is reported separately from full-suite
coverage. A posted loop report can have used a narrower gate; retain that report
as evidence without promoting its claim into full-CI success.

### CI expectations and access fallback

Use verified process-local maintainer credentials when available for policy
reads; never switch global `gh` identity. Record actor and access failures.
Fetch these read-only endpoints, URL-encoding the branch path component:

- `GET /repos/{owner}/{repo}/branches/{branch}/protection` for classic required
  checks. It needs Administration read permission; a `404 Not Found` is an
  **access gap**, not proof the branch is unprotected. Retain the response and
  error. A verified admin's explicit "Branch not protected" is different evidence.
- Exhaust `GET /repos/{owner}/{repo}/rules/branches/{branch}?per_page=100`
  for active rulesets applying to the base. Its Metadata read permission can
  make it available when classic protection is not. An empty rules result
  establishes no active rulesets, not absence of classic protection.
- Read tracked `.github/workflows/` files at the verified base SHA, following
  reusable workflows needed for job names/conditions, with explicit evidence
  for external/configured checks. Use them to establish expected workflow jobs.

These access distinctions follow GitHub's [branch protection API](https://docs.github.com/en/rest/branches/branch-protection#get-branch-protection)
and [branch rules API](https://docs.github.com/en/rest/repos/rules#get-rules-for-a-branch).

If classic protection is inaccessible, still use readable rulesets plus workflow
files as the workflow-coverage fallback. Under `ci.checks: all`, observed check
status and verified applicable workflow coverage can be reported without
pretending the classic required-check policy is known: name the fallback and
retain **required-policy UNKNOWN** as a separate evidence hold. Under `required`,
a ruleset subset alone cannot prove the full required set if classic protection
is unknown; keep that assessment UNKNOWN unless another verified source covers
the missing policy. No fallback silently waives required checks or upgrades a
partial deployment-only rollup into full CI. If workflow coverage itself cannot
be established, keep it UNKNOWN too.

Cache shared discovery once per repository, actor, **base ref and SHA** per run:
base workflow definitions and the timestamped protection/ruleset responses.
Apply **per-PR applicability** separately using its event, paths and job
conditions, including changed workflow files at its head. Do not reuse one PR's
applicable job set for another. Invalidate the workflow cache if base SHA moves;
refresh mutable policy once per base before finalizing, and disclose cache times
and gaps. Reuse stable PR/file/issue reads from selection within the same run.

## Reviews, loop reports and threads

Fetch every page of submitted reviews, inline review threads, each thread's
replies, and top-level conversation comments using the referenced read
procedure. Reviews and reviewThreads have separate cursors; nested comments
need their own cursors and endCursor fields. Require advancing cursors and
`hasNextPage=false` on each connection. REST `--paginate` is mandatory. GraphQL
errors with partial data invalidate completeness. Request author/login, review
state, review commit OID, body, IDs/URLs and timestamps. For threads request
isResolved, isOutdated, path/line, original finding author/title/priority,
review/commit association, and all reply authors/bodies/URLs/times. Null/deleted
authors stay unknown.

### Loop progress for the overview

Check available run evidence during the PR pass and refresh active observations
when rechecking the head. Prefer newer verified current-head progress over
older outcomes. Eligible sources include an attributable run artifact or status update
for this PR and local progress if the controller publishes it. In installations
with local progress, use `inspect(root, repo, number, head)` from
`tools/github/pr-loop/lib/loop_status.py` when available. Otherwise, check the
existing records under `$KSTACK_STATE/pr-loop/watch/<owner>/<repo>/<pr>/`
(default root `~/.kstack`, lowercase owner/repo). Match the repository, PR
number and full head SHA and verify the recorded phase and round budget.
Label a nonterminal phase active only when controller liveness is verified
against the recorded PID and start time or the run source confirms it.
Label unverified liveness `last observed` and a confirmed stopped controller
with a nonterminal phase `interrupted`. Report progress for an earlier head
as history. Identify the source and timestamp in the PR detail.

Use the phase the run reports, such as waiting for reviewer, reviewing, fixing
findings, or checking CI. For a terminal run, give its verified verdict. Use the
round and cap from the same invocation, including any override. Each invocation
has its own budget. Leave missing counts unknown even if the default cap or a
list of posted reviews is available. If engine attribution is unavailable, use
`PR loop`. Apply the review qualification and posted report rules below for
review clearance and posted verdicts. If live progress is unavailable, use the
posted report or verified review evidence below for the stage.

### Qualifying current-head reviews

Apply the following qualification rules to the PR overview's review flag and
readiness check. Either review path can provide clearance on the current head,
subject to the applicable review holds.

- **Agent review.** Use the shared routing contract to resolve the independent
  reviewer account and eligible engines from complete PR commit evidence.
  Apply explicit routing options from a verified, attributable loop report for this head.
  Mark unverifiable routes unknown.
  Require a submitted `COMMENTED` or `CHANGES_REQUESTED` review by that account
  with one matching engine attribution, one exact full-SHA marker
  (`codex-review`, `claude-review` or `antigravity-review`) and matching review
  commit OID. The default loop tries both independent engines on the first
  reviewed head and one on follow-up heads. Either engine's verified review
  alone suffices. `--single-reviewer` skips the second launch.
  `--reviewer-engine` alone selects one engine and requires its review.
  `--also-review-with` requires both engines on the first reviewed head only.
  If an explicitly required submission is missing, retain an evidence hold
  even with human approval.
  In every mode, including resumes, count both qualifying submissions for
  this account and head when present. Require distinct review IDs for a pair.
  Blocking findings or requested changes from either reviewer need follow-up.
- **Human review.** Accept each eligible reviewer's latest decisive submitted review
  (`APPROVED` or `CHANGES_REQUESTED`) by a human other than the PR author and
  the configured agent accounts, at the exact current commit OID. Verify the
  reviewer's repository access with
  `GET /repos/{owner}/{repo}/collaborators/{login}/permission`.
  Require `permission: write` or `admin`. Failed access checks leave
  qualification unknown. Approval can clear review and
  requested changes need follow-up. Link the review and record the permission
  evidence. Check base protection and rulesets separately for requirements
  such as additional or code-owner approvals.
  [GitHub repository permissions API](https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user).

Pending and dismissed reviews cannot clear the head. A conversation-posted
review with verified reviewer identity and an exact-head marker remains
labelled evidence in the derived agent assessment. The overview requires
submitted evidence. Retain earlier heads as linked history. Within one head,
use the latest valid review per engine and combine their findings. Link
each finding to its source review ID and retain earlier contradictory findings.
Earlier same-head summary-only P0–P2 findings retain an evidence hold
until reconciled by linked reviewer/human disposition or the narrow batch
exception below. Keep outstanding required approvals and unresolved blocking
findings as separate holds.

**Batch dispositions.** When the authorized
[batch parent](../../../tools/linear/orchestrate/references/review.md) supplies
a decision, match the repository, PR, current head, review ID and individual
finding. Retain every finding. Only clear a summary P2 hold when the verified
decision disproves it with evidence or accepts it as non-blocking with a
verified Linear follow-up link. A verdict alone never clears a hold. Preserve
all other holds, including P0/P1, unresolved threads, requested changes and
missing approvals. A changed head needs fresh independent review.

Report three separate results:

1. **Posted loop report**: CLEAN/BLOCKED/ROUNDS_EXHAUSTED, or the separate
   `ACCEPTED_WITH_FOLLOWUPS` batch verdict, only when an actual
   attributable run report is accessible (linked conversation report by the
   configured maintainer/implementer, or a user-provided run artifact). Record
   source/author/date, report head, reviewed head, invocation round and cap, and
   stated CI scope when available. Missing fields stay UNKNOWN. Treat an unbound
   or stale report as history. Verify provenance before accepting a verdict.
   No posted report
   means **UNKNOWN / no accessible loop report**, even if a review exists.
2. **Derived current-head agent review assessment**: no P0–P2, P3-only, findings
   present, or UNKNOWN/no current review. Use the source severity definitions
   and complete findings body, including summary-only findings; do not infer a
   zero from empty threads. Derive whether the review and CI exit conditions
   appear satisfied, labelled **derived**, never a fabricated posted CLEAN.
   Design pushback/repeat evidence uses pr-loop's BLOCKED rules. Exhaustion can
   leave an unreviewed fix: compare report/review/current SHAs rather than
   treating a reply or ledger row as a new review.
3. **Open threads and merge holds**: count all unresolved published findings
   by P0/P1/P2/P3, across current and stale reviews and all authors; show
   unclassified threads separately. Deduplicate by thread ID, not title or
   number of replies. Link every finding title and its last published reply,
   last author/time, outdated flag, original/reviewed SHA if available and
   resolution state. Show current summary-only P0–P2 findings as holds unless
   covered by a verified batch disposition above. Link any such disposition.
   Missing severity/association stays unknown with an evidence hold.

A last reply saying "fixed" is a **claimed fix**, with any commit link recorded.
Compare relevant diff evidence if available, label any observed fix separately,
and still count the thread until `isResolved=true`. Answered is not resolved;
outdated is not fixed. A no-findings current-head review may coexist with older
answered unresolved P2 threads: review exit conditions may pass, while pr-loop's
**merge** gate fails. P3-only may satisfy CLEAN with passing/config-disabled CI
and an open P3 thread; keep that thread visible without inventing a P2 hold.
Zero threads with no current agent review is UNKNOWN for the agent assessment.
For the overview, distinguish a complete read that establishes no qualifying
current-head review from an incomplete read that leaves its existence unknown.
A missing loop report alone does not establish either condition.

Optionally read the existing per-PR answered-findings ledger at the path defined
in pr-loop's preflight, without creating/touching it. Record availability and
matching repeat-guard evidence. It is not a persisted final verdict, CI result,
thread resolution or review of a new head. Missing local state is normal and
must not block unrelated facts or be replaced by guessed loop history.

## Explicit holds

Name dependency holds (linked prerequisites and evidence of what must land),
evidence holds (unknown review clearance/CI/files/membership), and human holds (draft,
design decision, required approval or author instruction) separately. Also name
conflicts/red CI and unresolved P0–P2 findings. For a clean candidate say that
human merge permission is **not granted by triage**. A GitHub CLEAN status, a
posted/derived pr-loop CLEAN and permission are three independent facts.
