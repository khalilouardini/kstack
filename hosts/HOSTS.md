# Host integration

## Managed installation on macOS

Use `bin/kstack-sync install` once, followed by `~/.kstack/bin/kstack-sync enable`.
This trusts the maintainer of GitHub main to supply code, including the
validation scripts run as your user. Requires Git with unattended access to
the origin, Python 3.10+ and Node for the complete gate. The per-user agent
`local.kstack.sync` runs on login and every 300 seconds while logged in.
It checks the upstream SHA, clones a changed main into staging, requires
fast-forward ancestry and a clean tree, runs `python3 bin/check-stack` and
checks main again. One symlink selects the validated release. Failed checks
leave the last working version available. Releases are retained locally.
Development branches and other Git worktrees are independent.

| Host | Personal skills | Personal instructions with `--share-instructions` |
|---|---|---|
| Claude Code | `~/.claude/skills` | `~/.claude/CLAUDE.md` |
| Codex | `~/.agents/skills` | `~/.codex/AGENTS.md` |
| Antigravity App and CLI | `~/.agents/skills` | `~/.gemini/AGENTS.md` |

Links resolve to one skill directory for each name. Roles and helper scripts
come from `~/.kstack/current`. Older releases use a managed `/update-stack`
adapter so a repair cannot run the old in-place procedure. Only Claude Code
uses the skill's hook frontmatter here. Other hosts get prompt-level guidance
and use their own tools and permissions. Existing host settings, including
disabled skills, remain in effect. Restart a session if it cached an old path.
Standalone Antigravity IDE and cloud environments require separate setup.

### Migration and maintenance

- If you installed Antigravity manually, review
  `bin/install --host antigravity --uninstall --dry-run` in the recorded
  checkout with the original configuration directory. To migrate, run it
  again without `--dry-run` and check for skipped entries. This removes
  the checkout's own links and hook registrations. The managed installer
  uses the shared skill directory and leaves Antigravity hooks unconfigured.
- To migrate a manual installation, pass `--adopt "$(cat ~/.kstack/stack-root)"`
  on install. Only exact Claude links and matching generated Codex pointers
  qualify. Custom files or conflicting names stop the migration.
- With `--share-instructions`, read the existing personal files first. Their
  combined text applies to all three hosts. Originals and adopted adapters
  move to a private directory under `~/.kstack/backups`. Edit the shared
  `~/.kstack/AGENTS.md` directly. Keep host-only permissions in host settings.
- `~/.kstack/bin/kstack-sync status` verifies the release and links and reports
  the last attempt. Counts describe installed files. Check the host UI for
  enabled skills. `sync` checks GitHub immediately and repairs missing links.
  Inspect `~/.kstack/last-sync.json`, `sync.log` and `failed-check.log` on failure.
- To pause across logins, use
  `launchctl bootout gui/$(id -u)/local.kstack.sync` and move
  `~/Library/LaunchAgents/local.kstack.sync.plist` outside LaunchAgents.
  Run `~/.kstack/bin/kstack-sync enable` to recreate it and resume.
- The controller at `~/.kstack/bin/kstack-sync` is installed separately from
  the skills. To upgrade the controller itself, review the new script and
  install it with `install -m 700 bin/kstack-sync ~/.kstack/bin/kstack-sync`.
  Keep a copy of the prior script until the next successful check.

## Manual installation for Claude Code, Codex and Antigravity

| | `claude` (Claude Code) | `codex` (Codex CLI) | `antigravity` (Google Antigravity / `agy`) |
|---|---|---|---|
| Installer output | `~/.claude/skills/<name>` | `${CODEX_HOME:-~/.codex}/skills/<name>/SKILL.md` | `${ANTIGRAVITY_CONFIG_DIR:-$HOME/.gemini/config}/skills/<name>` |
| Mechanism | **symlink** to canonical directory | **generated pointer file** | **symlink** to canonical directory |
| Body of the skill | live through link | read from canonical path | live through link |
| Frontmatter | `name`, `description`, `hooks:` | `name`, `description` | `name`, `description` for progressive disclosure |
| Kstack hook registration | skill frontmatter registers `PreToolUse` | none | native `PreToolUse` in `hooks.json` via `--with-hooks` or workspace configuration |
| Enforcement of `careful` / `freeze` | hook-enforced when active | **prompt-level** | **prompt-level** unless registered and active, then **hook-enforced** with fail-open execution errors |
| Tool vocabulary | `Read`, `Bash`, `Edit`, `Write` | name the capability | `run_command`, `read_file`, `edit_file`, `write_file` |
| Regeneration after an edit | none | regenerate on frontmatter change | none for skill edits, refresh changed hook registrations |

