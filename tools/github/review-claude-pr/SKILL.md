---
name: review-claude-pr
version: 0.11.0
description: Review an open agent-built PR, including one opened by a maintainer, and immediately post prioritized P0–P3 findings as the resolved reviewer account. Never edit, commit, push, approve or resolve. Use when asked to "review the bot's PR", "review this PR as Codex", "review PR #N", or "/review-claude-pr [PR# | URL]". (kstack)
---

# review-claude-pr — review agent-built work with the independent engine

## When to invoke

A PR authored by the consuming repo's implementer identity is open and needs a
defect-first review published from the reviewer account (Codex by default).
Invoke as `/review-claude-pr [PR# | URL] [--implementation-engine codex|claude|antigravity] [--reviewer-engine codex|claude|antigravity] [--any-author]`, or with no target to run the resolution
ladder below. This is the reviewer half of the review loop: it finds and posts
defects, and never answers, fixes, or resolves them — that is
`tools/github/review-comments`, and the unattended pairing of the two is
`tools/github/pr-loop`.

## Configuration — read `.agents/stack.yml` first

Read `.agents/stack.yml` at the consuming repo's root (schema: kstack
`CONVENTIONS.md` §2) before anything else. A host-local file can replace the `identities` block on this machine, so when
`project` is set, run this with its value before using any `identities.*` login:

```bash
python3 "$(cat "${KSTACK_STATE:-$HOME/.kstack}/stack-root")/bin/resolve-identities" --project "<project>"
```

It prints `null` when this machine has no such file: use the block. It prints a
JSON object when it does: those logins replace the block, and the report states its
`source`. Non-zero exit → **refuse**, quoting its message.

- **`identities.maintainer`** — required for verified bootstrap reads and role resolution.
- **`identities.reviewer`** — the default review-agent gh login, normally
  Codex. Missing or null → **refuse**, naming `identities.reviewer`. Use the
  resolved `$REVIEWER` even when the route swaps accounts.
- **`identities.implementer`** — default implementation account. Required for
  routing; missing/null refuses. Authorship exceptions do not invent identities.
  The shared engine contract resolves both roles for this PR.
- **`review_gate.skill_path`** and **`review_gate.scope`** — the project's
  "prove the bug" review skill and the diff paths that trigger it. Both null →
  there is no project proof gate; run the general review and say so in the
  report. Configured → apply the proof gate exactly as §2 describes.
- **`gates.test`** — the command that runs the repo's tests, used only for
  read-only proof runs inside a disposable checkout (§2). Null → the proof step
  **refuses**, naming `gates.test`; the review still posts, with every finding
  that would have needed a run downgraded to a labeled non-blocking question.
  Never guess a test invocation.

Missing `.agents/stack.yml` altogether → refuse and name the file.

This skill inherits the model of the actual reviewing session. pr-loop selects
that engine's model/effort separately from the GitHub account publishing it.

Read [../pr-loop/references/routing.md](../pr-loop/references/routing.md) after
selecting the exact PR. Follow its complete commit provenance, explicit engine
selection, authorship exception, attribution and evidence rules. If unreadable,
stop. Standalone, bootstrap with the verified maintainer token before the first PR read;
then resolve and verify the reviewer token. A child launched with a pinned
route bootstraps with the supplied, verified reviewer token instead; recompute
the route using that credential and do not fetch a maintainer credential. Use resolved roles everywhere below.
The actual host must equal reviewer_engine or stop; never label the current
engine as another engine. Compare a parent loop's pinned route and exact head
before review and posting. Never invoke the loop or implementer from this skill.

## Non-negotiable boundaries

Every boundary here is **prompt-level**: this skill holds a shell, so nothing in
the harness blocks a write, a push, or an account switch. The contract asks, and
the post-submit verification checks after the fact. Treat them as hard rules.

- Make no repository edits. Do not implement fixes, commit, push, resolve
  threads, merge, approve, dismiss, or edit the PR description. Temporary proof
  artifacts and the review payload live only outside the repository, in a
  disposable checkout or temporary directory (under run-review, the scratch
  directory it names). Their cleanup follows "Temporary files and cleanup" (§2)
  and is never a required step.
- After standalone bootstrap, use `$REVIEWER` for every GitHub read and write. Resolve its stored credential
  once with `gh auth token --user "$REVIEWER"`, pass it only through `GH_TOKEN` on
  each `gh` invocation, and never call `gh auth switch`. Never post from
  `$IMPLEMENTER`, the maintainer, or another identity.
