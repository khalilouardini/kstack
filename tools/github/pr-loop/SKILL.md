---
name: pr-loop
version: 0.19.0
description: Drive an independent review/fix loop on one PR to CLEAN, BLOCKED, or ROUNDS_EXHAUSTED. The implementation session keeps fixes. A different engine reviews with verified GitHub identity and head evidence. Use when asked to "run the review loop", "ping-pong this PR", or "/pr-loop <PR#>". (kstack)
---

# pr-loop — run the review ping-pong to a stop condition

## When to invoke

One open PR needs review rounds driven to a stop condition without a human in
the seat: review → fix → reply → re-review, until the PR is clean, a
disagreement blocks it, or the round budget runs out. Invoke as
`/pr-loop <PR#> [--max-rounds N] [--allow-path PATH] [--override-cap "reason"] [--merge | --orchestrated <journal-path>] [--any-author] [--implementation-engine codex|claude|antigravity] [--reviewer-engine codex|claude|antigravity] [--single-reviewer | --also-review-with codex|claude|antigravity] [--model M] [--effort E] [--fast | --no-fast] [--ci-wait MIN] [--defer-ci | --no-defer-ci] [--review-slots N] [--slot-wait SEC] [--test-slots N]`. Not for reviewing a
human-authored PR, not for deciding contested design questions, and not for
approving — see "What this skill is NOT for".

**Try two independent reviewers on the first head. Require at least one.**
For Claude work, `/pr-loop 123` uses Codex (Astra) and Antigravity (Neon)
when both are ready. Either can review alone. For Codex work try Claude and
Antigravity. For Antigravity work try Codex and Claude. The project mapping
determines which reviewer goes first. Later heads use one available reviewer.
Never review the implementation with its own engine.

- `--single-reviewer` limits launches to one available reviewer.
- `--reviewer-engine` alone requires the named reviewer and launches only it.
- `--also-review-with` requires a second distinct engine on the first head.
  Reject duplicate, empty, conflicting or self-review choices.

Codex reviewers use Fast mode by default. Use `--no-fast` to use the host's
configured service tier. Repositories with `ci.defer` configured defer CI by
default. Use `--no-defer-ci` for ordinary CI when the PR has no deferred CI
hold or same-head state. `--fast` and `--defer-ci` remain explicit requests.

## Parent-controlled checkpoints

Only for `--orchestrated <journal-path>`, read
[review and CI](../../linear/orchestrate/references/review.md) first. Require
the verified `/next` child and its live parent, issue, repository and worktree.
Send the PR binding immediately. Reject `--merge` and `--no-defer-ci`. For
`ci.checks: all` or `required`, require `ci.defer`, its workflow protocol and a
verified `quiet` hold before paid review. With verified `ci.checks: none`, omit
hold operations. Keep every preflight and local gate. Return verified findings
to the parent at step 3 before fixing, stopping on a repeat, or releasing CI.
The parent's decision for this review and head controls the next action. Yield
to it on caps, disagreements and gate failures. Do not request a human rerun.

Only this mode can resume a ledger hit with a documented corrective action.
Re-enter with the same journal on every resume. For a pending step 3
decision, reverify the saved checkpoint as described in review and CI
above before continuing that step. A changed head requires a new guard
check. The parent counts distinct reviewed heads across resumes.
At the cap, any findings trigger `ESCALATE_HUMAN`, including P0/P1.
Below the cap the parent arbitrates P2/P3-only reports from Round 2. A held track needs a recorded
`human_override` to fix again. Never push fixes without the parent's
explicit `FIX` for those findings. After CI release require the parent's
`repair` and fresh `FIX` first. These child restrictions are prompt-level.

For a parent decision of `ACCEPTED_WITH_FOLLOWUPS`, run step 3a only after
the parent explicitly adjudicates each nonblocking finding and authorizes
release. Report that separate verdict once all gates pass. Never call it
`CLEAN`. Only the parent merges.

## Configuration — read `.agents/stack.yml` first

Read `.agents/stack.yml` at the consuming repo's root (schema: kstack
`CONVENTIONS.md` §2) before preflight. A host-local file can replace the `identities` block on this machine, so when
`project` is set, run this with its value before using any `identities.*` login:

```bash
python3 "$(cat "${KSTACK_STATE:-$HOME/.kstack}/stack-root")/bin/resolve-identities" --project "<project>"
```

It prints `null` when this machine has no such file: use the block. It prints a
JSON object when it does: those logins replace the block, and the final report states its
`source`. Non-zero exit → **refuse**, quoting its message.

- **`identities.maintainer`** — the human maintainer's gh login. This account
  opens every PR, governs the repository, and is the only account that ever
  merges.
  Missing or null → **refuse**, naming `identities.maintainer`.
- **`identities.reviewer`** — the review-agent login, normally Codex, that
  publishes reviews in the default route. Missing or null → **refuse**, naming `identities.reviewer`.
- **`identities.implementer`** — the implementation-agent login, normally
  Claude, that publishes fixes and replies in the default route. Missing or null → **refuse**,
  naming `identities.implementer`. All three identities are required *here*,
  unlike `review-comments`, which degrades to human-account replies when no
  implementer is configured. This loop is unattended: posting under the
  maintainer's own account with nobody watching is not a degradation the loop
  gets to choose on its own.
- **`gates.lint`, `gates.test`** — the implementer's pre-push gate,
  `<gates.lint> && <gates.test>`. Either missing or null → **refuse**, naming
  the exact key. A gate that defaults open is not a gate.
- **`ci.checks`** — which of the PR's checks must be green at the reviewed head
  before the loop may report `CLEAN` (step 3a). `required` → the base branch's
  required status checks (`gh pr checks --required`); `all` → every check
  GitHub reports on the head, for a repo that marks none as required; `none` →
  no CI gate, for a repo with no CI, stated in the final report. Missing or null
  → **refuse**, naming `ci.checks`: without it `CLEAN` would certify a head whose
  CI nobody read. `required` on a base branch that requires nothing never turns
  green — gh reports `no required checks reported` and the gate times out — so
  such a repo sets `all`.
- **`ci.defer`** — a non-null block enables deferred CI by default. It specifies
  the `ci:hold` label and opted-in workflow filenames and path filters. Read
  [references/deferred-ci.md](references/deferred-ci.md) for setup, durable state,
  hold/release commands and run verification. A missing or null block defaults
  to ordinary CI. Explicit `--defer-ci` requires the block, and deferred CI
  requires `ci.checks: required` or `all`.
- **`review_gate.skill_path`** — the project's "prove the bug" review skill,
  and **`review_gate.scope`**, the diff paths that trigger it. Non-null → the
  reviewer round is expected to run it over matching diffs, and preflight
  asserts it is **tracked** (an untracked copy is not a dependency). **Null →
  rounds run without a project review gate**, using the generic reviewer only;
  say so once in the final report, plainly: *"no project review gate configured
  (`review_gate.skill_path: null`) — rounds ran with the generic reviewer
  only."* Do not substitute a guessed skill.

- **`review_loop`** — optional per-PR limits (CONVENTIONS.md §2). For each
  configured non-null integer, append the matching flag and value to
  `GUARD_ARGS` during preflight. Defaults are `max_total_rounds` 3,
  `max_file_rounds` 2, `max_prod_growth_pct` 40 and `max_prod_growth_lines` 200.
  Use hyphens in flags, e.g. `--max-total-rounds 3`. Reject invalid values.
  Append each explicit `--allow-path` and its exact path separately. A human
  may supply `--override-cap` with a fresh, nonempty reason for one additional
  reviewed head. Put that pair in `OVERRIDE_ARGS` only for that check.
