<img src="docs/gojo.svg" alt="Pixel-art Gojo" width="130" align="right">

# kstack

A personal agent harness that travels across projects. Thirty-one installable skills and four
role contracts, each defined once, pointed at by every host and every repo that
uses them.

Install once per machine, configure each consuming project, then use
[`/stack`](router/stack/SKILL.md) to choose a workflow. The
[visual guide](docs/skill-map.md) maps the skills and their prerequisites;
the [interactive map](docs/skill-map.html) adds search and tier filters.

## Install and configure

```bash
git clone https://github.com/khalilouardini/kstack.git ~/projects/kstack
cd ~/projects/kstack
bin/install --dry-run
bin/install                      # Claude Code symlinks
bin/install --host codex          # Codex pointer files
```

After shared changes merge, run `/update-stack` from any project to refresh the
recorded canonical checkout and reinstall both hosts. `/update-stack --check`
only audits the installation. It reports the installed SHA, host targets and
project-local copies separately; dirty canonical checkouts stop the update.

Then per project: copy [`project-template/stack.yml`](project-template/stack.yml)
to `<repo>/.agents/stack.yml` and fill in what applies. See
[`project-template/ONBOARDING.md`](project-template/ONBOARDING.md).

Read [host support](hosts/HOSTS.md) before relying on an enforcement claim.
The Codex pointers do not install kstack's hooks. For a minimal setup, configure
`gates.lint` and `gates.test`; add scope, tracker rules, identities, and
`ci.checks` as the chosen workflow requires. Run `python3 bin/check-stack`
in this repository to verify the stack and its documentation.

## The idea

Two things stay separate on purpose.

**General skills live here.** They read the consuming repo's `.agents/stack.yml`
for anything project-specific — which document defines scope, which command is
the lint gate, which GitHub account posts review replies. A skill never
hardcodes a project. Required gates and identities refuse when missing;
documented review-model and wave limits use announced defaults. Read-only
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
The local `/issue-graph open` and `status` operations are an exception: they
inspect an installed viewer without reading Linear.

### Decide — before code exists

| Skill | Does | Refuses |
|---|---|---|
| [`/spec`](roles/spec/SKILL.md) | Product gate: the scope role runs first and alone; only an in-scope verdict fans out to tech-lead + designer, then qa | Spending four agents on an idea that fails the first gate |
| [`/triage`](roles/triage/SKILL.md) | PR intent, merge/CI and review/thread evidence against scope; optional project/label filters; branches/worktrees on request | Reviewing, posting, merging, closing or tracker writes |
| [`/next`](tools/linear/next/SKILL.md) | Recommends one scoped issue or a configurable parallel batch with separate planning capacity | Inventing a ticket; any write |
| [`/linear-feature-intake`](tools/linear/linear-feature-intake/SKILL.md) | Turns a scope verdict into the right tracker records | Forming a verdict of its own |
| [`/linear-roadmap-create`](tools/linear/linear-roadmap-create/SKILL.md) | Creates complete Linear roadmaps with evals for every ticket, aligned MVP scope/ADRs, duplicate search and verified writes | Inventing scope approval, starting implementation or Linear writes with `--dry-run` |
| [`/linear-roadmap`](tools/linear/linear-roadmap/SKILL.md) | Creates or updates the product scope contract; maps work, validates JSON and generates Mermaid | Creating tickets, granting scope or launching sessions |

`/triage` defaults to PRs only. Use
`/triage prs --project "Release Amber" --project "<project-ID>" --label release`
for a verified Linear project union intersected with the GitHub label. Without
`--project`, it needs GitHub only; unavailable requested project mapping fails
closed. It writes a collision-safe proposal with an overview, per-PR intent,
current-head CI/review evidence, linked unresolved threads and complete merge
lanes. [Offline fixtures](roles/triage/tests/README.md) check frozen evidence
interpretation; the live procedure and read-only boundary remain prompt-level.

