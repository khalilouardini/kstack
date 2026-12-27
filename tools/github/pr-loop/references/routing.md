# Shared engine, authorship, and evidence contract

Read this in pr-loop, review-claude-pr, and review-comments after selecting an
exact PR. Resolve scripts relative to this physical kstack checkout, following
installed symlinks or generated pointers; never edit adapters or install from an
unmerged branch. The historical skill name review-claude-pr is retained.

## Resolve once, verify again at each head

`identities.reviewer` and `identities.implementer`, after the host-local check
with `bin/resolve-identities` (CONVENTIONS.md §2), name the default accounts.
`review_engines.reviewer` / `review_engines.implementer` map them to engines,
respectively `codex` / `claude` when missing or null. Choose two distinct
engines from `codex`, `claude` and `antigravity`. Require distinct accounts
and a separate maintainer. Never guess engines from login
spelling, branch names, PR prose, push actors, or which host invoked the skill.

Standalone/controller bootstrap reads use the verified maintainer token. A
child reviewer with a parent-pinned route uses its supplied verified reviewer
token for bootstrap and re-resolution. Set BOOTSTRAP_TOKEN to that token in a
child, or to MAINTAINER_TOKEN standalone; the child never obtains a maintainer
credential. Then use the resolved role
for subsequent credentials. Never switch global gh auth. For an exact PR:

```bash
GH_TOKEN="$BOOTSTRAP_TOKEN" gh api "repos/$OWNER_REPO/pulls/$PR" > "$SCRATCH/pr.json"
GH_TOKEN="$BOOTSTRAP_TOKEN" gh api --paginate --slurp \
  "repos/$OWNER_REPO/pulls/$PR/commits" > "$SCRATCH/commits.json"
python3 "$STACK_ROOT/tools/github/pr-loop/bin/resolve-route" \
  --maintainer "$MAINTAINER" --reviewer "$DEFAULT_REVIEWER" \
  --implementer "$DEFAULT_IMPLEMENTER" \
  --default-reviewer-engine "$DEFAULT_REVIEWER_ENGINE" \
  --implementer-engine "$DEFAULT_IMPLEMENTER_ENGINE" \
  --pr-json "$SCRATCH/pr.json" --commits-json "$SCRATCH/commits.json" \
  "${AUTHOR_ARGS[@]}" > "$SCRATCH/route.json"

# Read resolved fields as data; never source or eval route.json.
route_field() {
  python3 -c 'import json,sys; value=json.load(open(sys.argv[1]))[sys.argv[2]]; assert isinstance(value,str); print(value)' \
    "$SCRATCH/route.json" "$1"
}
REVIEWER=$(route_field reviewer)
IMPLEMENTER=$(route_field implementer)
REVIEWER_ENGINE=$(route_field reviewer_engine)
IMPLEMENTER_ENGINE=$(route_field implementer_engine)
```

`AUTHOR_ARGS` contains only this invocation's explicit `--implementation-engine`,
`--reviewer-engine` and `--any-author`, if present. Both engine options take
`codex|claude|antigravity`. Keep the two account mappings above separate
from these per-invocation choices. Parse JSON,
never source/eval it. Any failed read or resolver error is BLOCKED, not a default
route. The commit count must match REST PR metadata and contain its exact head.

For older callers of `bin/resolve-route`, the paired Claude/Codex flags
`--reviewer-engine X --implementer-engine Y` still map accounts when
`--default-reviewer-engine` is absent. Pass the default mapping explicitly
when combining account flags with a per-invocation reviewer override.

Evidence, in order:

1. Complete PR commits: configured account authors map through review_engines;
   whole-line `Co-Authored-By: Codex … <email>` attribution also identifies the
   engine. Accept Claude, Gemini and Antigravity in the same format. Gemini
   and Antigravity both identify `antigravity`. The exact historical `claude` author
   login remains supported. A prose mention or similarly spelled bot does not.
2. Only with no commit signals: a configured bot PR opener supplies legacy
   evidence. The maintainer opener never identifies an engine. Commit evidence
   wins over a differently attributed opener, who may only have published it.