- **`review_model.slug`, `review_model.followup_slug`, `review_model.effort`,
  `review_model.escalated_slug`, `review_model.escalate_above_lines`,
  `review_model.escalate_above_files`, `review_model.escalate_paths`, and
  `review_model.escalated_effort`** —
  select the Codex reviewer model and reasoning effort (CONVENTIONS.md §2).
  The first review defaults to `gpt-6.3-astra` at `high`. A configured risk
  trigger selects the escalated pair, by default `gpt-6.3-astra` at `xhigh`.
  Size triggers default to disabled and `escalate_paths` defaults to empty.
  Follow-ups use `followup_slug` and the ordinary `effort`. If `followup_slug`
  is missing or null, use an explicit `slug` or fall back to `gpt-6.2-sol`.
  Use `--model gpt-6-luna --effort high` for a lower-cost pass. State the
  resolved pair and its source in each round and the final report.
- **`claude_review_model` and `antigravity_review_model`** each supply their
  own `slug` and `effort`. Announce missing/null defaults of `sonnet` / `high`
  for Claude and `gemini-4-neon-high` / `high` for Antigravity. Only apply
  `--model` and `--effort` overrides to the primary reviewer.

Missing `.agents/stack.yml` altogether → refuse and name the file.

## What this skill drives

This skill is the **driver** for two review skills that already exist and are
composed by reference:

- **the reviewer** — kstack [`tools/github/review-claude-pr`](../review-claude-pr/SKILL.md),
  run by the resolved independent engine, posts a `COMMENT` review as `$REVIEWER`.
- **the implementer** — kstack [`review-comments`](../review-comments/SKILL.md),
  stays in this implementation session, fixes code and replies as `$IMPLEMENTER`.

Neither one decides when to stop. This one does. It is **unattended by design**:
it posts, pushes, and replies without asking. It never merges unless `--merge`
was passed on the invocation.

## Resolve engine roles first

Read [references/routing.md](references/routing.md) and follow it before the
preflight below. If unreadable, stop. It owns provenance, role selection, host
checks, canonical skill resolution and CLI invocation. Bootstrap the controller
before running its resolver:

Keep bootstrap, routing, preflight, and rounds in one persistent shell process
(or one private controller script). The exit trap removes `SCRATCH`; running
bootstrap alone in an ephemeral shell destroys the pinned route before step 1.

```bash
PR=<number>
MAINTAINER="<identities.maintainer>"
DEFAULT_REVIEWER="<identities.reviewer>"
DEFAULT_IMPLEMENTER="<identities.implementer>"
DEFAULT_REVIEWER_ENGINE="<review_engines.reviewer, or codex>"
DEFAULT_IMPLEMENTER_ENGINE="<review_engines.implementer, or claude>"
ALSO_REVIEW_WITH="<--also-review-with value, or empty>"
SINGLE_REVIEWER="<true iff --single-reviewer was passed>"
REVIEWER_PINNED="<true iff --reviewer-engine was passed>"
AUTHOR_ARGS=()  # append explicit --implementation-engine, --reviewer-engine and --any-author only
REPO_ROOT=$(git rev-parse --show-toplevel)
STACK_ROOT=$(cat "${KSTACK_STATE:-$HOME/.kstack}/stack-root")
test -r "$STACK_ROOT/tools/github/pr-loop/SKILL.md"
REVIEW_SKILL="$STACK_ROOT/tools/github/review-claude-pr/SKILL.md"
test -r "$REVIEW_SKILL"
SCRATCH=$(mktemp -d)  # outside the repository; stop if creation fails
test -d "$SCRATCH"
trap 'test -n "$SCRATCH" && rm -rf -- "$SCRATCH"' EXIT
MAINTAINER_TOKEN=$(gh auth token --hostname github.com --user "$MAINTAINER")
test "$(GH_TOKEN="$MAINTAINER_TOKEN" gh api user --jq .login)" = "$MAINTAINER"
BOOTSTRAP_TOKEN="$MAINTAINER_TOKEN"  # the controller's routing reads
OWNER_REPO=$(GH_TOKEN="$MAINTAINER_TOKEN" gh repo view --json nameWithOwner --jq .nameWithOwner)
```

Resolve the exact PR with the shared contract and pin route.json. All role
placeholders below mean resolved roles. Never infer the engine from a bot name.
Before creating a ledger or starting a paid review, verify the invoking host
independently of the route:

```bash
python3 "$STACK_ROOT/tools/github/pr-loop/bin/require-controller-host" \
  --route "$SCRATCH/route.json" || exit 2
```

An unknown, ambiguous, or mismatched host blocks. Do not use a route field as
the host claim; no whole-loop delegation or fallback self-review.

## Review and test permits

`--review-slots N` bounds paid reviewer processes, not the whole review/fix/CI
loop. Validate a positive integer and pass `--review-slots N` to **every**
`bin/run-review` call, including later rounds. It acquires a host-local permit
for the resolved engine/account, rechecks the head and existing review after
waiting, then releases the permit when the reviewer exits. Fixes and CI hold no
reviewer permit. Keep one controller, its existing round cap, exact-head markers
and durable repeat-finding ledger; this option never restarts a terminal loop.
`--slot-wait SEC` sets a separate reviewer-permit wait (default 7200 seconds);
it never reduces the reviewer's 1800-second process timeout. If the helper
returns `SLOT_WAIT_TIMEOUT` with exit 75, that reviewer did not start. Stop with a
retryable queue-wait report: `verdict: BLOCKED`,
`block_reason_code: SLOT_WAIT_TIMEOUT`. Report any `completed_review` and
whether it was reused. Keep the checkpoint incomplete until both requested
reviews are verified.
A later invocation rechecks the current head and route before attempting the round again.

`--test-slots N` bounds expensive local gates. For each lint/test/build command,
run the configured command through `core/land/bin/with-slot --group local-tests
--limit N -- <shell> -c <exact-command>` from the canonical physical stack root,
with the verified worktree as cwd. Forward the same bound into review-comments
as `--test-slots N` and into land instructions. It changes neither which tests are authorized nor CI
requirements. Default state is outside the repository in KSTACK_STATE. Do not
hold a local-test permit while waiting for paid review or CI.

## Preflight — run once, stop on any failure

Every variable the round uses is defined by the bootstrap, routing contract, or
this preflight. Do not run the round against a partial preflight.

Project trust is **not an additional preflight gate**. An absent exact-path
`projects.<path>.trust_level` entry, an unchanged config file, or unset
`CODEX_HOME` does not establish the reviewer's effective filesystem/network
permissions. Follow the permission diagnosis in `references/routing.md`: check
submitted exact-head evidence first, then let the reviewer test its required
access before reading the diff. Do not refuse a launch solely from a config-file
inspection or ask the user repeatedly to save a trust entry. A concrete denied
required operation still blocks; never change trust or bypass permissions for it.

```bash
MAX_ROUNDS=2
N=0
ROUND_OVERRIDE="<--max-rounds value, or empty>"
if [ -n "$ROUND_OVERRIDE" ]; then
  MAX_ROUNDS="$ROUND_OVERRIDE"
fi
if ! [[ "$MAX_ROUNDS" =~ ^[0-9]+$ ]] || ! [ "$MAX_ROUNDS" -gt 0 ]; then
  echo 'BLOCKED: --max-rounds requires a positive integer' >&2
  exit 2
fi
printf 'Review cap for this invocation: %s rounds\n' "$MAX_ROUNDS"
# REVIEWER and IMPLEMENTER were read from pinned route.json above.
CI_CHECKS="<ci.checks>"                                  # required | all | none
CI_WAIT_MIN=30                                           # --ci-wait overrides: minutes step 3a
                                                         # waits for pending checks
CI_DEFER_CONFIGURED="<true iff ci.defer is present and non-null; otherwise false>"
```