### Manual installers

**`claude`** — `bin/install` creates one symlink per skill from
`~/.claude/skills/<name>` to the canonical directory (`core/<name>/`,
`roles/<name>/`, `tools/<group>/<name>/`, `router/stack/`). Nothing is copied,
so editing a `SKILL.md` in this repo takes effect on the next invocation with no
build step. A skill's `bin/` scripts are reached *through* that symlink, which is
why every script resolves its own location with
`cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P` (CONVENTIONS §3) rather than
assuming a repo-relative path.

**`antigravity`** — `bin/install --host antigravity` uses the same live
symlinks and safeguards as Claude Code. `--force` can replace a symlink, never
a real directory or file. The global [skill directory](https://antigravity.google/docs/skills/)
defaults to `~/.gemini/config/skills`. Workspace skills remain under
`.agents/skills/<name>`. Set `ANTIGRAVITY_CONFIG_DIR` for a custom installation
and audit root, and verify the host actually loads that location. Check
`/skills` in the CLI. To opt into the global guards, add `--with-hooks`.
See [Hooks](#hooks) before enabling them.

**`codex`** — `bin/install --host codex` generates a pointer file at
`~/.codex/skills/<name>/SKILL.md`. A pointer is not a copy of the procedure: it
carries the frontmatter fields this host reads, plus one instruction to read the
canonical file at its absolute path and follow it top to bottom. That is the
whole file. Regenerate after changing a skill's **frontmatter**; the body needs
no regeneration because it was never duplicated.

The pointer layout is this installer's existing choice. Current
[Codex skill documentation](https://learn.chatgpt.com/docs/build-skills) lists
`.agents/skills` for repository discovery and `~/.agents/skills` for user skills,
and supports symlinked skill folders. Check the host's skill selector after
installation: writing a pointer under `~/.codex/skills` does not prove that every
host version discovers it. If needed, expose the generated directories through a
supported discovery location, preserving existing skills. Changing the installer
destination is a separate implementation change.

Project skills take precedence under kstack's routing policy. Codex can display
duplicate names, so explicitly select or read the project contract when both exist.

### Manual refresh after a merge

Invoke `/update-stack` to update the recorded root in
`${KSTACK_STATE:-$HOME/.kstack}/stack-root` from the remote default branch and
refresh installed adapters, retaining Antigravity hook opt-in. The canonical checkout must be
clean and able to fast-forward; local edits are preserved by stopping, never
stashed/reset automatically. `/update-stack --check` is read-only and labels
its remote-tracking evidence as potentially stale.

The read-only `core/update-stack/bin/installation-status` helper verifies every
expected Claude and Antigravity link, Antigravity hook entries when present,
Codex pointer targets and copied metadata,
root record and source SHA. It can scan explicit projects and immediate sibling
repos plus their registered worktrees for local skill copies. Global installation
status and project-local copies are separate results, with the scan boundary
reported. Neither it nor check-stack proves what an already-running agent has
loaded; ask that session to re-read a changed skill or restart if needed.

A global reinstall does not rewrite project configuration, remove local skills,
or activate an update schedule. Use the normal installer for all adapter writes.

## Independent CLI review

pr-loop runs in the implementation engine's session. Codex implementations call
Claude Code CLI for review, then Codex fixes; Claude implementations call Codex
CLI for review, then Claude fixes. The controller reads Codex's session ID or
Claude Code's child-session marker from its shell; missing, simultaneous, or
mismatched markers block before paid work. There is no recursive whole-loop
handoff. Posting accounts are verified per command and do not establish which
engine performed the work.

The shared contract is `tools/github/pr-loop/references/routing.md`. Its runner
uses a canonical absolute review skill path, exact PR/head, closed stdin, pinned
engine-specific model/effort, captured output and checked exit status. It checks
installed CLI help/auth and submitted GitHub review evidence. Host permissions
are inherited; unavailable CLI/auth or denied actions block without bypasses or
fallback self-review. The reviewer no-write boundary remains prompt-level.

## Optional batches in Claude Desktop

For two or three explicitly authorized `/next` tickets, the
[batch parent](../tools/linear/orchestrate/SKILL.md) must be able to verify,
message and resume the same child sessions. If these capabilities are
unavailable, stop the batch and report the missing capability. Standalone
selection, dispatch and cross-model review remain available under their own
requirements. The parent coordinates by prompt. No adapter installs a
background worker.

## Hooks

Claude Code reads a `hooks:` block in skill frontmatter and runs the named
command before every matching tool call, honoring the returned `deny` / `ask`
decision. That is how `core/careful` blocks `rm -rf /` and how `core/freeze`
blocks an `Edit` outside the boundary. Neither depends on the model choosing to
comply.

Antigravity ignores `hooks:` in skill frontmatter. It has [native hooks](https://antigravity.google/docs/hooks/?tab=cli)
for `PreToolUse`, `PostToolUse`, `Stop`, `SessionStart`, `PreInvocation` and
`PostInvocation`. Without active registration the guards are **prompt-level**.

- For a manual installation, `bin/install --host antigravity --with-hooks`
  merges two named entries in
  `~/.gemini/config/hooks.json` (or the configured root) atomically. It
  reserves `kstack-careful` for `run_command` and `kstack-freeze` for
  `edit_file|write_file`. Inspect with `--dry-run`. An ordinary install leaves
  hook configuration alone. `--uninstall` removes owned links and this
  checkout's hook bundle. A changed or foreign bundle is reported and left
  intact. A skipped install leaves the recorded stack root unchanged.
- For workspace hooks, run `python3 hosts/antigravity_hooks.py` from the
  checkout or `~/.kstack/current`. Review the [generated entries](antigravity_hooks.py)
  and merge them into the trusted workspace's `.agents/hooks.json`. The
  entries use Bash and absolute paths to the specific release. Regenerate
  them after changing releases. Managed installs already supply the skills.
  Inspect active hooks with `/hooks` in the CLI.
- Registered hooks run across sessions, including before invoking either skill.
  The command guard always checks matching calls. The edit guard checks a
  boundary shared by all sessions using the same `KSTACK_STATE` until
  `/unfreeze` clears it. Shell writes remain outside the edit guard.
- User and workspace hooks **fail open** on non-zero exit, timeout, crash
  or invalid output. Unlike [Claude Code](https://code.claude.com/docs/en/hooks),
  where exit 2 can block a tool call, Antigravity requires exit 0 and strict
  camelCase protojson, with no unknown keys. Return `{}` to defer to host
  policy, `{"decision":"deny","reason":"..."}` to block, or
  `{"decision":"ask","reason":"..."}` to request approval (subject to
  Always Allow). The adapter pins `KSTACK_HOOK_FORMAT=antigravity` so even
  unreadable input gets the right envelope. Claude uses nested
  `hookSpecificOutput.permissionDecision` instead.

Current [Codex hook documentation](https://learn.chatgpt.com/docs/hooks) includes
`PreToolUse` configured through `hooks.json`, config tables, or plugins. Kstack's
Codex installer only writes pointers and registers none of those hook sources.
Both skills therefore remain **prompt-level in this integration** unless a
separate, verified adapter installs equivalent guards. Host support alone is not
evidence that a particular guard is installed. References checked 27 October 2026.

Consequences, stated so nobody has to infer them:

1. **The generated Codex pointers do not install kstack's guards.** Today that
   affects `core/careful` and `core/freeze`. Check any separately configured
   integration before claiming hook enforcement.
2. **Change what you claim, not just what you do.** On `claude`: "the command was
   blocked by the guard." On `codex`: "I checked it against the careful list" —
   which is a different, weaker sentence, and the honest one.
3. **The enforcement label in CONVENTIONS §5 is per host, not per skill.** A
   skill labelled *hook-enforced* is hook-enforced on `claude` and prompt-level
   on `codex`. On `antigravity` verify that the matching hook is active.
4. **Tool-list enforcement is a separate mechanism from hooks.** Claude Code's
   agent definitions carry a `tools:` allowlist the harness enforces, which is
   what makes three of the four role contracts read-only by construction. A host
   without an equivalent allowlist gives you prompt-level refusal only — verify
   before claiming a role cannot write on that host. Do not assume hooks and
   tool lists degrade together; they are independent.

The investigation rule is prompt-level on every host. Its optional freeze
boundary is a separate guard. Do not label the whole debugging procedure as
hook-enforced because one optional step can register a hook.

## Tool names and phrasing

Claude Code exposes tools by name — `Read`, `Write`, `Edit`, `Grep`, `Glob`,
`Bash`, and a subagent dispatch tool. Codex and Antigravity expose different tool names.

**Canonical procedure text names the capability, not the harness's tool.** Write
"read the file", "run this command", "search the repo for", "dispatch the role
as a subagent". Those sentences execute correctly across hosts and need no
rewrite rule.

Three places a Claude tool name is legitimately required, and where each belongs:

| Requirement | Where it goes |
|---|---|
| A hook matcher (`matcher: "Bash"`) | skill frontmatter — already host-specific |
| A role's `tools:` allowlist | the project's `.claude/agents/<role>.md` adapter |
| A note that a step needs a shell because no read-only alternative exists | the adapter's host-specific notes section |

Never in the procedure body. A tool name in the body is a sentence that is
subtly wrong on another host, and the wrongness is invisible until
somebody runs it there.

## Frontmatter — which fields each host honors

| Field | `claude` | `codex` | `antigravity` | Notes |
|---|---|---|---|---|
| `name` | yes | yes | yes | invocation name; must match the directory name |
| `description` | yes — loaded every session | yes | yes — progressive disclosure | the routing surface. 1024-byte cap, target ≤500 (CONVENTIONS §3) |
| `version` | not read by the harness | not read by the harness | ignored | read by humans and by `bin/check-stack`. See below |
| `hooks:` | yes — registers `PreToolUse` | not copied into kstack pointers | ignored, use `hooks.json` | use an actual host hook configuration to register guards |
| `tools:` (role adapters) | yes — enforced allowlist | verify on the host | verify on the host | not a skill field; role adapters only |

This table covers fields kstack uses, not every field a host supports.
Verify additional host-specific metadata against that host's current schema.

## Adapters never restate procedure

A codex pointer file and a project's `.claude/agents/<role>.md` are both
adapters. An adapter contains exactly three things:

1. the frontmatter its host reads,
2. host-specific notes (which tools are available, what degrades here),
3. a pointer: read `<canonical path>` and follow it exactly.

It never contains the procedure. This is CONVENTIONS §4, and the reason is
specific: a second copy of a prompt drifts, and the drift stays invisible until
different hosts return different verdicts on the same PR — at which point neither
answer is trustworthy and there is no record of which copy is current.

If an adapter *needs* to say something the canonical file does not, that is a
signal the canonical file is missing a host-neutral way to say it, or that the
content belongs in the project's `role_appendix_dir`. It is never a reason to
paste the procedure into the adapter.

## `version` is the drift detector

Bump a skill's `version` on any behavior change (CONVENTIONS §3). It exists for
exactly one job: the `codex` pointer file carries a **copy** of the frontmatter,
so a version mismatch between

```
~/.codex/skills/<name>/SKILL.md      # generated pointer
<tier>/<name>/SKILL.md               # canonical
```

is the single observable signal that the generated copy is stale and must be
regenerated. `bin/check-stack` compares them — it reads every pointer carrying
the generated-by marker under `${CODEX_HOME:-~/.codex}/skills/` and fails on a
version that differs from canonical, or on a pointer with no version at all.
Without a version bump the comparison is vacuous and a stale pointer looks
identical to a fresh one.

An absent pointer tree is not a failure: it means Codex is not installed on this
machine, which is a supported state, not drift.

On `claude` and `antigravity` the symlink makes staleness structurally impossible, which is
exactly why the version field is easy to forget to bump — the host you develop
on never punishes you for it. Bump it anyway.

Two rules that keep the detector working:

- **Bump on behavior change, not on typo fixes.** A version that moves on every
  edit is noise and stops being read.
- **Never edit a generated pointer file by hand.** The next regeneration
  overwrites it, and until then different hosts run different instructions with
  matching version numbers — the one failure mode the field exists to catch.

## Adding another host

A host is a five-field tuple: install path, linking mechanism, frontmatter
fields honored, hook support, tool vocabulary. Write those five down in the
table at the top of this file **before** writing an installer branch, and write
down what degrades — without a verified hook adapter, that is at minimum
`core/careful` and `core/freeze` dropping to prompt-level.

A host whose degradations are undocumented will be claimed as equivalent to
`claude` by the next session that uses it. That claim is the failure this file
exists to prevent.
