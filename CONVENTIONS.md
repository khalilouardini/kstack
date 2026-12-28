# kstack conventions

Every skill, role, and doc in this repo follows these rules. `bin/check-stack`
machine-checks the checkable ones.

## 1. Layout

```
router/           — the /stack router skill (navigation spine)
core/<skill>/     — general coding skills; no external service, no project coupling
roles/<role>.md   — gate-agent contracts (product-manager, tech-lead, designer, qa)
roles/<skill>/    — role-pipeline skills (spec, triage)
tools/github/<skill>/   — skills that need gh / a GitHub repo
tools/linear/<skill>/   — skills that need a Linear workspace
hosts/            — host adapter notes + Codex pointer generation
project-template/ — what a consuming project provides (stack.yml + onboarding)
bin/              — install, check-stack, resolve-identities
docs/             — migration guides, deep dives
```

Tier rule: a skill lives in the **least capable tier that can run it**. If it
works with only git + the local filesystem it is `core/`; if it needs `gh` it is
`tools/github/`; if it needs Linear it is `tools/linear/`.

The tier is set by what a skill needs to deliver its **core** value, not by
every optional step. `core/land` is the standing example: branch, gates, atomic
commits and push are all git, and only the final PR step wants `gh`. Without a
forge CLI it stops after push and reports the branch — degraded, not broken, so
it stays in `core/`. A skill that would produce *nothing* without the higher
tier does not get this latitude; it belongs in that tier. Any skill using the
exception must say in its own text what it does when the tool is absent. Project-specific
skills never live here — they stay in the consuming project's repo
(`.claude/skills/` + `.agents/skills/`), and project-level skills shadow
stack-level skills of the same name under the router's policy. This is an
instruction to select the project contract, not a promise that every host hides
duplicate skill names; Codex can display both.

Skill vs script boundary: session-interactive judgment → skill; batch or
deterministic transformation → plain script under `bin/`.

## 2. Per-project configuration — `.agents/stack.yml`

General skills never hardcode a project. Anything project-specific is read from
`.agents/stack.yml` in the consuming repo:

```yaml
stack: 2                        # config schema version
project: <slug>
scope_doc: <path|null>          # scope/priority contract — roles, spec, triage, next
workspace_contract: <path|null> # Linear workspace rules — tools/linear
issue_prefix: <PREFIX|null>     # e.g. ACME — session-titles, next, pr-label-sweep
gates:                          # `lint` + `test` are the two any skill may assume.
  lint: <cmd|null>              # must pass before any commit/push claim
  test: <cmd|null>              # fast suite
  test_full: <cmd|null>
  typecheck: <cmd|null>         # additional keys are permitted and are scored by
  build: <cmd|null>             # /health; only lint + test gate a push
overnight:                      # optional, local experiments only
  forbidden_paths: []           # additional repository-relative fnmatch globs
  setup_cmd: null               # trusted provisioning command during setup only
review_gate:
  skill_path: <path|null>       # project "prove the bug" review skill (e.g. review-engine)
  scope: <glob|null>            # diff paths that trigger it
review_loop:                    # optional per-PR limits across invocations
  max_total_rounds: 3           # distinct reviewed heads, including paired reviews
  max_file_rounds: 2            # distinct heads with P0–P2 findings per path
  max_prod_growth_pct: 40       # additions over Round 1, both limits must be exceeded
  max_prod_growth_lines: 200
review_model:                   # which model reviews, and how hard — pr-loop only
  slug: <model-slug|null>       # ordinary first review and fallback for follow-ups
  followup_slug: <model-slug|null>  # after a submitted Codex review
  effort: <low|medium|high|xhigh|max|null>
  escalated_slug: <model-slug|null>  # first-review model when a risk trigger fires
  escalate_above_lines: <int|null>  # optional raw changed-line trigger
  escalate_above_files: <int|null>  # optional changed-file trigger
  escalate_paths: []                # fnmatch globs; any matching changed path triggers
  escalated_effort: <effort|null>
review_engines:                  # account→engine mapping; does not infer from logins
  reviewer: codex                # codex | claude | antigravity, null/missing → codex
  implementer: claude            # same choices, must differ, null/missing → claude
claude_review_model:             # Claude review rounds only; no Codex flags
  slug: sonnet                  # null/missing → sonnet (alias, not immutable revision)
  effort: high                  # null/missing → high
antigravity_review_model:        # optional, only for agy reviews
  slug: gemini-4-neon-high       # announced default, or a supported agy alias
  effort: high                   # announced default
ci:
  checks: <required|all|none>   # PR checks /pr-loop needs green before CLEAN
  defer: null                 # configuring this enables deferred CI in pr-loop
identities:
  maintainer: <gh-login|null>   # human owner: opens PRs, governs, merges
  reviewer: <gh-login|null>     # review agent; Codex by default
  implementer: <gh-login|null>  # implementation agent: fixes and replies in a review loop
protected_branches: []          # fnmatch globs (`demo/*`) matched against the
                                # branch name; triage may never propose CLOSE for one
role_appendix_dir: <path|null>  # per-role project appendices (traps, factories, gates)
spec_output_dir: <path|null>
triage_output_dir: <path|null>  # optional directory for /triage reports
dispatch:                       # implementation children proposed by /next
  implementation_engine: claude # claude | codex | antigravity
  implementation_model: null    # selected host's frontier model
  implementation_effort: high
pr_labels:                      # pr-label-sweep only
  rules: []                     # each: label + any of linear_project, linear_label,
                                # paths (fnmatch), text (regex); a rule fires on ANY match
```

**Local experiments.** [`/overnight`](core/overnight/SKILL.md) requires
`gates.lint`. Its optional `overnight.forbidden_paths` extends protection for
`scope_doc`, `workspace_contract`, root host rules, stack configuration and
`.overnight/`. Patterns match whole relative paths case-insensitively.
Literal directories include descendants. The initializer reviews and runs
`overnight.setup_cmd` once if set. Otherwise follow the repository's setup
instructions. Never infer a verification gate from a setup command.

**Implementation dispatch.** For `/next`, `--executor`, `--model` and `--effort`
each override their matching `dispatch` key. Missing or null settings use the
defaults above. A change of executor preserves explicit model and effort pins.
See the [dispatch contract](tools/linear/next/references/dispatch.md) for
host verification, unsupported requests and the separate launch authorization.

**Triage output.** If `triage_output_dir` is missing or null, `/triage` writes to
`${KSTACK_STATE:-$HOME/.kstack}/projects/<project>/triage/` using the configured
`project` slug. An explicit path is absolute or relative to the consuming repo
root. Set it to `docs/triage` to keep proposals in the repo. The setting is
independent of `spec_output_dir` and the Linear project filters.

**Host-local identities.** Anywhere a skill says `identities.*`, it means the login
for this machine: the tracked block, unless
`${KSTACK_STATE:-$HOME/.kstack}/projects/<project>/identities.yml` exists. With
`project` set, a skill checks with its value:

```bash
python3 "$(cat "${KSTACK_STATE:-$HOME/.kstack}/stack-root")/bin/resolve-identities" --project "<project>"
```

It prints `null` when the file does not exist, so the block and the missing-key policy
below apply unchanged. When the file exists, it prints `maintainer`, `reviewer`,
`implementer` and `source` as JSON, and those logins replace the whole block. The file
is three flat lines:

```yaml
maintainer: <gh-login>
reviewer: <gh-login>
implementer: <gh-login>
```

All three are required: a missing or null role, an unknown or duplicate key, an
indented line or an invalid login exits 2 naming the file, and no block is assembled
from both sources. A second person uses this file to run the review skills on the same
repository under their own accounts without changing a tracked file. The script reads
only this file, never `.agents/stack.yml`: stdlib Python has no YAML parser, and a
hand-written one reads some valid YAML wrongly and selects the wrong accounts.

Skills call the command by prompt, so a session that skips it, or passes the wrong
`project`, uses the tracked logins; `gh auth token --user` then exits 1 for an account
this machine does not hold, before anything posts. Reviews and answered threads belong
to the account that wrote them and the loop ledger to the machine, so run one PR's review loop
from one machine. Another machine's review does not satisfy `/triage` or `/pr-loop`
here, because each checks the review's author against its resolved reviewer account.

`/pr-loop` uses the `review_loop` defaults above for missing or null settings.
Use integers, positive for `max_total_rounds` and nonnegative for the others.
The controller passes these limits to `tools/github/pr-loop/bin/loop-guard`
(prompt-level). The helper checks the supplied evidence and persists the
baseline and distinct heads in per-PR state. A paired review counts once.
`--max-rounds` sets only the invocation budget. The batch journal separately
enforces `start.max_rounds` per track (default 3). Neither limit overrides the
other. See [the review procedure](tools/github/pr-loop/SKILL.md#the-round)
for exclusions and one-round human overrides.

`/pr-loop` uses documented defaults for missing or null `review_model`,
`claude_review_model` and `antigravity_review_model` settings.
It pins and reports the model, effort and source
for each paid round. The first Codex review defaults to `gpt-6.3-astra`
at `high`. A configured path or size trigger selects `escalated_slug` and
`escalated_effort` (defaults `gpt-6.3-astra` and `xhigh`) on that review only.
Raw size triggers default to disabled because generated files can skew counts.

After a submitted Codex review by the configured reviewer, follow-ups use
`followup_slug` and the ordinary `effort`. A missing or null `followup_slug`
inherits an explicit `slug` so existing project pins still apply. If both are
unset, follow-ups use `gpt-6.2-sol`. The ordinary effort defaults to `high`.
`--model` and `--effort` override their respective settings for every round.
Use `--model gpt-6-luna --effort high` for an economy pass.

The review skills share `tools/github/pr-loop/references/routing.md`: resolve
implementation from complete commit attribution, with a legacy bot-opener
fallback only when no commit signals exist. Explicit --implementation-engine
resolves mixed provenance; absent agent evidence also requires --any-author.
The maintainer opening a PR does not select an engine. Account mapping defaults
send Claude and Antigravity implementations to Codex for review. A Codex
implementation swaps accounts and uses Claude for review by default. Set
`review_engines.implementer: antigravity` to use that account for Antigravity
instead of Claude. An explicit `--reviewer-engine` selects a different engine
from the implementation without changing account attribution. No extra login
is required. The implementation host controls fixes. Host mismatch blocks
without automatic delegation. Claude and Antigravity never inherit
`review_model` or `--fast`. Review reuse requires account, actual engine
and exact head evidence.

The loop tries both independent engines on the first reviewed head and
requires at least one verified submission. If either CLI is absent, signed
out or incompatible, the available engine can review alone. Later heads
use one. `--single-reviewer` limits launches to one. `--reviewer-engine`
alone pins one required engine. `--also-review-with` requires both reviews
on the first head. A failed launch or unverifiable submission blocks. Both
engines use their own settings and the same verified reviewer account.

**Missing-key policy — never silently default.** Apply the documented defaults
for optional settings. A skill missing a required key either asks the user (interactive judgment calls) or refuses
with the exact key name (gates, identities and `ci.checks` always refuse — a
gate that defaults open is not a gate).

**Triage reporting exception:** `/triage` reads `identities.maintainer`,
`identities.reviewer`, `identities.implementer` and `ci.checks` as evidence
interpretation inputs, not as authorization for a gate or write. When one is
missing, it names the exact key and marks the affected attribution/assessment
UNKNOWN with an evidence hold; it can retain unrelated scope facts. It never
invents an identity, CI mode, successful gate or merge permission. This exception
does not apply to review, implementation, publication or merge procedures,
which continue to refuse their required missing identities/gates/CI mode.

## 3. Skill file anatomy

- One directory per skill: `SKILL.md` (the procedure) + optional `bin/`,
  `references/`, `fixtures/`. Reference matter is read on demand at the step
  that needs it, never inlined. Hook scripts live in the owning skill's `bin/`
  (`core/careful/bin/` also holds the shared `hook-extract.sh`; `core/freeze`
  sources it by physical path). Scripts resolve their own location with
  `cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P` so they work through the
  `~/.claude/skills/<name>` symlinks the installer creates.
- Persistent state lives under `${KSTACK_STATE:-$HOME/.kstack}` (freeze
  boundary, per-project health history and host-local `identities.yml` at
  `projects/<slug>/`), outside consuming repos. The disposable
  `.overnight/` plan, logs and report belong to one ignored experimental
  worktree. Its checkpoint digest lives in that worktree's Git directory.
- Frontmatter: `name`, `version` (semver-ish, bump on behavior change — it is
  the cross-host drift detector), `description`.
- Description formula, in order: one sentence of what it does; `Use when asked
  to "<literal user phrasings>"`; optionally `Proactively suggest when <situation>`;
  ends with `(kstack)`. Hard cap 1024 bytes; target ≤500. The
  description is paid every session — the body only on invocation.
- First body section is `## When to invoke` (routing altitude), then the
  procedure. A reader deciding *which* skill never has to read *how* one works.
- Skills follow the output discipline of the user's global CLAUDE.md: answer
  first, every claim carries its evidence, no coined terms, report failures
  flatly.

## 4. Composition and adaptation

- **One canonical file.** A skill or role is defined once, here. Hosts and
  projects point at it; they never restate the procedure (drift is invisible
  until harnesses disagree).
- Composition by reference: "Read `<path>` and follow it
  top to bottom, skipping sections `[...]`. If unreadable, say so and stop."
- Project adaptation goes in the project's `role_appendix_dir`, not by editing
  the canonical contract. A role contract states exactly where its appendix is
  spliced in.

## 5. Enforcement honesty

For every guarantee, state the mechanism: **hook-enforced** (a PreToolUse hook
blocks the call), **tool-list-enforced** (the capability is absent), or
**prompt-level** (the contract asks and nothing checks). A prompt-level
guarantee must be labeled as such where it is claimed. When the same skill runs
on a host without hooks, the skill's doc says plainly which host enforces and
which merely requests.

## 6. Bias

The stack inherits the gate philosophy it was extracted from: agents that
decide default to **no**; evidence outranks narrative; a merged PR is not gate
evidence; activity metrics (commits, LOC, PR count) are never scores.
Only explicit authorization for a named batch of two or three `/next` tickets
delegates plan, review and merge decisions to `/orchestrate`. Selection and
dispatch alone grant no merge permission. `/land` stops at the PR.

## 7. Versioning

`VERSION` at repo root is a monotonic release identifier, not a semver
compatibility promise. One `CHANGELOG.md` line per meaningful change; the entry
describes the shipped system, never the branch's internal history, and every
number names its source.

## 8. Documentation maintenance

Keep the README catalog, Markdown skill map, and HTML map aligned with the
canonical skill directories and four role contracts. Add a discovery entry when
adding a skill; link to its procedure instead of copying it. The onboarding
instructions point to the router so new routes have one owner.

`python3 bin/check-docs` verifies catalog coverage, canonical HTML card links,
the HTML header version against `VERSION`, inline Markdown links/images, and
HTML link attributes, including anchors outside code examples. It does not fetch
external URLs or prove the semantics of shell commands, CI gates,
host restrictions, or Mermaid diagrams. `python3 bin/check-stack` includes this
check and its regression cases alongside the skill, script, and workflow gates.
Review operational claims against their owning contract and verify changing
host capabilities against current official documentation.