Set `FAST_MODE` and `DEFER_CI_MODE` to `on` for their positive flags, `off` for
their negative flags, or `auto` when neither form is passed. Reject supplying
both forms of either option. Resolve the modes using the pinned reviewer
engine before preparing the deferred CI hold or launching a review.
Keep the automatic candidate separate from any explicitly required reviewer.

```bash
OTHER_ENGINE="$ALSO_REVIEW_WITH"
if [ -z "$OTHER_ENGINE" ] && [ "$REVIEWER_PINNED" != true ]; then
  for candidate in codex claude antigravity; do
    if [ "$candidate" != "$IMPLEMENTER_ENGINE" ] && [ "$candidate" != "$REVIEWER_ENGINE" ]; then
      OTHER_ENGINE="$candidate"
    fi
  done
fi
```

```bash
DEFER_CI=false
if [ "$DEFER_CI_MODE" = on ] || { [ "$DEFER_CI_MODE" = auto ] && [ "$CI_DEFER_CONFIGURED" = true ]; }; then
  if [ "$CI_DEFER_CONFIGURED" != true ]; then
    echo 'BLOCKED: --defer-ci requires ci.defer' >&2
    exit 2
  fi
  if [ "$CI_CHECKS" != required ] && [ "$CI_CHECKS" != all ]; then
    echo 'BLOCKED: deferred CI requires ci.checks: required or all' >&2
    exit 2
  fi
  DEFER_CI=true
fi

REVIEW_ARGS=()
if [ "$REVIEWER_ENGINE" = codex ] && [ "$FAST_MODE" != off ]; then
  REVIEW_ARGS=(--fast)
elif [ "$FAST_MODE" = on ] && [ "${OTHER_ENGINE:-}" != codex ]; then
  echo 'BLOCKED: --fast is Codex-only' >&2
  exit 2
fi
```

Continue preflight with the resolved modes:

```bash
REVIEWER_TOKEN=$(gh auth token --hostname github.com --user "$REVIEWER")
IMPLEMENTER_TOKEN=$(gh auth token --hostname github.com --user "$IMPLEMENTER")
test "$(GH_TOKEN="$MAINTAINER_TOKEN" gh api user --jq .login)" = "$MAINTAINER"
test "$(GH_TOKEN="$REVIEWER_TOKEN" gh api user --jq .login)" = "$REVIEWER"
test "$(GH_TOKEN="$IMPLEMENTER_TOKEN" gh api user --jq .login)" = "$IMPLEMENTER"

OWNER=${OWNER_REPO%/*}; REPO=${OWNER_REPO#*/}
# Reuse the bootstrap SCRATCH and pinned route.json; never overwrite them here.

# durable, per-PR answered-findings ledger — OUTSIDE $SCRATCH and outside $REPO_ROOT,
# because the repeat-finding guard must survive this invocation. See step 5.
STATE_DIR="${KSTACK_STATE:-$HOME/.kstack}/pr-loop"
mkdir -p "$STATE_DIR"
LEDGER="$STATE_DIR/$OWNER-$REPO-$PR"
touch "$LEDGER"
LOOP_STATE="$STATE_DIR/$OWNER-$REPO-$PR.loop.json"
GUARD_ARGS=()     # add configured limits and explicit --allow-path values here
OVERRIDE_ARGS=()  # only the human-authorized --override-cap and reason, if any

# Shared invocation flags and engine defaults. Explicit model/effort flags pin
# their slots for the primary reviewer only.
PINNED_MODEL="<--model value, if passed>"
PINNED_EFFORT="<--effort value, if passed>"
MODEL_PINNED="<true iff --model was passed>"
EFFORT_PINNED="<true iff --effort was passed>"
CLAUDE_BASE_MODEL="<claude_review_model.slug, or sonnet>"
CLAUDE_BASE_EFFORT="<claude_review_model.effort, or high>"
ANTIGRAVITY_BASE_MODEL="<antigravity_review_model.slug, or gemini-4-neon-high>"
ANTIGRAVITY_BASE_EFFORT="<antigravity_review_model.effort, or high>"

# Keep missing/null values empty until step 2 so a configured slug can also
# serve as the follow-up model for projects without a followup_slug.
BASE_MODEL="<review_model.slug, or empty>"
FOLLOWUP_MODEL="<review_model.followup_slug, or empty>"
BASE_EFFORT="<review_model.effort, or empty>"
ESCALATED_MODEL="<review_model.escalated_slug, or empty>"
ESCALATED_EFFORT="<review_model.escalated_effort, or empty>"
ESCALATE_ABOVE="<review_model.escalate_above_lines, or empty>"
ESCALATE_FILES="<review_model.escalate_above_files, or empty>"
# Unquoted, the shell expands each glob against this checkout before any changed
# path is compared, and zsh stops with "no matches found" when no file matches.
ESCALATE_PATHS=(<review_model.escalate_paths, each in single quotes, or no elements>)

# the reviewer contract this loop delegates to, resolved through the host's installed
# skill path (bin/install symlinks stack skills there). If your host installs skills
# somewhere else, assert that path instead — but assert one.
test -r "$REVIEW_SKILL"  # canonical absolute path from the shared routing contract

# the project review gate, ONLY when review_gate.skill_path is non-null — tracked,
# because an untracked copy is not a dependency
git -C "$REPO_ROOT" ls-files --error-unmatch "<review_gate.skill_path>" >/dev/null

# baseline of files already untracked here, so the pre-push guard can tell them
# from anything THIS loop leaves uncommitted
git status --porcelain --untracked-files=all | sort > "$SCRATCH/untracked-baseline.txt"
GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json number,state,isDraft,headRefName,headRefOid,mergeable,author

# Authorship and engine scope were resolved from complete REST commit evidence.
```

Require state OPEN, the canonical skill and verified credentials named by the
route. Let `run-review` check CLI availability after checking for reusable
reviews. Never require a particular model login for automatic discovery.
Report `unavailable_reviewers` when present. No verified independent review,
a denied required operation or missing GitHub credentials means BLOCKED.

The shared resolver enforces authorship independently of engine choice.
Maintainer-opened PRs with Codex, Claude or Gemini/Antigravity attribution
are eligible. Mixed provenance needs explicit `--implementation-engine`.
Without agent evidence also require `--any-author`. Forward those options and
any explicit `--reviewer-engine` to both child skills and report any exception.
Do not treat an exact PR number passed
by this controller as an implicit authorship override.

### Bind to the PR's branch — before any round

`review-comments` scopes its *comment lookup* to `$PR`, but its edits, commits,
and pushes go to **whatever is checked out**. Running `/pr-loop 123` from the
default branch or an unrelated branch would apply fixes to the wrong branch and
leave PR 123 untouched. Bind explicitly:

```bash
HEAD_REF=$(GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json headRefName --jq .headRefName)
HEAD_OID=$(GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json headRefOid  --jq .headRefOid)

test "$(git rev-parse --abbrev-ref HEAD)" = "$HEAD_REF"   # right branch
test "$(git rev-parse HEAD)" = "$HEAD_OID"                # not behind or ahead of the PR head
test -z "$(git status --porcelain -uno)"                  # no unstaged tracked changes to sweep into a fix commit
```