3. One evidenced engine selects the route automatically. Mixed engine commits
   require an explicit `--implementation-engine` selecting an evidenced engine.
   This names the session responsible for fixes; it does not relabel other
   commits. An explicit engine contradicting the sole evidence blocks.
4. No evidence requires both explicit engine selection and `--any-author`.
   Engine selection alone is not authorship authorization, and `--any-author`
   alone cannot guess an engine. For a standalone reviewer, an explicit user
   request to review the exact PR despite its author can supply the authorship
   exception; it still needs engine selection. Record the exception.

If the implementation matches the configured reviewer engine, swap accounts
and have the configured implementer engine review. Otherwise retain the
accounts and configured reviewer, including for an implementation outside
the configured pair. With the default mapping this gives the following routes.

| Implementation | Fixes and replies | Reviewer | Posts findings |
|---|---|---|---|
| Claude | identities.implementer | Codex | identities.reviewer |
| Antigravity | identities.implementer | Codex | identities.reviewer |
| Codex | identities.reviewer | Claude | identities.implementer |

`--reviewer-engine` overrides just the reviewer engine after attribution.
For example, with `--default-reviewer-engine codex --implementer-engine claude`
from project configuration, append `--implementation-engine codex --reviewer-engine antigravity`
to keep the swapped accounts while launching `agy`. To use Antigravity
instead of Claude for that account by default, set
`review_engines.implementer: antigravity`. Selecting the implementation
engine as reviewer blocks. Never change accounts or replace an explicit pin.

Use the returned reviewer/implementer accounts and engines for every credential,
filter, label, reply and delivery check. Never reload the configured default
roles after resolution. Pin the result for each head; pass its `resolution`
options to child skills, recompute from fresh complete evidence, and compare.
A changed route before any write blocks. The next guarded implementation head
gets a new route artifact; preserve the same explicit engine selection.

Authorship is accident prevention, not cryptographic attestation: trailers can
be forged. Git commit author, model doing the work, and account publishing a PR
or review are different facts. Do not change global git author configuration.
Implementation commits should carry truthful Codex, Claude or Antigravity attribution so future
maintainer-opened PRs retain machine-readable provenance.

Standalone review-comments retains its existing null-role fallbacks: null
implementer uses the maintainer, null reviewer uses the configured implementer,
without reversal or engine inference. Report that automatic routing is unavailable.
Those fallbacks are forbidden in the full loop. Standalone review with missing
roles blocks and names the missing key; an author exception does not invent accounts.

## First review and availability

`/pr-loop 123` tries both independent engines automatically on the first
unreviewed head. One verified submission is sufficient. For Claude work
the default order is Codex (Astra), then Antigravity (Neon). If only Neon
is ready, it can review alone. No Antigravity installation is required.
Later heads use one available engine in the same preference order.

The runner reads every page of submitted reviews and comments first.
A valid submission from either independent engine at the current head
is reusable without probing either CLI. Always include both existing
proofs when present. A verified review on another head limits new
launches to one, including after an invocation restart.

- `--single-reviewer` limits launches to one available independent engine.
- `--reviewer-engine` alone pins one required engine for every round.
- `--also-review-with` explicitly requires the named companion and primary
  on the first reviewed head. It can complete a missing submission on retry.
  Never pass this flag just because an engine is installed.

In automatic mode a missing, incompatible or signed-out CLI, or an expired
permit wait before launch, leaves the other engine eligible. Include the
engine and reason from `unavailable_reviewers` in the report. If neither
can run or be reused, stop. Any failed launch, denial of required tools,
unverified submission, changed checkout or head movement still blocks.
An explicit engine requirement cannot be skipped.

The two engines run sequentially under the same verified reviewer login.
Recompute a companion or sole alternate's route with `--reviewer-engine`
set to its actual engine. Preserve the primary route and original account
mappings for the controller. Each engine uses its own model, process, scratch, permit, private
report and GitHub review ID. Both must differ from the implementation engine.
For a pair, `reviews` holds both proofs and `review_id` identifies the primary
for the parent journal. The combined `findings` keeps the highest severity per
path and normalized title. Treat both proofs as one round, preserve both
links and answer each outstanding thread. The pair is `reused` only if both
proofs were reused.