- Put `**Review performed by <REVIEWER_LABEL>.**` in the body of every submitted GitHub
  review. This means the review body attached to the PR, not the PR description.
- Post the completed review immediately. Do not show drafts or ask the user to
  approve wording.
- Order findings by `P0`, `P1`, `P2`, then `P3`. Do not post style nits or
  speculative defects.
- Submit `COMMENT` regardless of finding priority. Priority communicates
  severity; it does not select the GitHub review event. Use `REQUEST_CHANGES`
  only when the user explicitly asks for it. Never submit `APPROVE`.

## 1. Resolve and verify the PR

This skill posts to GitHub immediately, so resolving the wrong target writes a
review onto the wrong PR with no draft step to catch it. The checked-out branch
is a **last** resort, not a first one: in a repo where sessions share one working
directory and many worktrees exist, the branch under `HEAD` is frequently not the
PR the user is looking at.

Resolve the target in this order, and stop rather than guess:

1. **A PR number or URL in the current invocation.** Supported forms:
   `/review-claude-pr Review PR #241`, `/review-claude-pr 241`, a full PR URL
   (`https://github.com/<owner>/<repo>/pull/241`), or bare `/review-claude-pr`,
   which falls through to the steps below.
2. **The most recent PR the *user* explicitly selected in this session.**
3. **The most recent tracker issue the *user* explicitly selected** (Linear,
   GitHub issue, whatever the project uses), and only when it maps to exactly one
   linked **open** PR in this repository. Two or more linked open PRs is
   ambiguity, not a tie to break.
4. **The current branch's PR**, as the fallback:
   ```bash
   GH_TOKEN="$MAINTAINER_TOKEN" gh pr view --json number,url,state,isDraft,author,baseRefName,headRefName,headRefOid
   ```
5. **Otherwise stop and ask for an explicit target.** Absent or genuinely
   ambiguous context is a reason to stop, never a reason to review the branch
   that happens to be checked out.

Two rules on what counts as context:

- **Only a user selection establishes it.** A PR number appearing in assistant
  prose, tool output, or a previous review body is not a selection. Inferring
  from those is how a review lands on a PR nobody asked about.
- **A later user selection supersedes an earlier one.**