Re-run this block **at the start of every implementer pass**, not just once — the
PR head moves each round, and a concurrent session sharing this working
directory can move the branch underneath you.

### The pre-push guard — a different check, not the same one

The block above cannot be reused before the push. By then the implementer has
committed its fix, so `git rev-parse HEAD` is the *new* commit while
`headRefOid` is still the old remote one until the push lands — the equality
assertion would fail on every round that actually fixed something, and the loop
would exit `BLOCKED` at the exact moment it should publish. What the push needs
verified is different: that **the remote has not moved under you**, and that
**what you are pushing descends from what you reviewed**.

```bash
git fetch -q origin "$HEAD_REF"
test "$(git rev-parse --abbrev-ref HEAD)" = "$HEAD_REF"    # STILL the PR's branch — see below
test "$(git rev-parse "origin/$HEAD_REF")" = "$HEAD_OID"   # remote head unchanged since the round began
git merge-base --is-ancestor "$HEAD_OID" HEAD              # local commits build on it, no rewrite
test -z "$(git status --porcelain)"                        # every fix committed — untracked included
```

Two of those lines are easy to get wrong, and both failures are silent:

- **The branch-name assertion is not redundant with ancestry.** Ancestry checks
  *history*, not which branch is checked out. If a concurrent session switches
  this shared worktree to another branch that also descends from `$HEAD_OID`,
  the remote-equality, ancestry and cleanliness checks all pass, and the push
  lands on that other branch — leaving the PR unchanged or publishing unrelated
  work. The relaxed ancestry rule replaces the *`HEAD` OID* equality from the
  binding block, never the branch name.
- **`git status --porcelain` here, without `-uno`.** `-uno` hides untracked
  files, and the implementer contract asks for new regression tests where they
  fit — an unstaged new test file leaves the cleanliness check passing while the
  code change pushes without its test.

> **Worked example (OGUR).** In the working tree this guard was written against,
> `git status --porcelain -uno` reported 0 entries while `git status --porcelain`
> reported 122. The `-uno` form would have passed every round while the untracked
> half of the change never left the machine. That gap is the whole reason the
> guard drops `-uno`.

Because a repo can carry a large pre-existing untracked set, a bare
`--porcelain` assertion may fail before the first round. Snapshot the permitted
set at loop start and diff against it instead, so the guard rejects only paths
**this loop** created:

```bash
# once, before round 1
git status --porcelain --untracked-files=all | sort > "$SCRATCH/untracked-baseline.txt"

# in the pre-push guard, replacing the bare assertion above
git status --porcelain --untracked-files=all | sort > "$SCRATCH/untracked-now.txt"
test -z "$(comm -3 "$SCRATCH/untracked-baseline.txt" "$SCRATCH/untracked-now.txt")"
```

**`comm -3`, both directions — not `comm -13`.** A one-way check catches only
*additions*, and the dangerous case is a *disappearance*. If the implementer
reaches for `git add -A`, every pre-existing untracked file is swept into the
fix commit; their `??` lines vanish from `untracked-now`, a one-way diff comes
back empty, every guard passes, and the push publishes unrelated workspace
files — which can mean archived run data, `.env`-adjacent scratch, and other
things that must never leave the machine. A deleted baseline file is invisible
the same way. `comm -3` prints lines unique to *either* side, so both are caught
by the one assertion.

Any line unique to `untracked-now` is a file this loop produced and did not
commit; any line unique to the baseline is a file this loop committed or deleted
that it had no business touching. Either way, exit `BLOCKED` and name the paths.

This is also why the implementer must stage explicitly — `git add <path>` for the
files it changed, never `git add -A` in a tree carrying hundreds of untracked
paths.

Launch and verify each independent reviewer through `bin/run-review` as specified
in the shared routing contract. It inherits host permissions, captures reports,
and verifies submitted GitHub evidence. Automatic selection may skip a
reviewer whose CLI is signed out before launch. A missing GitHub credential,
a denied required operation or a failure after launch blocks the round.
Never change host policy to make a review succeed.

## Deferred CI after preflight

Before any round, inspect PR labels and
`$STATE_DIR/$OWNER-$REPO-$PR.ci-hold.json`. A `ci:hold` label or saved deferred
state at the current head requires deferred CI. If `DEFER_CI=false`, stop with
`/pr-loop <PR#> --defer-ci` as the resume command. Never let held/skipped checks
satisfy the ordinary CI gate.

When `DEFER_CI=true`, read [references/deferred-ci.md](references/deferred-ci.md)
and follow its controller setup after every ordinary preflight/binding check
passes. Acquire the hold once at each freshly bound round head, before any
paid review. Stop on helper failure. Local gates and review routing remain in
force.

A default hold needs an applicable workflow. Only when `DEFER_CI_MODE=auto`,
the loop is standalone, and the inspection above found neither a `ci:hold`
label nor saved state at the current head, run the reference's `applies`
command at the bound head before the first `hold`. `CI_DEFER_NOT_APPLICABLE`
means no hold can apply, because no configured workflow's `paths` match this PR
or its head is a fork: set `DEFER_CI=false` for this invocation, use the
ordinary CI gate and quote the result's `reason` in the report.
`CI_DEFER_APPLIES` keeps the hold. A nonzero result blocks. Explicit
`--defer-ci` and `--orchestrated` runs skip this check, so `hold` still refuses
a PR that no deferred workflow covers.

## Local status for Triage Watch

After preflight, initialize this once in the persistent controller shell:

```bash
WATCH_RUN=$(python3 -c 'import uuid; print(uuid.uuid4().hex)')
watch_stage() {
  local -a WATCH_DEFER=()
  if [ "$DEFER_CI" = true ]; then WATCH_DEFER=(--defer-ci); fi
  python3 "$STACK_ROOT/tools/github/pr-loop/lib/loop_status.py" \
    --repo "$OWNER_REPO" --pr "$PR" --run "$WATCH_RUN" --controller "$$" \
    --head "$HEAD" --round "${2:-$N}" --max-rounds "$MAX_ROUNDS" --stage "$1" \
    "${WATCH_DEFER[@]}" || true
}
```

Once step 1 verifies the bound head, call `watch_stage binding`. Pass
`--watch-loop "$WATCH_RUN" "$$" "$N" "$MAX_ROUNDS" "$DEFER_CI"` to
`bin/run-review`; it publishes the actual permit wait and reviewer launch.
At steps 3, 3a and 4 call `watch_stage reading`, `watch_stage checking_ci`, or
`watch_stage fixing` on entry. Publish `clean`, `blocked`, or `exhausted` before
reporting a terminal verdict. For exhaustion pass the actual completed round
count and bind the final verified head if the implementation just pushed it.
Publish a changed head only after its existing verification passes. An
unavailable local status record never changes a review, CI, or merge decision.

## The round

Announce the cap before starting. The default is **2 rounds** per invocation.
Use `--max-rounds N` to override it, for example `--max-rounds 3` for a high-risk
engine change. Announce the durable per-PR limits separately. Increasing the
invocation budget never raises those limits.

**1. Skip-check (and round bound).** Enforce `MAX_ROUNDS` at the start of the
loop, before any paid review. Assign `HEAD` from the current remote head and
recompute route.json from complete commit evidence. Reconcile any unexpected
head change. The loop's own guarded fix head becomes the next expected head.
Reuse the existing PR for review or CI retries.