## One implementation controller

The host running pr-loop must be the resolved implementation engine. The
controller detects Codex from `CODEX_SESSION_ID` or `CODEX_THREAD_ID`,
Claude Code from `CLAUDE_CODE_CHILD_SESSION=1` and Antigravity from
`ANTIGRAVITY_CONVERSATION_ID` in the shell launched by that host. Missing or
simultaneous host markers block. The implementation session keeps all fixes
and launches a different engine only for review. Run `bin/require-controller-host`
against the pinned route before ledger creation, and recheck inside
`bin/run-review` before any GitHub or model call. **Do not automatically
delegate the whole loop.** The user can invoke it in the correct existing
session. Child reviewers may not invoke pr-loop or review-comments. This bounds
handoffs to zero and prevents recursive controllers. Environment markers guard
accidental host confusion; they are not cryptographic identity proof.
Before probing or launching the reviewer, the runner removes the controller's
session markers from the child environment so the reviewer CLI can establish
its own identity. Controller preflight still checks the original environment.
The standalone reviewer requires the actual host to equal reviewer_engine;
review-comments requires implementer_engine before edits/replies.

## Model and launch contract

Codex resolves [`review_model`](../../../../CONVENTIONS.md#2-per-project-configuration--agentsstackyml)
before each paid round. Only the first review can trigger risk escalation.
Follow-ups use `followup_slug` and the ordinary effort.
The loop enables Fast mode for Codex by default and accepts `--no-fast` to use
the host's configured service tier.
Claude uses `claude_review_model.slug` and `.effort`, defaulting to `sonnet` and
`high`. Antigravity uses `antigravity_review_model.slug` and `.effort`,
defaulting to `gemini-4-neon-high` and `high`. Announce defaults and sources.
The display name `Gemini 4 Neon (High)` maps to that slug. For other models
use a supported alias from `agy models`. Explicit `--model` and `--effort`
override the selected engine only. Keep Codex escalation, service tier,
reasoning flags and `--fast` exclusive to Codex. Report aliases as requested
without claiming an immutable revision.

Use `tools/github/pr-loop/bin/run-review` for a loop's review/reuse step:

```bash
python3 "$STACK_ROOT/tools/github/pr-loop/bin/run-review" \
  --repo-root "$REPO_ROOT" --owner-repo "$OWNER_REPO" --pr "$PR" --head "$HEAD" \
  --route "$SCRATCH/route.json" \
  --skill "$REVIEW_SKILL" --model "$MODEL" --effort "$EFFORT" \
  --watch-loop "$WATCH_RUN" "$$" "$N" "$MAX_ROUNDS" "$DEFER_CI" \
  "${ROUND_ARGS[@]}" --report-dir "$SCRATCH/round-$N" "${REVIEW_ARGS[@]}" "${REVIEWER_ARGS[@]}" \
  > "$SCRATCH/round-$N.json"
```

REVIEW_SKILL is the readable canonical absolute review-claude-pr/SKILL.md path,
not a generated pointer. `REVIEW_ARGS` contains `--fast` for Codex unless the
invocation includes `--no-fast`. `REVIEWER_ARGS` supplies the other engine’s
`--also-model` and `--also-effort` and, for Codex with Fast mode, `--also-fast`.
These settings never require a pair. Only an explicit `--also-review-with`
does so. The loop passes `--single-reviewer` on subsequent rounds.
`ROUND_ARGS` supplies `--review-round` across invocations and, from Round 2,
`--prev-reviewed-head` for the incremental review prompt. The helper checks
the previous SHA's format and that it differs from the current head. The
controller verifies its provenance in step 1.
Use a new report directory outside the consuming repository. Check exit status
and parse JSON: FINDINGS or REVIEW_CLEAR is review evidence, **never CLEAN**.
A nonzero status, invalid JSON or missing result blocks. Keep reports private;
never print tokens, raw child logs or credential-bearing environments.

The helper verifies live route/head, per-command reviewer identity, complete
review and inline-comment pagination, required CLI flags, exit status and final
GitHub evidence. Claude runs with its normal `auto` permission classifier and
no interactive responder; any denied tool call blocks the round. It closes stdin
and passes prompts as argv, never shell code.
It captures Claude and Antigravity JSON and Codex's output-last-message report,
checks Claude's success envelope/permission denials and Antigravity's
terminal status, then requires the same structured report
(REVIEW_SUBMITTED, review_id, head) from each engine. It checks repository
status/HEAD afterward. A prose “done” is not a report.
The reviewer no-write boundary is still prompt-level: the status check detects
changes after the fact, not sandbox isolation or all possible side effects.

The runner owns the reviewer's scratch directory. It creates one per round under
`$TMPDIR` (blocking if that lies inside the repository), names it in the prompt and
in `$REVIEW_SCRATCH`, and tells the reviewer to keep every temporary file there and
delete nothing: a host can refuse a delete command, and Codex has rejected `rm -rf`
together with the whole shell call that held it. The runner removes the directory
after a verified review and keeps a non-empty one after a BLOCKED round. The
reviewer's stdout and stderr go, with the reviewer token redacted, to
`reviewer.stdout.txt` and `reviewer.stderr.txt` in the report directory, never to
the runner's output. A failed diagnostic write is reported on stderr and leaves
review verification running.

A BLOCKED report can carry three pointers besides `reason`, all non-secret:

- `reviewer_session`: the reviewer CLI's own session (`engine`, `id`, and `log`, the
  session log path when found: Codex's `sessions/…/rollout-*-<id>.jsonl` under
  `$CODEX_HOME`, Claude's `projects/*/<id>.jsonl` under `$CLAUDE_CONFIG_DIR`).
  Antigravity supplies a `conversation_id` when available, with no inferred log path. It
  outlives the report directory, which the controller's exit trap removes.
- `reviewer_scratch`: the kept scratch directory.
- `submitted_review`: a review the reviewer posted before the round failed (a refused
  later command, a crash, a timeout, a BLOCKED report), verified at this head by the
  same evidence rules as reuse. The round stays BLOCKED; a later run-review at this
  head reuses that review without a paid launch.

For GPT-6.3 Astra with ChatGPT sign-in, OpenAI
[recommends Codex CLI 0.177.1 or later](https://help.openai.com/en/articles/20001275-agentic-tools-in-chatgpt).
The CLI flags were tested with Claude Code 2.1.290 and codex-cli 0.160.1. Claude
uses `--print --output-format json --permission-prompts none --model ... --effort
...`, after `claude auth status` reports loggedIn. Exact-head reuse does not need a
model login or installed model CLI, only verified GitHub evidence. The runner checks `codex login status` before
a new Codex review. Codex uses `exec -C ... -o ...
-m ... -c model_reasoning_effort=...`, with the existing optional fast settings.

For Antigravity the runner checks `agy --help`, `agy --version` and
[`agy login --status`](https://antigravity.google/docs/cli/reference/).
The help check reads both output streams because `agy` 1.6.4 prints usage to stderr.
It runs `agy --output-format json --model "$MODEL" --effort "$EFFORT" -p "$PROMPT"`
with the prompt immediately after `-p` and stdin closed. A successful
[headless result](https://antigravity.google/docs/cli/headless/) requires
exit 0, `status: SUCCESS` and the review JSON inside `response`. Headless
permission denials can leave the CLI exit code at zero. An empty `response`
with `denied_actions` blocks the round with a permission diagnostic. Required operations
remain mandatory under the prompt-level contract and the runner independently
checks the posted GitHub review. A missing submission after launch blocks.

Each CLI uses its own configured permissions; the controller's successful shell
calls do not prove the child has the same access. No sandbox bypass, auto-approval
permission mode or account switch is selected. A denied required operation
means BLOCKED. Establish permissions through the normal host flow before retrying.
A denied optional runtime probe (any other check: a browser, a GUI app, Computer Use,
`ps`) is named in the review instead and does not block it (review-claude-pr §2);
the runner still blocks a Claude round whose JSON envelope records any denial.
Unsupported models are caught by the CLI's checked exit, not silently substituted.
Because stdin is closed and permission prompts have no interactive host, required
GitHub reads/posting and proof commands must already be permitted by the host.
A denial is a rollout blocker: approve the concrete operation through the normal
Claude permission flow before retrying. Never add a broad allowlist or bypass
permissions to turn a blocked run green. Do not add `.git` to Codex's `writable_roots`
or offer that as a fix: sandboxed code could then write `.git/hooks`, which Git runs
outside the sandbox.

### Permission diagnosis and resuming

Do not invent a trust-file gate. An absent exact-path `projects.<path>.trust_level`
entry, an unchanged config modification time, or unset `CODEX_HOME` is not evidence
of the effective sandbox or network policy. Project trust can affect configuration
loading and defaults; it is not a capability check or a guarantee of network
access. Do not require a redundant worktree entry or edit the user's trust/config.

1. Run the helper's exact-head reuse check before any reviewer permission/model
   probe. A verified submitted review needs no reviewer launch or trust entry.
2. For a new review, the child first checks its supplied GitHub identity, reads the
   exact PR head, and writes a small file in its assigned scratch directory. These
   initial access checks precede diff analysis or tests, so a denied required
   operation stops the round promptly. Successful controller checks cannot replace
   these child checks, and reads do not prove review submission will be permitted.
3. On a required denial, retain the actual operation and sanitized error from the
   current reviewer's report, saved streams or session log. Report that evidence
   and its path; do not claim a specific sandbox/network setting from a missing
   trust entry. A prior denial describes that attempt, not every future launch.
4. When the user says permissions are fixed and requests a rerun, recheck current
   head/reuse and attempt the normal helper once. Do not require the config file's
   timestamp or a particular trust entry to change first. If the required operation
   is denied again, stop with the new evidence; no automatic retry or permission
   workaround. Never spend a full diff review before the initial access checks.

## Submitted evidence and reuse

Reviewer labels derive from actual engines (Codex, Claude or Antigravity).
Reviews contain `**Review performed by <Label>.**` and the exact marker
`<!-- <engine>-review head:<full-sha> -->` using the lower-case engine.
For Antigravity require `**Review performed by Antigravity.**` and
`<!-- antigravity-review head:<full-sha> -->`.
Submit with `commit_id` explicitly set to the reviewed head. Re-read the head
immediately before posting and afterward; drift never certifies the new head.

Only submitted COMMENTED or CHANGES_REQUESTED reviews by the resolved account,
with one matching engine marker, one attribution and the same commit_id, count.
Ambiguous attribution blocks reuse and never contributes to the prior count. PENDING,
DISMISSED, APPROVED, other accounts/engines, stale heads and conversation comments
do not. Paginate every connection. Choose the latest qualifying review and read
its inline findings too. A marker alone, missing verdict, malformed findings,
contradictory "No findings.", failed CLI or absent review blocks; it is not clean.
The runner preserves GitHub's `submitted_at` in both fresh and reused reports.
Use the canonical numbered finding format in review-claude-pr. Inline findings
start with `[P0]`–`[P3]` and a title; do not omit them from the summary.

Reuse remains account + engine + exact SHA scoped. The helper never reports
CLEAN; pr-loop still applies its durable finding ledger, bounded rounds,
implementation and push guards, current CI policy, and final
head recheck even for ci.checks:none. Those controller steps remain prompt-level.
Report route/provenance, actual reviewer engine and posting account separately,
requested model/effort, review URL/ID/head, reuse and CLI status, and CI evidence.

When the controller carries `--review-slots N`, pass it to every `run-review`
invocation. The permit covers only the paid CLI process; its post-wait exact-head
and reuse checks prevent a queued call from blindly repeating a finished review.
The loop keeps its same controller and round ledger while other tickets use the
permit during its fix or CI phases. Do not wrap the entire pr-loop in this permit.
