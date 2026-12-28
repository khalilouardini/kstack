<img src="docs/gojo.svg" alt="Pixel-art Gojo" width="130" align="right">

# kstack

A shared harness for Claude Code, Codex and Antigravity with 29 installable skills and
four role contracts. Configure each project once, then use
[`/stack`](router/stack/SKILL.md) to choose a workflow. The
[visual guide](docs/skill-map.md) maps the skills and their prerequisites;
the [interactive map](docs/skill-map.html) adds search and tier filters.

## Install and configure

```bash
git clone https://github.com/khalilouardini/kstack.git ~/projects/kstack
cd ~/projects/kstack
bin/kstack-sync install --share-instructions
~/.kstack/bin/kstack-sync enable
~/.kstack/bin/kstack-sync status
```

On macOS this installs GitHub main under `~/.kstack/current` and checks for
updates at login and every five minutes. For an existing manual installation,
follow the [migration steps](hosts/HOSTS.md#migration-and-maintenance)
before using `--adopt`. The optional
`--share-instructions` flag combines and backs up existing personal instructions.
Edit `~/.kstack/AGENTS.md` once for all three hosts. Review the
[managed installation guide](hosts/HOSTS.md#managed-installation-on-macos)
for the trust boundary, recovery steps and manual alternative.

Then per project: copy [`project-template/stack.yml`](project-template/stack.yml)
to `<repo>/.agents/stack.yml` and fill in what applies. See
[`project-template/ONBOARDING.md`](project-template/ONBOARDING.md).

Read [host support](hosts/HOSTS.md) before relying on an enforcement claim.
Only Claude Code registers hooks from skill frontmatter. Antigravity needs
an active [hook registration](hosts/HOSTS.md#hooks). Manual installations can
opt in with `bin/install --host antigravity --with-hooks`. Managed installations
already share skills with Antigravity and leave hook settings alone.
For a minimal setup, configure
`gates.lint` and `gates.test`; add scope, tracker rules, identities, and
`ci.checks` as the chosen workflow requires. Run `python3 bin/check-stack`
in this repository to verify the stack and its documentation.

## The idea

Two things stay separate on purpose.

**General skills live here.** They read the consuming repo's `.agents/stack.yml`
for anything project-specific — which document defines scope, which command is
the lint gate, which GitHub account posts review replies. A skill never
hardcodes a project. Required gates and identities refuse when missing;
the review loop announces its model and round limit. Read-only
triage reports missing interpretation inputs as UNKNOWN. See
[the missing-key policy](CONVENTIONS.md#2-per-project-configuration--agentsstackyml).

**Domain skills stay in their own repo.** Eval harnesses, data-pipeline loops,
product-specific review gates. The rule of thumb: *a skill that names your
product's nouns stays home.* Project skills also shadow stack skills of the same
name under the stack's routing policy. Codex can list both versions; choose
the project contract explicitly when names collide.

## Catalog

Skills are grouped by where they sit in the work, and a skill lives in the least
capable tier that can run it. `core/` needs nothing but git and the filesystem;
`roles/` needs a scope document; `tools/github/` needs `gh`; `tools/linear/`
needs a Linear workspace.

### Decide — before code exists

| Skill | Does | Refuses |
|---|---|---|
| [`/spec`](roles/spec/SKILL.md) | Product gate: the scope role runs first and alone; only an in-scope verdict fans out to tech-lead + designer, then qa | Spending four agents on an idea that fails the first gate |
| [`/triage`](roles/triage/SKILL.md) | PR intent, merge/CI and review/thread evidence against scope; optional project/label filters; branches/worktrees on request | Reviewing, posting, merging, closing or tracker writes |
| [`/next`](tools/linear/next/SKILL.md) | Reads Linear directly and checks scope, native blockers, active work and file overlaps | Inventing a ticket; any write |
| [`/linear-feature-intake`](tools/linear/linear-feature-intake/SKILL.md) | Turns a scope verdict into the right tracker records | Forming a verdict of its own |
| [`/linear-roadmap-create`](tools/linear/linear-roadmap-create/SKILL.md) | Creates complete Linear roadmaps with evals for every ticket, aligned MVP scope/ADRs, duplicate search and verified writes | Inventing scope approval, starting implementation or Linear writes with `--dry-run` |

`/triage` defaults to PRs only. Use
`/triage prs --project "Release Amber" --project "<project-ID>" --label release`
for a verified Linear project union intersected with the GitHub label. Without
`--project`, it needs GitHub only; unavailable requested project mapping fails
closed. It writes a collision-safe proposal with an overview, per-PR intent,
current-head CI/review evidence, linked unresolved threads and complete merge
lanes. Reports default to `${KSTACK_STATE:-$HOME/.kstack}/projects/<project>/triage/`.
Set `triage_output_dir` to a directory such as `docs/triage` to keep them in
the project. [Offline fixtures](roles/triage/tests/README.md) check frozen evidence
interpretation; the live procedure and read-only boundary remain prompt-level.

For a whole new tracker roadmap, use
`/linear-roadmap-create <brief|spec|plan> [--team <team>] [--dry-run]`.
It creates or reuses projects, milestones, tickets, dependencies and a project
roadmap document. Every ticket, including documentation, decisions and release
gates, needs a reproducible eval contract with meaningful pass criteria and
retained evidence. Frontend tickets also plan a final localhost demo and/or
screenshots for the reviewer. The [shared frontend evidence contract](docs/frontend-review-evidence.md)
preserves that requirement through ticket creation, dispatch,
implementation, PR/review handoff and completion audits. The bundled checker
rejects missing frontend review contracts and incomplete eval fields; semantic
quality and scope authority remain explicit reviews. The creator reconciles
necessary MVP scope and ADR changes, checks duplicates and verifies saved records.
`--dry-run` prepares the complete proposal without Linear writes. Creating the
roadmap grants no implementation or release authorization.

For an individual feature, use `/spec` → `/linear-feature-intake`. For
existing approved issues, start with `/next`.

The four **role contracts** are dispatched as subagents, not invoked as slash
commands: [`product-manager`](roles/product-manager.md) (one verdict, cited,
defaults to OUT), [`tech-lead`](roles/tech-lead.md) (reuse-vs-build delta,
half-day estimate, refuses to estimate what it cannot name),
[`designer`](roles/designer.md) (surface contract from existing components),
[`qa`](roles/qa.md) (acceptance criteria that are runnable checks).

### Build

| Skill | Does | Enforcement |
|---|---|---|
| [`/orchestrate`](tools/linear/orchestrate/SKILL.md) | Optionally coordinates 2–3 named `/next` tickets in the Claude Desktop parent through plan checks, review and verified merges in triage order | Prompt-level, requires explicit batch and merge authorization |
| [`/dispatch-implementation`](tools/linear/dispatch-implementation/SKILL.md) | Starts one approved issue in an isolated worktree and automatically moves it to the contract's started status after the worktree exists | Linear write + mandatory read-back; prompt-level outside the skill |
| [`/overnight`](core/overnight/SKILL.md) | Run a scoped prototype locally, one feature and audit at a time. Review the experimental branch and report before landing. | Git and process checks + prompt |
| [`/investigate`](core/investigate/SKILL.md) | Root-cause debugging: no fix before the cause is found; three failed attempts stops the run; every fix ships a fail-then-pass test | prompt + optional scope lock |
| [`/unit-test-audit`](core/unit-test-audit/SKILL.md) | Reports redundant, brittle, flaky or slow unit tests. Use `--fix` to repair tests and fixtures while preserving coverage. | prompt-level |
| [`/careful`](core/careful/SKILL.md) | Pre-checks every shell command. Recursive deletes rooted at `/` or `$HOME` and force-pushes to the default branch are denied; the rest asks | **hook** (Claude Code, opt-in Antigravity), otherwise prompt-level |
| [`/freeze`](core/freeze/SKILL.md) · [`/unfreeze`](core/unfreeze/SKILL.md) | Restricts Edit/Write to one directory; shell writes remain possible | **hook** (Claude Code, opt-in Antigravity), otherwise prompt-level |
| [`/explain-diff-html`](core/explain-diff-html/SKILL.md) | Self-contained interactive page teaching a change, validator-gated | bundled validator |
| [`/summarize-change`](core/summarize-change/SKILL.md) | Intent paragraph, a few main-change and eval bullets, then a PR-details appendix. `--tight` keeps the same structure, shorter. | prompt-level |

### Review

| Skill | What it does |
|---|---|
| [`/show-me N`](tools/github/show-me/SKILL.md) | Opens a sign-in-free localhost preview at the PR head and points out the frontend change |
| [`/review-claude-pr`](tools/github/review-claude-pr/SKILL.md) | Produces the review — P0–P3 findings as a comment review, marked with the head SHA |
| [`/review-comments`](tools/github/review-comments/SKILL.md) | Answers existing comments — fixes the code, replies as the implementer, summary comment last |
| [`/triage-watch`](tools/github/triage-watch/SKILL.md) | Read-only local PR table and merge plan by Linear project and GitHub label, with review rounds and deferred CI |
| [`/pr-loop`](tools/github/pr-loop/SKILL.md) | Checks for repeated findings and limits reviews per invocation and per PR |

**The first review tries two engines. One is enough.** Run `/pr-loop 123`
without flags. For Claude work, Codex (Astra) and Antigravity (Neon) both
review when available. If either CLI is missing or signed out, the other
reviews alone. Two reviews count as one round. Follow-ups use one reviewer.

The implementation session keeps fixes. Use `--single-reviewer` to limit
launches to one or [pin a reviewer](tools/github/pr-loop/references/routing.md)
with `--reviewer-engine`. An explicit `--also-review-with antigravity` requires
both reviews on the first head.

Batch merges use the verified maintainer account. The loop requires configured
CI checks to pass at the reviewed head before reporting `CLEAN`. `ci.checks: none`
is an explicit exception for repositories without CI and is stated in the
report. Its optional `--merge` path requires explicit authorization and its
additional merge gates. `/land` always stops at the PR.

`/pr-loop <PR#>` defaults to two rounds per invocation (`--max-rounds`)
and three distinct reviewed heads across invocations (`review_loop` in
[project configuration](CONVENTIONS.md#2-per-project-configuration--agentsstackyml)).
From Round 2, standalone P2/P3-only reports stop for arbitration.
Reviewers raise paperwork and tracker
observations once under Questions. They can block on these issues only for
a concrete defect in a changed governance script, validator or contract schema.

The loop uses Fast mode for Codex reviewers. With `ci.defer` configured,
it holds the selected GitHub Actions jobs during review rounds and releases them
on the final reviewed commit. `CLEAN` requires the release-triggered jobs to
execute successfully and the ordinary CI and frontend gates to pass. Use
`--no-fast` or `--no-defer-ci` to opt out. See
[deferred CI setup and recovery](tools/github/pr-loop/references/deferred-ci.md).

A second person can use their own accounts with a host-local `identities.yml`;
see [the identity configuration](CONVENTIONS.md#2-per-project-configuration--agentsstackyml).

### Land and operate

| Skill | Does |
|---|---|
| [`/land`](core/land/SKILL.md) | Branch → gates green → atomic commits → PR. Carries the concurrent-session guards. **Stops at the PR** |
| [`/update-stack`](core/update-stack/SKILL.md) | Checks or repairs the shared installation on demand |
| [`/health`](core/health/SKILL.md) | Runs the project's own gates, scores them, reports the trend |
| [`/delivery-retro`](tools/github/delivery-retro/SKILL.md) | Was this period fruitful vs the previous equal period — refuses activity metrics |
| [`/weekly-report`](tools/linear/weekly-report/SKILL.md) | Weekly GitHub and Linear contributions with optional `--user` filtering, project and eval progress, and gaps against the Notion plan |
| [`/session-titles`](tools/github/session-titles/SKILL.md) | Retitles open agent sessions with their issue key and PR |
| [`/pr-label-sweep`](tools/github/pr-label-sweep/SKILL.md) | Adds milestone, area and client labels to open PRs from configured rules; add-only |
| [`/linear-steward`](tools/linear/linear-steward/SKILL.md) | Tracker structural health; mutates only on explicit apply |
| [`/linear-release-audit`](tools/linear/linear-release-audit/SKILL.md) | Audits a release against its gates; read-only by default, with explicit `--apply` for tracker updates |

## Choose a workflow

Use `/next` for a recommendation and `/dispatch-implementation` to start a
ticket. Review the plan before building, then use `/land` to open a PR and
`/pr-loop` for independent review.

Set [dispatch](tools/linear/next/references/dispatch.md) in `.agents/stack.yml`
to choose the implementation executor, model and effort for `/next`. Override
any setting for one invocation with `--executor`, `--model` or `--effort`.
Review model and effort have separate settings.

For an explicitly authorized batch of two or three tickets, the Claude Desktop
parent can run `/orchestrate`. It checks each plan and supervises each child's
`/land` and `/pr-loop --orchestrated`. After round two it immediately
arbitrates non-blocking findings and records valid P2s as Linear follow-ups.
At the journal cap any findings, including P0/P1, require a human decision.
The parent releases deferred CI on the final integrated head and verifies
each merge in `/triage` order. This requires a live parent that can resume its children and
the deferred CI protocol for repositories with CI. Resume an interrupted
batch with `/orchestrate <journal-path>` in the same parent.

### Select parallel work across projects

```text
/next --project "Release Amber" --project "Release Blue" --parallel 3
/triage prs --project "Release Amber" --label release
/triage-watch --project "Release Amber, Release Blue" --label release
```

`/next` resolves the projects to one combined batch, preserves each track's
scope and gate, and proposes separate branch/worktree kickoffs. It creates
nothing during selection. `/triage` uses the project union intersected with the requested label
and writes a proposal with PR intent, current-head CI/review evidence, and
merge lanes. `/triage-watch` opens the live table for both projects and refreshes
their GitHub status and merge plan. These workflows leave the merge decision to
the maintainer.

### Inspect review churn

Run [`bin/kstack-telemetry`](bin/kstack-telemetry) for a read-only local
scorecard. Use `--json` for scripting, `--project owner-repo` for one repository
and `--state-dir PATH` to override `${KSTACK_STATE:-$HOME/.kstack}`.
`--days N` uses dated reports, CI snapshots and whole batches by start time,
ending at the current time or an exclusive `--until` ISO timestamp. Undated
records (including ledgers) are excluded with a warning. File times are ignored.

The loop counts PRs with answered ledger entries or saved review results.
Empty ledgers alone cannot establish a review, so the finding rate can skew
high. Only saved results survive scratch cleanup and can supply dated loop
evidence. Findings are distinct by PR, head, path and normalized title. Fix
heads count distinct answered SHAs, including prose replies. A confirmed
review with an empty ledger contributes zero. Missing ledgers are unknown.
P75 uses nearest rank.

Batch rounds count each reviewed head once per PR across selected dispatches.
Copies with identical start records use the longest consistent journal.
The report warns when it skips conflicting histories or whole journals the
current [batch helper](tools/linear/orchestrate/bin/batch) cannot replay.
This excludes older batches outside the two-to-three-ticket limit and those
with dependent fixes or explicit second-round arbitration. Only explicit
arbitration events and final acceptance verdicts count. Automatic arbitration
adds no event. A repair revokes a release. A saved CI phase alone cannot
prove a rehold.

Path buckets and paperwork matches are heuristics. Repeat `--keyword` to replace
the default case-insensitive path and title substrings listed by `--help`.
The two sources overlap. Avoid adding their counts or treating them as delivery
scores.

## What this stack refuses

Inherited deliberately from the repo it was extracted from, which once carried
27 open PRs, 80 unmerged branches and 55 worktrees — every one of which started
as a good idea. The missing constraint was never idea generation.

- **Selection is read-only.** Dispatch alone grants no merge authority.
- **`/land` stops at the PR.** The batch parent handles authorized merges.
- **The scope gate defaults to OUT.** An idea with no citation argues its way in.
- **A merged PR is not gate evidence.** Shared verbatim by the retro and the
  release audit.
- **Activity metrics are never scores.** Commits, lines and PR counts are refused.
- **No acceptance criterion without a runnable check.**

## Repo layout

```
router/stack/       the router — read this first
core/               git + filesystem only
roles/              gate contracts + the spec and triage pipelines
tools/github/       needs gh
tools/linear/       needs a Linear workspace
hosts/HOSTS.md      Claude Code, Codex and Antigravity adapters
project-template/   stack.yml + onboarding for a consuming repo
bin/                install, check-stack
docs/               GitHub-rendered visual guide, interactive map, migration guides
```

[`CONVENTIONS.md`](CONVENTIONS.md) is the contract every file here follows.
`bin/check-stack` machine-checks the checkable parts.

## Credits

The role-gate agents, evidence-first review discipline and refusal defaults come
from the OGUR harness. The router pattern, the two `PreToolUse` hook scripts,
`/investigate`'s no-fix-before-cause rule, `/health`'s scoring and the forcing
questions inside the product gate are adapted from
[garrytan/gstack](https://github.com/garrytan/gstack) (MIT). gstack's
auto-decide pipelines are deliberately not ported — see the refusals above.