```bash
if [ "$N" -ge "$MAX_ROUNDS" ]; then
  echo ROUNDS_EXHAUSTED
  break
fi
N=$((N+1))
HEAD=$(GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json headRefOid --jq .headRefOid)
```

After recomputing route.json with the shared resolver, require
`test "$HEAD" = "$(route_field head)"` before skipping or launching a review.
When `DEFER_CI=true`, run the reference's `hold` command at this head before the
review skip-check/paid launch. A same-head `CI_RELEASED` result resumes CI without
starting a new release or another paid review. `CI_DEFER_NOT_APPLICABLE` means a
fix removed the last path a deferred workflow covers and the helper removed this
controller's own label: a default standalone loop sets `DEFER_CI=false` and
continues with the ordinary CI gate; an explicit `--defer-ci` or `--orchestrated`
run stops as `BLOCKED`, quoting the `reason`.

**Check the durable limits before step 2.** Use all pages of reviews and
changed files. Count distinct other submitted heads for the resolved reviewer
across engines. A pair counts once. The previous SHA comes from that same
history, including on the first iteration after a restart. Verify the file
count against the pinned PR metadata to detect truncated API results.

```bash
LOOP_BIN="$STACK_ROOT/tools/github/pr-loop/bin"
GH_TOKEN="$MAINTAINER_TOKEN" gh api --paginate --slurp \
  "repos/$OWNER_REPO/pulls/$PR/reviews" > "$SCRATCH/prior-reviews.json" || exit 2
HISTORY=$(python3 "$LOOP_BIN/prior-review-count" --before-head "$HEAD" \
  --reviews "$SCRATCH/prior-reviews.json" --reviewer "$REVIEWER") || exit 2
read -r PRIOR_REVIEWS PREV_REVIEWED_HEAD <<< "$HISTORY"
GH_TOKEN="$MAINTAINER_TOKEN" gh api --paginate --slurp \
  "repos/$OWNER_REPO/pulls/$PR/files" > "$SCRATCH/files.json" || exit 2
python3 - "$SCRATCH/pr.json" "$SCRATCH/files.json" "$HEAD" <<'CHECK_FILES' || exit 2
import json, sys
pr, pages = (json.load(open(name)) for name in sys.argv[1:3])
if pr['head']['sha'] != sys.argv[3] or sum(map(len, pages)) != pr['changed_files']:
    sys.exit('BLOCKED: PR head or file count changed')
CHECK_FILES
GUARD_RESULT=$("$LOOP_BIN/loop-guard" check --state "$LOOP_STATE" --head "$HEAD" \
  --pr-diff-stats "$SCRATCH/files.json" --prior-reviews "$PRIOR_REVIEWS" \
  "${GUARD_ARGS[@]}" "${OVERRIDE_ARGS[@]}") || { printf '%s\n' "$GUARD_RESULT"; exit 2; }
OVERRIDE_ARGS=()
REVIEW_ROUND=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["review_round"])' \
  <<< "$GUARD_RESULT") || exit 2
if [ "$REVIEW_ROUND" -ne "$((PRIOR_REVIEWS + 1))" ]; then
  echo 'BLOCKED: reconcile review history with durable state' >&2
  exit 2
fi
ROUND_ARGS=(--review-round "$REVIEW_ROUND")
if [ "$REVIEW_ROUND" -ge 2 ]; then
  ROUND_ARGS+=(--prev-reviewed-head "$PREV_REVIEWED_HEAD")
fi
```

`bin/loop-guard` enforces these limits in code when called. Calling it with
complete evidence and honoring its result are **prompt-level**. Its first
check saves production additions and paths. It accepts PR files pages or an
array of `path` and integer `additions` from the merge-base numstat diff
(use zero for binary files). It excludes `tests/**`, `test/**`,
`**/__tests__/**`, `docs/**` and `*.md` from growth and scope.

- `TOTAL_ROUND_CAP` blocks at the total prior round limit, including P0/P1.
- `FILE_CHURN_CAP` blocks when any path has P0–P2 findings on more than the
  configured number of distinct prior heads, even if titles change. A retry
  excludes the current head from each path's count and preserves its history.
- `DIFF_GROWTH_CAP` requires growth strictly above **both** limits relative to
  Round 1. From zero additions only the absolute threshold limits growth.
- `SCOPE_DRIFT_CAP` blocks new production paths outside the snapshot unless
  explicitly allowed. An exception never changes the snapshot.

