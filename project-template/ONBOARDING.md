# Adopting kstack in a project

Six steps, in order. Steps 1–2 are required; 3–6 unlock progressively more of
the suite. Nothing here is destructive — if the project already has its own
copies of these skills, they shadow the stack ones until you delete them, so you
can adopt and verify before removing anything.

## 1. Install the stack

On macOS follow the [managed setup](../hosts/HOSTS.md#managed-installation-on-macos).
Use `~/.kstack/current` as the stack root for shared roles and helpers.
Continue at step 2. The following commands are for manual installs only.

```bash
git clone <stack-repo-url> <stack-root>
cd <stack-root>
bin/install                  # claude: symlinks into ~/.claude/skills/<name>
bin/install --host codex     # codex: generated pointer files into ~/.codex/skills/
bin/install --host antigravity  # symlinks into ~/.gemini/config/skills/
```

After changes merge into the shared stack, `/update-stack` refreshes that
recorded installation across installed hosts. `/update-stack --check` reports its
source SHA and adapter status. Project-local copies remain separate; the audit
reports them without deleting them. Do not rerun adoption/configuration steps
in every project just to refresh the shared skills.

`<stack-root>` is wherever you cloned it; you will need its **absolute path** in
step 3. Install is per machine, not per project — a second project needs only
steps 2 onward.

Read [`../hosts/HOSTS.md`](../hosts/HOSTS.md) before trusting any enforcement
claim on a host other than `claude`. Kstack's Codex pointers register no guards,
so `careful` and `freeze` are prompt-level in this integration. Check that the
host discovers the generated pointers; current Codex discovery paths and hook
support are documented in the host notes. For a manual Antigravity install, add `--with-hooks`
to register persistent global guards. Without a matching active registration
in global or workspace `hooks.json`, the guards are prompt-level. User and
workspace hooks fail open on execution errors.

## 2. Write `.agents/stack.yml`

```bash
mkdir -p <your-repo>/.agents
cp <stack-root>/project-template/stack.yml <your-repo>/.agents/stack.yml
```

Then fill it in. Every key is documented inline in the template; the schema is
CONVENTIONS §2. A required key left `null` disables the features that need it.
Optional settings can have documented defaults.

### Which keys unlock which skills

| You configure | You get |
|---|---|
| nothing — no `stack.yml` at all | `/stack`, `/careful`, `/freeze`, `/unfreeze`, `/investigate`, `/explain-diff-html`; `/summarize-change` also briefs a local branch or range, with available intent evidence. |
| `gates.lint` | [`/overnight`](../core/overnight/SKILL.md) also needs targeted feature commands and local model CLIs. Optional `overnight.forbidden_paths` and `overnight.setup_cmd` configure protection and setup. |
| `gates.lint` + `gates.test` | `/land` (gates before commit) and `/health` (scores your own checks). Both **refuse** without them — a gate that defaults open is not a gate. |
| `gates.test_full` | `/health --full`, and `/land`'s full-suite path. |
| `scope_doc` | the four role contracts, `/spec`, `/triage`, and `/next` gating. Without it, `/triage` and `/next` refuse to issue a verdict. |
| `identities.maintainer` + `identities.reviewer` + `identities.implementer` | `/pr-loop` requires all three, resolves authorship, and assigns the opposite engine to review; Claude implementation with Codex review is the default. A host-local `${KSTACK_STATE:-$HOME/.kstack}/projects/<project>/identities.yml` replaces all three for that machine ([identity configuration](../CONVENTIONS.md#2-per-project-configuration--agentsstackyml)). |
| `ci.checks` | `/pr-loop`'s `CLEAN` verdict: which PR checks must be green at the reviewed head (`required`, `all`, or `none`). `/pr-loop` refuses without it. |
| `review_model` + `claude_review_model` + `review_engines` | `/pr-loop` resolves the reviewer engine and pins its model and effort. Missing settings use the documented, announced defaults in the template. |
| `review_gate.skill_path` + `review_gate.scope` | stack review skills defer to your project's own review gate on the paths it claims. |
| `workspace_contract` | `/dispatch-implementation`, `/linear-steward`, `/linear-feature-intake`, `/linear-roadmap-create`, `/linear-release-audit` need the tracker's status and mutation rules. Without it they refuse writes. |
| `issue_prefix` | `/session-titles` labels by issue key, and `/next` resolves issue references. |
| `protected_branches` | `/triage` stops proposing CLOSE on branches that carry unextracted work. |
| `role_appendix_dir` | roles answer with your traps, factories, and component inventory instead of asking for them. |
| `spec_output_dir` | `/spec` writes where you want instead of asking. |
| `triage_output_dir` | Optional. Omit or set to null to save proposals under `${KSTACK_STATE:-$HOME/.kstack}/projects/<project>/triage/`. Set a repo-relative path such as `docs/triage` to keep reports in the project. |
| `dispatch` | `/next` proposes fresh children with the configured [implementation executor, model and effort](../tools/linear/next/references/dispatch.md). Override each independently with invocation flags. |
| `pr_labels.rules` | `/pr-label-sweep` proposes labels from existing repository labels. Apply is explicit. |

Read the table as a sequence: `gates` first (they cost one line each and unlock
the two skills you run most), then `scope_doc`, then identities, then the rest.

For `/pr-loop`, use `ci.checks: required` when the base branch defines required
checks, `all` when it has CI but no required checks, and `none` only when it has
no CI. Configure local tests according to the project's own instructions;
`CLEAN` includes the configured CI result at the reviewed head, while `none`
is reported explicitly. The loop announces a default cap of two rounds.
Use `--max-rounds N` to override it. This does not grant merge permission.

## 3. Create the role adapters

The four role contracts live in the stack at `<stack-root>/roles/<role>.md`.
Your repo provides an **adapter** per role that points at the contract and adds
the host-specific tool list. The adapter never restates the procedure
(CONVENTIONS §4): two copies drift, and the drift is invisible until the hosts
return different verdicts on the same PR.

```bash
mkdir -p <your-repo>/.claude/agents
```

Complete example — `.claude/agents/product-manager.md`:

```markdown
---
name: product-manager
description: Scope gate. Returns exactly one verdict on a proposed feature, PR, or idea, citing the line of the scope doc that justifies it. Defaults to OUT. Use before any spec, estimate, or implementation work — including on your own suggestions.
tools: Read, Grep, Glob
---

# product-manager — Claude Code adapter

This is an adapter, not the contract. The canonical, harness-neutral role
contract is `<stack-root>/roles/product-manager.md`.

**Read that file now and follow it exactly.** Nothing about the role is
restated here, deliberately: every host must consume one file, or their
verdicts diverge without anyone noticing.

## Host-specific notes

- Tools are `Read`, `Grep`, `Glob` only. **No `Bash`** — the refusal is
  enforced by the tool list, not by this prompt, and a shell would defeat it
  (it can write files, run `gh`, and reach a tracker's API).
- Read the document named by `scope_doc` in `.agents/stack.yml` fresh on every
  run. Do not answer from a previous session's memory of it.
- Project specifics come from `<role_appendix_dir>/product-manager.md`, not
  from this file.
```

The other three adapters are the same file with two lines changed — `name` and
`tools` — plus their own canonical path:

| Adapter | `tools:` | Why |
|---|---|---|
| `product-manager.md` | `Read, Grep, Glob` | read-only **by construction** — the capability is absent |
| `designer.md` | `Read, Grep, Glob` | same |
| `qa.md` | `Read, Grep, Glob` | same |
| `tech-lead.md` | `Read, Grep, Glob, Bash` | its contract requires listing open PRs and worktrees; there is no read-only alternative in this harness |

`tech-lead` needs one extra paragraph in its notes, and it must be there:

```markdown
- **This role's read-only refusal is prompt-level, not tool-level.** A shell can
  write files, push, and call APIs; omitting `Edit`/`Write` does not prevent
  that. Stated plainly because the other three roles *are* enforced by their
  tool list, and treating this one as equally constrained would be false.
- **Use the shell only to inspect.** Read-only `git` and `gh` commands and file
  inspection. Never write a file, never commit or push, never a mutating API
  call. If an estimate seems to need one, it does not — refuse the estimate
  instead.
```

Write the **absolute** `<stack-root>` path into each adapter. A relative path
breaks the moment an agent runs from a worktree.

## 4. Optional — role appendices

If `role_appendix_dir` is set, create one file per role there. This is where
project specifics live, and the reason the canonical contracts stay clean:

| File | Carries |
|---|---|
| `product-manager.md` | milestone specifics the scope doc does not spell out |
| `tech-lead.md` | the trap ledger (things that have bitten before), the architecture map, module ownership |
| `designer.md` | the design spec path, the component inventory, known standing conflicts |
| `qa.md` | the test-factory catalog, the current suite baseline, which harness checks which layer |

Each canonical contract states exactly where its appendix is spliced in, and
what it does when there is none. A missing appendix is a **documented
degradation** — the role says so in its output — never a silent one.

Never add project detail by editing a contract in the stack. That is the one
change that breaks every other consuming project at once.

## 5. Add a routing pointer to the project instructions

Use a tracked `AGENTS.md` for shared rules. The adjacent `CLAUDE.md` can import
it with `@AGENTS.md` and add Claude-only guidance. See the [shared template](AGENTS.md)
and [Claude import](CLAUDE.md). Keep project skills under `.agents/skills/` and
link `.claude/skills` to `../.agents/skills` when that destination is free.
For an existing Claude tree, a relative link in the opposite direction preserves
the original paths. Check for conflicts before creating either link.
Commit project files and relative links to make them available in new worktrees.
Never commit personal absolute paths.

For manual installations adapt this routing guidance to the recorded root:

```markdown
## Skill routing

Read `<stack-root>/router/stack/SKILL.md` and apply its routing rules.
Matching project rules below take precedence. If the same skill name exists
in this project and the stack, read the project contract explicitly.
On a host without slash invocation, read the selected canonical SKILL.md.

<!-- Add this repo's own domain skills here — they are not in the stack. -->

Domain-specific loops stay in this repo. If a required canonical file cannot
be read, report the missing path instead of substituting a remembered procedure.
```

The router keeps these instructions current as routes change.
Codex can expose duplicate skill names; project precedence is the routing
instruction above, not a promise that the host hides the stack version.

## 6. What does not move to the stack

Leave these in the project repo:

- **Domain skills** — anything that names your product's own nouns: its
  entities, pipelines, data sources, customer artifacts.
- **Eval and benchmark harnesses** — they are coupled to your data, your
  scorers, and your baselines. A general stack cannot hold a number that only
  means something against your corpus.
- **Project review gates** — a "prove the bug" reviewer scoped to your riskiest
  module. Point at it from `review_gate.skill_path` instead of moving it; the
  stack review skills will defer to it on the paths it claims.
- **Project hooks** — a post-edit gate that runs your suite is correctly
  project-local.

**Rule of thumb: a skill that names your product's nouns stays home.**

The test when you are unsure: try to write the skill using only `stack.yml`
keys. If it needs a key that does not exist, the split is wrong and the key
belongs in the schema. If it needs project prose that no key could carry, it is
a domain skill. Both answers are useful; guessing is not.

> **Worked example (OGUR).** The first consumer of this stack moved twelve
> skills and four role contracts out, and kept eight in — every one of the eight
> named a landscape, a pack, a source, or the engine. The full inventory, and
> what changed in each migrated file, is in
> [`../docs/MIGRATION-ogur.md`](../docs/MIGRATION-ogur.md). Read it as an
> example of applying the rule of thumb, not as a checklist for your repo.

## Optional Linear workflows

For existing tickets, `/next` checks your scope document, current Linear
blockers and open work for overlapping files. For a new feature, use
`/spec` for a verdict and `/linear-feature-intake` to record it.

For a whole new tracker roadmap, use
`/linear-roadmap-create <brief|spec|plan> [--team <team>] [--dry-run]`.
It creates or reuses projects, milestones, tickets, dependencies and a project
roadmap document. Every ticket, including documentation, decisions and release
gates, needs a reproducible eval contract with meaningful pass criteria and
retained evidence. Frontend tickets plan a localhost demo and/or screenshots,
with the eval, reproduction/capture steps, visible criteria and evidence
destination carried through implementation and PR review. Follow the
[frontend evidence contract](../docs/frontend-review-evidence.md).
Missing or stale visuals remain a completion gap. The bundled checker rejects
missing frontend review contracts and incomplete eval fields; semantic
quality and scope authority remain explicit reviews. The creator reconciles
necessary MVP scope and ADR changes, checks duplicates and verifies saved records.
`--dry-run` prepares the complete proposal without Linear writes. Creating the
roadmap grants no implementation or release authorization.

For two or three selected tickets, you can explicitly authorize the
Claude Desktop parent to [coordinate the batch](../tools/linear/orchestrate/SKILL.md)
through verified merges. It needs child messaging and resumption, plus
[deferred CI](../tools/github/pr-loop/references/deferred-ci.md) for projects
with CI. Selection and ordinary dispatch leave merge decisions with you.

## Verify, then delete the old copies

```bash
python3 <stack-root>/bin/check-stack  # run the stack's own gate
<stack-root>/bin/install --dry-run
<stack-root>/bin/install --host codex --dry-run
```

Then run one skill per tier you configured — one core skill, `/spec` or
`/triage` if `scope_doc` is set, one GitHub skill if identities are set — and
confirm each one reads your `stack.yml` rather than asking for a value you
already provided.

**Delete the project's own copies of migrated skills only after that.** Until
then they shadow the stack ones, so a stack skill that misbehaves costs you
nothing.

Next action: run step 1 and step 2, then set `gates.lint` and `gates.test` —
they are two lines and they unlock `/land` and `/health`, which are the two you
will run every day.