**Announce the resolved PR and which step resolved it before reviewing** — for
example, "reviewing #241, selected by you in this session; the checked-out branch
is `feat/pr-loop-skill` (#239)". When step 4 supplies the target, say so
explicitly, because that is the step most likely to be wrong.

The authorship check and the head-SHA idempotency marker below are unchanged by
this ordering; they apply to whichever PR is resolved.

Resolve the reviewer credential and verify the writer before reviewing. Keep the
token in this shell only; do not print it or export it into unrelated commands:

```bash
REVIEWER="<resolved reviewer account>"
REVIEWER_TOKEN=$(gh auth token --hostname github.com --user "$REVIEWER")
ACTIVE_LOGIN=$(GH_TOKEN="$REVIEWER_TOKEN" gh api user --jq .login)
test "$ACTIVE_LOGIN" = "$REVIEWER"
OWNER_REPO=$(GH_TOKEN="$REVIEWER_TOKEN" gh repo view --json nameWithOwner --jq .nameWithOwner)
```

If the identity check fails, stop without posting and report the active login.
Do not switch accounts. Prefix **every** later `gh` call in this skill with
`GH_TOKEN="$REVIEWER_TOKEN"`. Require an open PR. A draft PR may be reviewed, but
identify it as a draft in the summary.

Use the shared resolver's authorship result, not an independent author heuristic.
Only a deliberate user request for this exact PR despite its author supplies
an exception; a controller passing a PR number does not. Pass explicit engine
selection through unchanged. Reuse only a submitted review by the resolved
account with the exact engine marker, matching attribution and commit_id at the
current head. Paginate reviews and inline comments; conversation comments never
count. Follow the shared contract's evidence validation. A new head needs review.
When two engines review the first head, perform only your assigned review.
A different engine's review under the same login cannot satisfy your assignment.
Inspect the diff independently and post your own exact-head review.

## 2. Inspect exactly what would merge

Read the applicable agent-instruction files (`AGENTS.md`, `CLAUDE.md`) and any
project documents they require for the changed paths. Resolve or fetch the base
and PR head without changing the user's working branch. On the first reviewed
head, inspect the PR's full merge-base diff with these commands.

```bash
MERGE_BASE=$(git merge-base "$REVIEW_HEAD" "$BASE_REF")
git diff --name-status "$MERGE_BASE" "$REVIEW_HEAD"
git diff --find-renames "$MERGE_BASE" "$REVIEW_HEAD"
```

### Follow-up rounds (Round 2+)

This scope is **prompt-level**. Count distinct reviewed heads, including a
paired review as one head. Verify the fixes against all findings from the
previous reviewed head. Audit only the incremental fix diff
`git diff --find-renames <prev_reviewed_head>..<head>` for regressions.
Stop if the previous reviewed head cannot be verified. Never start fresh
adversarial fuzzing on untouched lines.

Cap a newly noticed non-regression edge case at `P2` or put it in `Questions`,
unless it meets `P0` or breaks a real dataset or contract. Apply §3 in all cases.

### Inspect the selected diff

If the PR head is not checked out, inspect it with Git plumbing (`git show`,
`git grep`, and `git diff`) or use a disposable checkout. Do not alter
the user's current worktree.

Make every disposable checkout, including one for a proof run, with one of these
commands. The clone keeps Git data; the archive holds files only.

```bash
REVIEW_COPY=$(mktemp -d "${REVIEW_SCRATCH:-${TMPDIR:-/tmp}}/review.XXXXXX")
git clone --quiet --shared --no-checkout "$(git rev-parse --show-toplevel)" "$REVIEW_COPY"
git -C "$REVIEW_COPY" checkout --quiet --detach "$REVIEW_HEAD"
```

```bash
REVIEW_COPY=$(mktemp -d "${REVIEW_SCRATCH:-${TMPDIR:-/tmp}}/review.XXXXXX")
git archive "$REVIEW_HEAD" | tar -x -C "$REVIEW_COPY"
```

Never run `git worktree add` for this. It writes a record into the repository's
shared `.git`, which a Codex sandbox denies, and the review then stops without
posting.

### Temporary files and cleanup

Keep every temporary file outside the repository: disposable checkouts,
proof-only tests and their output, and the review payload. Under run-review, put
them in the scratch directory its prompt names, also given as `$REVIEW_SCRATCH`;
the commands above already do.

- **Under run-review, delete nothing.** The runner created that directory and
  removes it after the round, or keeps it for inspection after a BLOCKED round.
  A host can refuse a delete command outright (a Codex host has rejected
  `rm -rf` together with the whole shell call that held it), and a refused
  command is a denial you must not work around.
- **Standalone, remove what you created only after the review is submitted and
  verified, in a shell call of its own.** A refused or failed removal is not
  BLOCKED and changes nothing in the report except one line naming the leftover
  path.
- Cleanup is never a required step, and never shares a shell call with the
  review submission or its verification.

For every changed path in the selected diff:

1. Read the selected diff and enough surrounding code to understand the changed
   behavior.
2. Read affected callers, schemas, migrations, and tests, including unchanged
   contract partners.
3. Run focused tests or other read-only checks needed to demonstrate the
   affected scenario. The test invocation is `gates.test` from
   `.agents/stack.yml`; if it is null, do not invent one — refuse the proof step,
   naming the key.
4. Continue through the selected diff after finding the first issue.

Flag a finding only when it is introduced by this PR, affects correctness,
security, performance, or meaningful maintainability, has a concrete affected
path, and is something the author would likely fix. Do not flag intentional
behavior changes, pre-existing defects, broad architectural preferences, or
formatting/style nits.

**Governance and paperwork.** Never raise blocking `P0`–`P2` findings for
harness paperwork, missing scope-doc or roadmap cross-references, or
tracker-status wording. The only exception is a PR that itself modifies a
governance or validator script or a contract schema. In that case, demonstrate
a concrete defect in the changed behavior before assigning a priority.
Mention a genuine documentation or process observation once, only under
non-blocking `Questions`, without a priority or inline comment.

### Frontend review evidence

For UI changes, read the [frontend review evidence contract](../../../docs/frontend-review-evidence.md)
and the ticket/PR's visual eval. Inspect supplied localhost demo instructions,
observations and screenshots against
changed routes, states, viewports and visible pass criteria at the reviewed
revision. Record the links/revision and what was inspected in the assessment.
Tests and CI alone cannot establish this evidence. Missing, inaccessible, stale
or uninspected visuals are an explicit review-readiness/completion gap; say
which acceptance remains unverified even when the code review has no findings.
Do not invent a code defect or priority merely because an artifact is absent.

This evidence review is **prompt-level**. Use a runtime browser only under the
optional-probe rules below. A denied probe still permits submitting the code
review with its limitations; it does not turn unverified UI acceptance into PASS.
The implementer/review loop retains the frontend completion blocker.

### Optional runtime probes

The review rests on the diff, the code it touches, `gates.test` and the project
proof gate. Any other check is an optional runtime probe: a browser, a GUI app,
Computer Use, a process listing (`ps`) to watch a slow gate, and the like. Use one
only when the host already permits it. Never ask for, retry around or work
around a denial: no second browser binary, no switch to Computer Use, no change to
permissions, the sandbox or approval settings.

A denied optional probe does not block the review:

- name the probe and what it would have checked in the review summary;
- post a suspicion that needed it as a non-blocking question, never as a finding;
- finish and submit the review.

A denied required step (the reviewer identity check, GitHub reads, the review
submission, assigned scratch writes, the diff, `gates.test`, or the project proof
gate) still stops the review without posting. Under run-review return
`{"status":"BLOCKED","required_operation":"<failed operation>","reason":"<sanitized observed error>"}`.
Name the actual operation and error; never include credentials. The runner
redacts the supplied reviewer credential, normalizes control characters and
bounds the operation/error before including them in its BLOCKED reason.
Cleanup is never a required step: see "Temporary files and cleanup".

This rule is prompt-level. Under run-review the runner still blocks a Claude round
whose JSON envelope records any tool denial (`../pr-loop/references/routing.md`),
so it takes effect for Codex and Antigravity reviewers and for standalone reviews.

### Project proof gate

If `review_gate.skill_path` is configured and any changed path matches
`review_gate.scope`, read that skill. Run it against the merge base and PR
head in Round 1. For follow-ups, pass the previous reviewed head and current
head as `base_ref head_sha` to keep proof within the selected diff. Use the
**tracked** copy at the configured path. An untracked sibling copy may be
older and scoped to the current branch only.

Verify the dependency before relying on it, and **fail closed** if it is missing:

```bash
GATE="<review_gate.skill_path>"
if ! git ls-files --error-unmatch "$GATE" >/dev/null 2>&1; then
  echo "project proof gate unavailable: $GATE is not tracked in this checkout" >&2
  # Do not review gated paths unproven — say so in the review body and post
  # observations on those paths as non-blocking questions only.
fi
```

A clean clone that cannot find the gate must **say so in the review body** rather
than fall back to unproven defect claims on the gated paths. The gate being
absent is a reportable condition, not a licence to skip it silently.

Applying the project proof gate adds its proof requirement to the general review:

- Post defects on gated paths only when backed by a failing test, verifier
  rejection, schema error, or demonstrated invariant violation.
- Keep proof-only test files outside the repository or in the disposable
  checkout; "Temporary files and cleanup" says who removes them, and when.
- Downgrade unproven suspicions on gated paths to clearly labeled non-blocking
  questions; do not phrase them as defects or use them alone to request changes.

When `review_gate.skill_path` is null, none of this applies — run the general
review and state in the report that the project configures no proof gate.

## 3. Build the prioritized review

Use one finding per issue and cite the smallest changed line range that
establishes the defect:

```text
[P1] Use an imperative, actionable title

Explain the concrete input or call path, the resulting wrong behavior, and why it
matters. State the requested outcome clearly, without prescribing an unnecessary
implementation.
```

Priority meanings:

Apply this materiality rubric (**prompt-level**) and cite the affected input,
caller or contract.

- **`P0`** — data loss, security or authentication breach, crash or corruption
  on a reachable production path, or silent violation of a declared repository
  invariant on real inputs.
- **`P1`** — a concrete defect in this PR that breaks a live caller, public API
  or schema contract, ticket acceptance criterion, or real production or
  fixture dataset. The following cases never qualify as `P1`. Cap them at `P2`.
  - Failures on synthetic adversarial or fuzz inputs in modules with zero
    production importers.
  - Defects in offline heuristic or eval scripts outside declared negative
    controls.
  - Violations of rules deferred to a later milestone.
- **`P2`** — a real edge-case defect or missing validation that breaks neither
  current acceptance nor real datasets. Eligible for backlog follow-up from
  Round 2 onward.
- **`P3`** — a minor improvement. Never start another round for it.

Put any non-blocking questions under `### Questions` after the assessment and before the marker.
Mention material test gaps or residual risks in the review summary, but never
inflate a test gap into a defect without a demonstrated failure mode.

## 4. Submit the review immediately

Prefer one GitHub review containing all inline comments, ordered by priority.
Anchor every inline comment to a changed line on the PR head. Every inline finding must also appear in the numbered summary with priority,
title and path:line; inline bodies start with [P0]–[P3] and the same title.
The review body must follow this shape:

```markdown
## <REVIEWER_LABEL> review

**Review performed by <REVIEWER_LABEL>.**

Reviewed `<short-head-sha>` against `<base-branch>`.

### Findings

1. **[P1] Short title** — `path/to/file.py:42`
2. **[P2] Short title** — `path/to/other.py:18`

### Overall assessment

One concise assessment, followed by material test gaps or residual risks.

<!-- <REVIEW_MARKER> head:<full-head-sha> -->
```

End each numbered finding at the closing backtick. When the cited file or line is
deleted by the PR, append exactly ` (deleted line)` after that backtick, for a
single line or a range:

```markdown
3. **[P2] Short title** — `path/to/removed.py:2` (deleted line)
```

`/pr-loop` rejects any other trailing text as a malformed finding.

Omit `Findings` when there are none. For a clean review, post a `COMMENT` review
whose assessment says `No findings.` and still includes the actual engine attribution and
idempotency marker.

Set REVIEWER_LABEL to Codex, Claude or Antigravity from the actual engine.
An Antigravity reviewer writes `**Review performed by Antigravity.**`.
Re-read the remote head before submission and stop on drift.
Set `commit_id` explicitly to the full reviewed head SHA. Include exactly
one corresponding marker in the review body.

```text
<!-- codex-review head:<full-head-sha> -->
<!-- claude-review head:<full-head-sha> -->
<!-- antigravity-review head:<full-head-sha> -->
```

Submit through the GitHub review API so the body, event, and ordered inline
comments are one review. Set `event` explicitly to `COMMENT` unless the user
explicitly requested `REQUEST_CHANGES`; never leave a pending review. Do not
infer `REQUEST_CHANGES` from P0/P1/P2 findings. Re-check
`GH_TOKEN="$REVIEWER_TOKEN" gh api user --jq .login` immediately before the write
and compare it against `$REVIEWER`; a mismatch at that moment stops the post.

Write the review payload to a file first (in the scratch directory under
run-review), then submit it with `gh api --method POST … --input <file>` in a
shell call that holds only that identity re-check and the post. A host that
refuses one command rejects its whole shell call, so no other command (a
cleanup, a probe, the verification below) shares it. Verify in a later call.

If an explicitly requested `REQUEST_CHANGES` review is rejected because
`$REVIEWER` owns the PR, verify that no review with the idempotency marker was
created, retry once as `COMMENT`, and state the fallback in the report back.

If an inline anchor is rejected, do not silently lose the finding. Verify that no
review with the idempotency marker was created, then retry once with the affected
finding in the top-level review body and its file/line citation. Avoid duplicate
submissions.

After posting, fetch the submitted review and verify all of the following:

- author login is `$REVIEWER`;
- state matches the intended event;
- body contains the actual engine label and exact head-SHA marker;
- commit_id is the reviewed head and the remote head is still unchanged;
- every planned finding appears either inline or in the top-level body.

## Report back

When launched by run-review, honor its final JSON report format with actual
submitted review_id and head (or status BLOCKED); include human details in the
GitHub review body. Once the review is submitted and verified, report its
review_id: nothing that follows, cleanup included, turns it into BLOCKED. Standalone, return the PR URL, review URL or ID, event, and counts by
priority. State that no code was changed or pushed, and whether the project proof
gate ran, was absent (`review_gate.skill_path: null`), or failed closed. If
posting failed, say so plainly and include the blocking error; never imply that a
local draft was published.

## What this skill is NOT for

- Fixing findings, replying to threads, or resolving them — that is
  `tools/github/review-comments`.
- Merging, approving, dismissing, or changing PR state.
- Reviewing human-authored PRs, unless the user explicitly names one.
- Style-only passes: this is a defect-first review.