For a whole new tracker roadmap, use
`/linear-roadmap-create <brief|spec|plan> [--team <team>] [--dry-run]`.
It creates or reuses projects, milestones, tickets, dependencies and a project
roadmap document. Every ticket, including documentation, decisions and release
gates, needs a reproducible eval contract with meaningful pass criteria and
retained evidence. Frontend tickets also plan a final localhost demo and/or
screenshots for the reviewer. The [shared frontend evidence contract](ORCHESTRATION.md#frontend-review-evidence)
preserves that requirement through ticket creation, roadmap mapping, dispatch,
implementation, PR/review handoff and completion audits. The bundled checker
rejects missing frontend review contracts and incomplete eval fields; semantic
quality and scope authority remain explicit reviews. The creator reconciles
necessary MVP scope and ADR changes, checks duplicates and verifies saved records.
`--dry-run` prepares the complete proposal without Linear writes. Creating the
roadmap grants no implementation or release authorization.

For individual new features, compose `/spec` → `/linear-feature-intake` → `/linear-roadmap`.
For existing approved tickets, start with `/linear-roadmap`. A simple prompt can
produce a draft graph and scope contract; scope approval and ticket creation remain separate steps.
Every roadmap run checks the product scope contract, updating it or creating one
when needed. The contract explains the project’s purpose, boundaries, release
gates and impact on the whole product; its title and filename are flexible.
The shared lifecycle lives once at the stack root, with a versioned schema and
one indexed manifest containing each repo's projects/subunits. Indexed validation
checks supported schemas and source cleanliness; the pin records adoption provenance; `/next` gives plan-only work a planning kickoff and excludes
it from wave batches. The human publishes the shared central Linear lifecycle
manually under workspace rules; the creator can publish a separate project
roadmap document. Preparing a roadmap grants no execution permission.

The four **role contracts** are dispatched as subagents, not invoked as slash
commands: [`product-manager`](roles/product-manager.md) (one verdict, cited,
defaults to OUT), [`tech-lead`](roles/tech-lead.md) (reuse-vs-build delta,
half-day estimate, refuses to estimate what it cannot name),
[`designer`](roles/designer.md) (surface contract from existing components),
[`qa`](roles/qa.md) (acceptance criteria that are runnable checks).

### Build

| Skill | Does | Enforcement |
|---|---|---|
| [`/wave`](tools/linear/wave/SKILL.md) | One fixed batch; opt-in streaming build/review | prompt-level checkpoints; script checks approval and final heads; cooperative process limits; Codex selection only |
| [`/orchestrate`](tools/linear/orchestrate/SKILL.md) | Starts in the parent after the last authorized `/next` child launches. Reviews plans, resumes fixes, holds CI and merges in project-filtered triage order | Prompt-level, scoped to the dispatched builds and necessary dependent repairs |
| [`/dispatch-implementation`](tools/linear/dispatch-implementation/SKILL.md) | Starts one approved issue in an isolated worktree and automatically moves it to the contract's started status after the worktree exists | Linear write + mandatory read-back; prompt-level outside the skill |
| [`/investigate`](core/investigate/SKILL.md) | Root-cause debugging: no fix before the cause is found; three failed attempts stops the run; every fix ships a fail-then-pass test | prompt + optional scope lock |
| [`/careful`](core/careful/SKILL.md) | Pre-checks every shell command. Recursive deletes rooted at `/` or `$HOME` and force-pushes to the default branch are denied; the rest asks | **hook** (Claude Code) |
| [`/freeze`](core/freeze/SKILL.md) · [`/unfreeze`](core/unfreeze/SKILL.md) | Restricts Edit/Write to one directory; shell writes remain possible | **hook** (Claude Code) |
| [`/explain-diff-html`](core/explain-diff-html/SKILL.md) | Self-contained interactive page teaching a change, validator-gated | bundled validator |
| [`/summarize-change`](core/summarize-change/SKILL.md) | Intent paragraph, a few main-change and eval bullets, then a PR-details appendix. `--tight` keeps the same structure, shorter. | prompt-level |

### Review

| Skill | Half of the loop |
|---|---|
| [`/review-claude-pr`](tools/github/review-claude-pr/SKILL.md) | Produces the review — P0–P3 findings as a comment review, marked with the head SHA |
| [`/review-comments`](tools/github/review-comments/SKILL.md) | Answers existing comments — fixes the code, replies as the implementer, summary comment last |
| [`/pr-loop`](tools/github/pr-loop/SKILL.md) | Runs both halves unattended, bounded rounds, repeat-finding detector |

The implementation session keeps fixes; `/pr-loop` resolves a separate reviewer
using the opposite engine and verified GitHub identities. The default route is
Claude implementation with Codex review; Codex implementation can be reviewed
by Claude. Batch merges use the verified maintainer account. The loop
requires the configured CI
checks to pass at the reviewed head before reporting `CLEAN`. `ci.checks: none`
is an explicit exception for repositories without CI and is stated in the
report. Its optional `--merge` path requires explicit authorization and its
additional merge gates. `/land` always stops at the PR.

`/pr-loop <PR#>` uses Fast mode for Codex reviewers. With `ci.defer` configured,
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
| [`/update-stack`](core/update-stack/SKILL.md) | Refreshes the recorded shared checkout from main, reinstalls both hosts, and audits installed targets and project copies |
| [`/health`](core/health/SKILL.md) | Runs the project's own gates, scores them, reports the trend |
| [`/delivery-retro`](tools/github/delivery-retro/SKILL.md) | Was this period fruitful vs the previous equal period — refuses activity metrics |
| [`/weekly-report`](tools/linear/weekly-report/SKILL.md) | Weekly GitHub and Linear contributions with optional `--user` filtering, project and eval progress, and gaps against the Notion plan |
| [`/session-titles`](tools/github/session-titles/SKILL.md) | Retitles open agent sessions with their issue key and PR |
| [`/sweep-schedules`](tools/github/sweep-schedules/SKILL.md) | Sets up recurring title and label sweeps; every three hours by default |
| [`/pr-label-sweep`](tools/github/pr-label-sweep/SKILL.md) | Adds milestone, area and client labels to open PRs from configured rules; add-only |
| [`/linear-steward`](tools/linear/linear-steward/SKILL.md) | Tracker structural health; mutates only on explicit apply |
| [`/linear-release-audit`](tools/linear/linear-release-audit/SKILL.md) | Audits a release against its gates; read-only by default, with explicit `--apply` for tracker updates |
| [`/issue-graph`](tools/linear/issue-graph/SKILL.md) | Opens the local roadmap viewer, checks its snapshot age, or refreshes one view from indexed JSON and fresh Linear data |
| [`/follow-builders`](tools/external/follow-builders/SKILL.md) | Vendored from [zarazhangrui/follow-builders](https://github.com/zarazhangrui/follow-builders): AI-builders digest, in-chat / Telegram / email. Needs `node`; `npm ci` in its `scripts/` once |

Run `/sweep-schedules` once in the consuming repository to enable both sweeps
through the desktop scheduler. Use `--hours 4` to change the cadence or
`--sessions-only` / `--labels-only` to limit scope. Label scheduling requires
`pr_labels.rules`; title scheduling requires supported desktop session tools.
Installing or merging the skill does not activate a schedule.

Use `/issue-graph open "Milestone 2.1"` to show an installed viewer, or
`/issue-graph refresh "Milestone 2.1"` after roadmap changes. The refresh preserves
typed conditions and unverified checkpoints, removes obsolete cached nodes,
and keeps saved views and notes. `/linear-roadmap` owns changes to the roadmap
itself. Viewer bindings are configured per project; see
[the binding format](tools/linear/issue-graph/references/binding.md). Refreshing
is explicit; installing the skill does not enable continuous synchronization.

## Choose a workflow

For a single issue or parallel work, run `/next`. When its selected
children launch, the same parent automatically runs `/orchestrate`.
It reviews plans, requires a fresh round for every P0/P1, inspects repeated
P2/P3 findings, and releases deferred CI on the final integrated head.
It uses `/triage prs --project` with the selected project IDs before each
merge. Resume an interrupted parent with `/orchestrate <journal-path>`.
This needs a live parent with child messaging and the deferred CI protocol
for repositories with CI.
For a batch, `/wave plan` prepares plans and `/wave build` requires the recorded
human approval. Claude Code runs the Workflow graph; Codex runs selection only.
Legacy execution is the default; streaming build/review is an experimental opt-in
with separate worker, review, and local-test limits.

### Select parallel work across projects

```text
/next --project "Release Amber" --project "Release Blue" --parallel 3
/triage prs --project "Release Amber" --label release
```

`/next` resolves the projects to one combined batch, preserves each track's
scope and gate, and proposes separate branch/worktree kickoffs. It creates
nothing during selection. `/triage` uses the project union intersected with the requested label
and writes a proposal with PR intent, current-head CI/review evidence, and
merge lanes. Neither recommendation is merge authorization.

### Prepare orchestration and inspect it

`/linear-roadmap` refreshes the local typed record and Mermaid view by default;
use `--publish` explicitly to open or update a graph PR. Project-wide
coverage warnings are separate from candidate eligibility: mapped work can
proceed despite unrelated missing tickets, while small maintenance repairs
within approved scope can use the bounded local reconciliation path. Semantic
changes normally require reviewed publication; an explicitly approved
`--local-graph` uses a validated local source under the same scope, dependency,
evidence, and human-decision requirements. Repeat the flag on wave build.
Read the [shared gate contract](tools/linear/linear-roadmap/references/publication-gate.md)
for the exact conditions, local-source pins and pending-PR rules.

A local roadmap refresh does not change a running wave's selected work. Fresh
main and graph changes require revalidation; changed relevant conditions stop
the affected track, while independently verified siblings can continue. Local
waves retain shared agreements in the approved plan rather than opening a
separate contract PR.

The root [orchestration lifecycle](ORCHESTRATION.md) distinguishes existing
validators and wave execution from the experimental persistent-session
controller. The [consumer template](project-template/ORCHESTRATION.md) holds
project-specific conditions. `/issue-graph` displays the indexed roadmap;
it does not authorize work or change its dependencies.

## What this stack refuses

Inherited deliberately from the repo it was extracted from, which once carried
27 open PRs, 80 unmerged branches and 55 worktrees — every one of which started
as a good idea. The missing constraint was never idea generation.

- **Selection alone authorizes no writes.** Once you dispatch a `/next` build
  batch, its parent automatically runs `/orchestrate` through verified merges.
  The parent must remain active and able to resume the same children.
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
tools/external/     vendored third-party skills (follow-builders: needs node)
hosts/HOSTS.md      what differs between Claude Code and Codex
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