On exit 2 stop before launching a reviewer. Report `BLOCKED`, the reason
code and the [10-line Escalation Card](../../linear/orchestrate/references/review.md#escalation-card).
Fill in the links, evidence and CI state the helper cannot observe. A recorded
override applies to that one round only. It never bypasses the ledger,
journal, CI, or frontend requirements.

**2. Review.** For Claude or Antigravity, bind the exact pair that `bin/run-review`
receives:

```bash
if [ "$REVIEWER_ENGINE" = claude ] || [ "$REVIEWER_ENGINE" = antigravity ]; then
  if [ "$REVIEWER_ENGINE" = antigravity ]; then
    MODEL="$ANTIGRAVITY_BASE_MODEL"; EFFORT="$ANTIGRAVITY_BASE_EFFORT"
  else
    MODEL="$CLAUDE_BASE_MODEL"; EFFORT="$CLAUDE_BASE_EFFORT"
  fi
  if [ "$MODEL_PINNED" = true ]; then MODEL="$PINNED_MODEL"; fi
  if [ "$EFFORT_PINNED" = true ]; then EFFORT="$PINNED_EFFORT"; fi
  PRIMARY_MODEL="$MODEL"
  PRIMARY_EFFORT="$EFFORT"
fi
```

Run the next block when `REVIEWER_ENGINE` or `OTHER_ENGINE` is Codex.
This keeps model settings intact when only the other engine is available. A previous invocation may already have
submitted the first review. Preserve the primary's overrides separately.

```bash
# Count only submitted reviews with this account's Codex marker bound to the
# review's commit_id. Reuse the complete history fetched in step 1.
PRIOR_REVIEW_COUNT=$(python3 "$STACK_ROOT/tools/github/pr-loop/bin/prior-review-count" \
  --reviews "$SCRATCH/prior-reviews.json" --reviewer "$REVIEWER" --engine codex) || exit 2
SIZE=$(GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json additions,deletions \
  --jq '.additions + .deletions')
GH_TOKEN="$MAINTAINER_TOKEN" gh pr diff "$PR" --name-only > "$SCRATCH/changed-paths-raw.txt"
sort -u "$SCRATCH/changed-paths-raw.txt" > "$SCRATCH/changed-paths.txt"
FILE_COUNT=$(wc -l < "$SCRATCH/changed-paths.txt" | tr -d ' ')
MATCHED_PATH=$(python3 "$STACK_ROOT/tools/github/pr-loop/bin/first-matching-path" \
  --paths "$SCRATCH/changed-paths.txt" -- "${ESCALATE_PATHS[@]}") || exit 2
EFFORT="${BASE_EFFORT:-high}"
if [ "$PRIOR_REVIEW_COUNT" -gt 0 ]; then
  MODEL="${FOLLOWUP_MODEL:-${BASE_MODEL:-gpt-6.2-sol}}"
elif { [ -n "$ESCALATE_ABOVE" ] && [ "$SIZE" -gt "$ESCALATE_ABOVE" ]; } \
  || { [ -n "$ESCALATE_FILES" ] && [ "$FILE_COUNT" -gt "$ESCALATE_FILES" ]; } \
  || [ -n "$MATCHED_PATH" ]; then
  MODEL="${ESCALATED_MODEL:-gpt-6.3-astra}"
  EFFORT="${ESCALATED_EFFORT:-xhigh}"
else
  MODEL="${BASE_MODEL:-gpt-6.3-astra}"
fi
if [ "${REVIEWER_ENGINE:-codex}" = codex ]; then
  if [ "$MODEL_PINNED" = true ]; then MODEL="$PINNED_MODEL"; fi
  if [ "$EFFORT_PINNED" = true ]; then EFFORT="$PINNED_EFFORT"; fi
else
  CODEX_MODEL="$MODEL"
  CODEX_EFFORT="$EFFORT"
  MODEL="$PRIMARY_MODEL"
  EFFORT="$PRIMARY_EFFORT"
fi
```

`bin/first-matching-path` applies Python `fnmatch` (`CONVENTIONS.md` §2), not
substring or regex matching, so `*` also crosses `/` and bash and zsh get the same
answer. It prints the first matching path for the routing report. A failed
prior-review count or an unreadable path list exits 2 and blocks the round.
Optional size thresholds count all files, including generated files and fixtures.
Risk triggers apply only to the first review. To request Astra on every round,
pass `--model gpt-6.3-astra`. Pin effort separately with `--effort`.

Build the reviewer options afresh each round. Pass model settings for the
other candidate even on follow-ups so it can cover an unavailable primary.
Only forward `--also-review-with` for an explicit pair. The runner checks
GitHub history across invocation restarts.

```bash
REVIEWER_ARGS=()
if [ "$REVIEW_ROUND" -gt 1 ] || [ "$SINGLE_REVIEWER" = true ]; then
  REVIEWER_ARGS+=(--single-reviewer)
elif [ -n "$ALSO_REVIEW_WITH" ]; then
  REVIEWER_ARGS+=(--also-review-with "$ALSO_REVIEW_WITH")
fi
if [ "$REVIEW_ROUND" -eq 1 ] || [ "$REVIEWER_PINNED" != true ]; then
  case "$OTHER_ENGINE" in
    antigravity) REVIEWER_ARGS+=(--also-model "$ANTIGRAVITY_BASE_MODEL" --also-effort "$ANTIGRAVITY_BASE_EFFORT") ;;
    claude) REVIEWER_ARGS+=(--also-model "$CLAUDE_BASE_MODEL" --also-effort "$CLAUDE_BASE_EFFORT") ;;
    codex)
      REVIEWER_ARGS+=(--also-model "$CODEX_MODEL" --also-effort "$CODEX_EFFORT")
      if [ "$FAST_MODE" != off ]; then REVIEWER_ARGS+=(--also-fast); fi ;;
    "") ;;
    *) echo 'BLOCKED: unknown extra reviewer' >&2; exit 2 ;;
  esac
fi
```

Run `bin/run-review` once per round as shown in the routing reference.
Pass `ROUND_ARGS` from step 1. On Round 2+ the runner adds a prompt-level
scope fence to verify fixes and audit only the incremental diff for regressions.
It checks for reusable exact-head evidence before any paid review.
Inspect its JSON and exit status. Pass an explicit `--slot-wait` through
when supplied. For `SLOT_WAIT_TIMEOUT`/75 report the queue expiry and any
completed primary review, then stop.
Other failures mean BLOCKED with no blind retry, engine substitution or
self-review. Quote the BLOCKED JSON's `reason` and, when present, its
`reviewer_session`, `reviewer_scratch` and `submitted_review` pointers
(`references/routing.md`) in the loop's report. A `submitted_review` is a review
the reviewer posted before the round failed: the round stays BLOCKED, and a rerun
at the same head reads it through step 1 with no new paid review.

**3. Read the findings.** Verify each review ID, engine and head in `reviews`
when present. Use the combined top-level findings (summary plus inline) for
one ledger pass, one round and one implementer pass. Preserve both sets of
threads and links. One verified review suffices by default. A missing
explicitly required review or malformed evidence blocks. Report the actual
reviewing engines and any skipped CLI with its reason.
If `completed_review` is present after failure, report that ID. Retry with
the same options to reuse verified work at the same head.

After reading a successful review, record its combined findings once,
including on same-head reuse. Stop on failure. This counts distinct heads
per path independently of whether anyone has answered the finding.

```bash
"$LOOP_BIN/loop-guard" record --state "$LOOP_STATE" --head "$HEAD" \
  --review-json "$SCRATCH/round-$N.json" || exit 2
```

Check the exact-title ledger in step 5 before any response. In orchestrated
mode pause here for the parent checkpoint, including on a ledger hit.
Otherwise apply these standalone decisions in order (**prompt-level**).

- On a ledger hit stop immediately with both positions. Include the
  arbitration code and card below if applicable.
- From Round 2 onward, a nonempty report containing only `P2`/`P3`
  (including only `P3`) means `BLOCKED` with `P2_ROUND2_ARBITRATE` and the
  [Escalation Card](../../linear/orchestrate/references/review.md#escalation-card).
  Do not fix, release CI or start a third review for these findings.
- Remaining `P0`/`P1` or Round 1 `P2` findings go to step 4.
- For `No findings.` or Round 1 `P3` alone, run the frontend and CI gates
  (step 3a). Leave P3 threads for the human. No extra review for P3.

**Frontend evidence gate — before any `CLEAN` (prompt-level).** For UI changes,
follow the [frontend review evidence contract](../../../docs/frontend-review-evidence.md).
Read the ticket/PR's visual eval, including on recovered PRs or a
same-head review skip. Confirm that the localhost demo and/or screenshots are
linked, correspond to the reviewed behavior/revision and have been checked
against the visible criteria; retain the review/verification observation.
Missing, stale or uninspected required evidence means `BLOCKED`, naming the
artifact or verification still needed, even if code review says `No findings.`
and CI is green. A denied optional browser probe stays a limitation, never a
request to bypass host restrictions. Refresh affected visuals after UI fixes;
do not launch another paid review merely to retry unchanged missing evidence.

**3a. CI gate — before any `CLEAN`.** In orchestrated mode require the parent's
current-head RELEASE first, even for zero findings. A finding-free review alone is not
`CLEAN`. The implementer's pre-push gate is `<gates.test>`, which a project may scope to
the tests a branch changed, so the full suite's verdict lives in CI. Read the
checks on the reviewed head, waiting for pending ones.

When `DEFER_CI=true`, first follow the reference's **Review clear — step 3a**:
release the hold only now, then poll the pinned release runs to `CI_GREEN`.
Require their jobs to have actually executed successfully; skipped held runs
cannot pass. Share one `--ci-wait` deadline with the ordinary gate below by
setting `CI_DEFER_DEADLINE` when entering this step at each reviewed head. A
deferred failure, timeout or missing evidence blocks; head movement returns to
the next bounded round. Only `CI_GREEN` continues below. Leave the variable unset
in ordinary mode.

```bash
CI_DEFER_DEADLINE=""
if [ "$DEFER_CI" = true ]; then
  CI_DEFER_DEADLINE=$(( $(date +%s) + CI_WAIT_MIN * 60 ))
fi
```

Run the deferred release/check procedure, when selected, then the ordinary gate:

```bash
CI=""; [ "$CI_CHECKS" = none ] && CI=skipped
SCOPE=(); [ "$CI_CHECKS" = required ] && SCOPE=(--required)
DEADLINE=${CI_DEFER_DEADLINE:-$(( $(date +%s) + CI_WAIT_MIN * 60 ))}
while [ -z "$CI" ]; do
  # --json exits 0 even when checks are pending or failing (gh 2.89.0), so read
  # the buckets, never the exit code. No checks reported → empty file → wait.
  GH_TOKEN="$MAINTAINER_TOKEN" gh pr checks "$PR" "${SCOPE[@]}" --json bucket,name \
    --jq '.[] | "\(.bucket)\t\(.name)"' > "$SCRATCH/ci.tsv" 2> "$SCRATCH/ci.err" || true
  NOW=$(GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json headRefOid --jq .headRefOid)
  BUCKETS=$(cut -f1 "$SCRATCH/ci.tsv" | sort -u)
  if   [ "$NOW" != "$HEAD" ];                                   then CI=moved
  elif printf '%s\n' "$BUCKETS" | grep -qx -e fail -e cancel;   then CI=red
  elif [ -n "$BUCKETS" ] && ! printf '%s\n' "$BUCKETS" | grep -qx pending; then CI=green
  elif [ "$(date +%s)" -ge "$DEADLINE" ];                       then CI=timeout
  else sleep 60
  fi
done
# Required even when ci.checks:none skipped the loop.
NOW=$(GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json headRefOid --jq .headRefOid)
[ "$NOW" = "$HEAD" ] || CI=moved
```

| `CI` | Verdict |
|---|---|
| `green` | `CLEAN` only with the frontend evidence gate satisfied when applicable and the released-run gate green when `DEFER_CI=true`. Ordinary skipped checks follow GitHub semantics; held/skipped runs never satisfy deferred CI. |
| `skipped` | `CLEAN` (`ci.checks: none`) only with the frontend evidence gate satisfied when applicable; the report says no CI gate ran. |
| `red` | `BLOCKED`, naming each `fail`/`cancel` check from `ci.tsv`. No implementer pass: a red check is not a review finding, and this loop's fixes answer findings. |
| `timeout` | `BLOCKED`, naming the checks still `pending`. An empty `ci.tsv` means GitHub reported no matching checks — quote `ci.err`. `no required checks reported` is a `ci.checks` setting for the human to fix, not something to wait out. |
| `moved` | Someone pushed while the gate waited. Never report `CLEAN` for code nobody reviewed: start the next round (step 1), which counts against `--max-rounds`. |

The gate sees only checks that have registered on the head: `gh pr checks
--required` lists required checks that have *reported*, not ones GitHub still
expects. Step 3a runs after an independent review, minutes after the last push, and
GitHub registers check suites within seconds of a push. An empty list waits
instead of passing.

**4. Implement and reply.** Re-run the branch-binding block first — the head moved if the
previous round pushed — and the pre-push guard immediately before the push,
which is a different check. Forward the pinned route and any explicit
`--implementation-engine`, `--reviewer-engine` and `--any-author` options to the implementer.
The current implementation session performs the fixes; the reviewer never does.
Then: read
`../review-comments/SKILL.md` and follow it top to bottom, **skipping the section "The confirm gate
— draft, do not post"**; if it is unreadable, say so and stop. That skipped
section is the **one documented override**: it assumes an interactive run, and
this loop has none, so post directly. Every other invariant in that skill still
holds — its thread-selection rules, its fix-don't-just-reply rule, its
per-command implementer token, its `<gates.lint> && <gates.test>` gate, never
switching global `gh` identity, never resolving threads, and posting
the conversation-level summary comment **last**.
Forward `--test-slots N` into that invocation when supplied, so both
review-comments gates acquire the `local-tests` permit.

If `<gates.lint>` or `<gates.test>` fails after your fixes, you get **one**
repair attempt. Still failing → push nothing further, exit `BLOCKED`.

**5. Durable answered-findings ledger.** Keep the record of answered
findings across invocations. A review in `LOOP_STATE` alone says nothing
about whether the implementer replied.

Key each `P0`–`P2` finding on **`path` *and*
normalized title**, never the title alone, and check it **in step 3, before
responding**:

```bash
key() { tr 'A-Z' 'a-z' | tr -s '[:space:]' ' ' | sed 's/[[:punct:]]*$//;s/^ *//;s/ *$//'; }
K="${FINDING_PATH:--}|$(printf '%s' "$TITLE" | key)"      # step 3 already parses (priority, title, path)
grep -Fqx -- "$K" <(cut -f2- "$LEDGER")   # hit ⇒ already answered in an earlier round or invocation
```

**The path is load-bearing precisely because the ledger is permanent.** A
title-only key was tolerable while the comparison spanned two adjacent rounds;
across the life of a PR it is not. Reviewers reuse generic titles — "Validate
the identifier", "Handle the empty case" — so a title answered in one file would
block an unrelated finding of the same name in another, and it would block it
*before the implementer ever reads it*. Whatever the key includes, it must at
minimum separate two findings that differ only by file. A finding parsed without
a path falls back to `-`, which groups all path-less findings together; that is
the one place the collision survives, and it is the conservative direction. The
variable is not `FPATH`, because zsh sets that to its function search path, and a
path-less finding would key on that value instead of `-`.

Outside the parent-controlled exception above, a ledger hit means disagreement. Exit `BLOCKED` with both positions quoted,
and do not argue across another round. A miss means it is new; after the
implementer pass in step 4 lands, record it:

```bash
printf '%s\t%s\n' "$HEAD" "$K" >> "$LEDGER"
```

`$K` stays one tab-free field so `cut -f2-` recovers it intact — put the `|`
separator inside the key, never a second tab column.

**Append once the response has landed — which means the reply is posted, and the
push succeeded if there was one to push.** Not "once a fix is pushed": a finding
you answered in prose with no code change (a question, or pushback you engaged
with and correctly declined to code around) is still *answered*, and leaving it
out of the ledger live-locks the loop. The head has not moved, so the next
invocation reuses the same review for free; the ledger misses, so the guard does
not fire; and `review-comments` skips the thread because the bot commented last
— so the round finds nothing to do and exhausts in the identical state, forever.
Recording it means a re-raise of that same finding trips `BLOCKED`, which is
exactly right: the reviewer restating a point you answered in prose *is* the
disagreement the guard exists to catch.

The rule the ordering protects is narrower than "wait for a push": never record
a finding whose response did not go out. A reply that failed to post, or a fix
that failed its gate and was never pushed, leaves the finding genuinely
unanswered, and recording it would turn the next invocation's legitimate first
sighting into a false `BLOCKED`.

The ledger is per `(owner, repo, PR)` and never cleared by the loop. If a
`BLOCKED` disagreement is settled by hand and you want the loop to consider the
finding open again, delete its line — that is a human decision, so the loop does
not make it.

## Exit gates

Report the round count and cost. Standalone runs use the following verdicts.
For `--orchestrated`, apply the parent-controlled checkpoints above.

| Verdict | Condition | What you do |
|---|---|---|
| `CLEAN` | no findings (Round 1 also permits P3 alone), required frontend evidence was checked at the reviewed revision, and step 3a CI passed at that head (or `ci.checks: none`) | stop; merge only if `--merge` (below) |
| `BLOCKED` | guard cap, `P2_ROUND2_ARBITRATE`, repeat finding, failing gate, missing/stale/unverified required frontend evidence, red or timed-out CI at a finding-free head, or a design-pushback finding you should not decide alone | stop, summarize the disagreement, ask nothing — the human reads it later |
| `ROUNDS_EXHAUSTED` | hit the invocation limit `--max-rounds` | stop; list the still-open findings |

On `ROUNDS_EXHAUSTED` include this table for the last reviewed head. Cite
its SHA, report any unreviewed push separately and show zero only when
verified. A new head still needs independent review.

| Remaining findings | Count and evidence | Next action |
|---|---|---|
| P0/P1 · blocking | Count and links | Fix and obtain fresh independent review |
| P2 · non-blocking | Count and links | Human decides whether to accept, defer or continue |
| P3 · advisory | Count and links | Leave visible for the human |

In standalone mode design pushback ("this approach is wrong") is **always** `BLOCKED`, never
something you concede to in an unattended round. That call is the user's.

Every verdict report also carries the review-model routing for **each paid
reviewer in each round** — model, effort, fired risk trigger (if any), whether this was the
first review, the source of each slot, and whether the loop passed `--fast`
to the reviewer. For example, *"Round 1 used gpt-6.3-astra / xhigh from
stack.yml because bin/install matched on the first review. Round 2 used
gpt-6.2-sol / high from followup_slug and effort in stack.yml.
The loop enabled Fast mode in both rounds."*
Without it the escalation is invisible and the next reader cannot tell a cheap
round from an expensive one.

Every verdict report also carries the implementation/reviewer engines and accounts,
provenance source, final reviewed SHA and each submitted review URL/ID, plus the `--any-author` exception if it was used,
and — when `review_gate.skill_path` is null — the one-line statement that rounds
ran without a project review gate.

For `ACCEPTED_WITH_FOLLOWUPS`, include the parent's finding dispositions and
verified follow-up links. Every run that reached step 3a also reports `ci.checks`,
the minutes waited, and each check's bucket at `$HEAD`. With `ci.checks: none`
state explicitly that the result covers review and required frontend evidence
without a CI verdict.

When `DEFER_CI=true`, every verdict also states the hold or release status
and names its durable state path. A release result includes verified run IDs/URLs
and executed job names. A stop before release leaves the label in place. Resume
standalone runs with `/pr-loop <PR#> --defer-ci`. Orchestrated runs return to
the parent and preserve `--orchestrated <journal-path>`.

## Resuming after `ROUNDS_EXHAUSTED`

A standalone rerun continues from the current head. Step 1 checks the cap
before incrementing `N`, so the previous round has already answered its
findings, recorded replies in the ledger and pushed any warranted fix.
The usual exhausted state is **a new head that has never been reviewed**.
A rerun checks the per-PR limits before reviewing that head.

- **The head-SHA marker (step 1) skips the reviewer call only when the head has not
  moved *and* preflight passes.** That second condition rules out most of the
  exits you would expect to qualify. The binding block runs before step 1 and
  asserts `HEAD == headRefOid` and a clean tracked worktree, so: a `BLOCKED` on
  a failed `<gates.lint>`/`<gates.test>` gate left the implementer's edits
  **uncommitted** and fails the cleanliness assertion; a `BLOCKED` on a moved
  remote left a local commit ahead of `headRefOid` and fails the head assertion.
  Neither reaches the marker check at all — the rerun stops in preflight until a
  human reconciles the tree, which is the intended behaviour, not a free reread.

  What actually gets the free reread is an exit that leaves the tree **clean at
  the reviewed head**: a run killed between step 2 and step 4, the `BLOCKED`s
  raised in step 3 before any edit — repeat finding, and design pushback — and a
  CI `BLOCKED` from step 3a. Repeat finding and design pushback re-block
  immediately on the ledger. A CI `BLOCKED` is the useful one: rerun once the
  checks are green and required frontend evidence is verified; step 3a can then
  report `CLEAN` without paying for another independent review. A frontend-evidence
  `BLOCKED` can likewise reuse the same-head review after the evidence gap is closed.
- Only `N` resets. Keep `LOOP_STATE` and `LEDGER` across all invocations.
  Repeating `--max-rounds 1` cannot reset the total round count, file
  histories, production baseline or prior responses. Never delete guard
  state to resume a blocked PR.

## Merging — only with `--merge`

Merge only when **all** hold, checked in this order:

```bash
GH_TOKEN="$MAINTAINER_TOKEN" gh pr checks "$PR"                                  # every required check green
GH_TOKEN="$MAINTAINER_TOKEN" gh pr view "$PR" --json mergeable --jq .mergeable   # MERGEABLE, not CONFLICTING
```

plus verdict `CLEAN`, plus no unresolved thread carrying a `P0`–`P2` finding.
Merge as `$MAINTAINER` (`identities.maintainer`), never as the reviewer or implementer:

```bash
GH_TOKEN="$MAINTAINER_TOKEN" gh pr merge "$PR" --squash --delete-branch
```

If any condition fails, do not merge and say which one blocked it. Without
`--merge`, stop at `CLEAN` and leave the merge to the human — that is the
default.

## Running it unattended

The loop is synchronous and self-terminating; it does not need an outer polling
loop. The orchestrating parent monitors its own batch independently. In standalone mode use one only to *poll for new human comments* on an already-clean PR, and
give it a long interval (20 min+) — a short one burns tokens re-reading an
unchanged PR.

## Safety invariants

Every invariant here is **prompt-level**: no hook blocks a violating `git`,
`gh`, or reviewer CLI call — the procedure asserts, and the guards check before each
outward step. Treat them as hard rules anyway.

1. **The reviewer never edits code; the implementer never reviews its own work.**
   Keep the two roles in their own skills and their own processes.
2. **One paid reviewer round per account + engine + head, checked against submitted evidence.**
3. **Bounded rounds and repeat detection.** Check the per-invocation
   limit, then run `bin/loop-guard` for durable per-PR limits. Check the
   separate answered-findings ledger before responding.
4. **Global `gh` identity is never switched.** Every GitHub API call receives
   the intended role's verified token through `GH_TOKEN`.
5. **No merge without `--merge` and green checks.** A reviewer posting
   `No findings.` or green CI is not merge authorization; the human's explicit --merge is.
6. **Every fix lands on the PR's own branch**, verified by the binding block
   before each implementer pass and by the pre-push guard before each push — never
   on whatever happened to be checked out. Both guards assert the **branch
   name**, because ancestry alone cannot tell two branches apart when one
   descends from the other.
7. **A fix never pushes without the files it needs, and never with files it
   should not have.** The pre-push guard diffs untracked paths against the
   loop-start baseline **both ways** (`comm -3`, wrapped in `test -z`): a new
   regression test left unstaged blocks the push, and so does a baseline file
   that disappeared into the commit. The implementer stages explicitly with
   `git add <path>` — never `git add -A` in a tree carrying hundreds of
   untracked paths.
8. **Authorship is checked in preflight**, not inherited from the reviewer
   skill, whose explicit-number exception this loop would otherwise trip on
   every run. PRs are opened under `identities.maintainer` and qualify through
   the shared resolver's complete commit evidence and bounded legacy fallback, never through the loop's
   impression of the PR.
9. **All three identities are required.** No maintainer, reviewer, or implementer
   identity configured → refuse. An unattended loop does not silently reassign
   replies to the maintainer's account.
10. **`CLEAN` requires review, configured CI and applicable frontend evidence.** `No findings.` at a head whose
    `ci.checks` are red, still pending after `--ci-wait`, or unreported is
    `BLOCKED`, never `CLEAN`. `ci.checks: none` is the one exception, and the
    report states it. Missing or stale required frontend evidence still blocks CLEAN.

## What this skill is NOT for

- Reviewing a PR a human authored. Preflight enforces this; `--any-author` is
  the deliberate, reported exception.
- Deciding contested design questions. Those exit `BLOCKED` on purpose.
- Approving PRs. The reviewer never submits `APPROVE`; neither do you.
