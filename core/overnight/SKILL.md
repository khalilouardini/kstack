---
name: overnight
version: 0.1.0
description: Build a scoped prototype unattended in an isolated experimental worktree, one feature and independent audit at a time. Use when asked to "build this overnight", "run an unattended local prototype", or "/overnight". (kstack)
---

# overnight

## When to invoke

Use `/overnight <brief> [flags]` for one repository and 3–8 independently
testable features. Prepare one local experiment. The human reviews
`.overnight/OVERNIGHT_REPORT.md` and the branch before choosing whether to
use `/land` or discard it.

### What this skill is NOT for

No production operations, remote writes, pushes, PRs, merges to shared
branches, Linear or GitHub actions. Use `/orchestrate` for authorized ticket
batches and `/pr-loop` for existing PRs. Refuse a brief that requires live
credentials, irreversible decisions, unattended approvals or prohibited tests.
Never weaken permissions to get an engine working.

## Phase 1 — interactive setup

1. Read the consuming project's `.agents/stack.yml`, AGENTS.md, CLAUDE.md,
   applicable directory and host rules, and any referenced scope contract.
   Require the tracked config and a nonempty `gates.lint`. If either is
   missing, name it and stop. Inspect `protected_branches`, `scope_doc`,
   `workspace_contract`, `overnight.forbidden_paths` and optional
   `overnight.setup_cmd`. No forge identity, tracker or CI key is needed.
   Check every command and its target against local restrictions. Refuse
   conflicts, secrets, paid services or heavy gates. Never select a full
   suite. Use only trusted repositories, commands and local host settings.
   Checks execute from the candidate commit. Include any test or lint
   scripts that must remain unchanged in `overnight.forbidden_paths`.
   The runner also protects configured `links` from tracked changes.
2. Choose a fresh lowercase kebab-case slug. Record the intended base SHA
   and verify that `exp/<slug>` is new, unprotected and not the default
   branch. Leave the original checkout unchanged. Substitute real values
   for the example slug. Stop on any error.

   ```bash
   set -e
   root=$(git rev-parse --show-toplevel)
   base=$(git rev-parse HEAD)
   slug=demo
   work="$root-overnight-$slug"
   git worktree add -b "exp/$slug" "$work" "$base"
   cd "$work"
   exclude=$(git rev-parse --git-path info/exclude)
   mkdir -p "$(dirname "$exclude")"
   grep -qxF '/.overnight/' "$exclude" || printf '\n/.overnight/\n' >> "$exclude"
   mkdir -m 700 .overnight
   git check-ignore .overnight/features.json
   ```

   The exclude file is shared across local worktrees. Refuse tracked
   `.overnight` files. Normalize the actual YAML with a safe loader once
   during setup. The Python runner checks the source digest at startup.
   On macOS use Ruby's standard library from the new worktree.

   ```bash
   ruby -ryaml -rjson -rdigest -e '
     s = File.binread(".agents/stack.yml")
     puts JSON.generate(sha256: Digest::SHA256.hexdigest(s), stack: YAML.safe_load(s))
   ' > .overnight/stack.json
   ```

   Else use an available safe YAML loader to emit the same JSON object
   with the raw file's SHA-256 and full parsed mapping. Inspect the output
   against the source. Never hand-parse YAML or guess omitted values.
3. Provision the new worktree once using the reviewed `overnight.setup_cmd`
   if configured, otherwise follow project instructions and lockfiles
   (for example `uv sync --frozen` or `npm ci`). Never share a writable
   environment with the original checkout. Optional fixtures must be
   read-only, nonsensitive and ignored. List the relative paths of ignored
   directories needed in scratch checkouts in `links`, e.g. `[".venv"]`.
   Check that symlinked dependencies work there. Do not link the source
   checkout, secret files or writable data. Stop on tracked or unignored
   changes. Use an isolated test account or offline environment without
   credentials for application, tracker and forge services.
4. Write `.overnight/SPEC.md`. Specify goals, non-goals, interfaces,
   fixtures, protected paths, project and host restrictions, per-feature
   proof and a reversible working default for **every** open decision.
   No questions, founder gates or follow-up approvals may remain.
   For billable integrations use offline fakes, require zero calls by
   default and test this with a failing transport spy. Only an explicit
   `--budget-usd AMOUNT` allows generating an opt-in paid path. Name the
   service, purpose, cumulative ceiling, persisted spend accounting and
   fail-closed behavior. Never spend during development or verification.
   Model CLI usage consumes the user's own quota separately.
5. Write `.overnight/features.json` using this shape. Replace each example
   with actual project commands. Order unique IDs topologically. Use 3–8
   entries, concrete acceptance checks, `passes: false` and positive
   `max_attempts` (default 3). The runner initializes attempts and status.
   Make each verify command exercise the requested behavior, including
   the zero-call test where applicable. Keep all checks local. Put any
   screenshots under `.overnight/` with distinct names. Keep server and
   Playwright descendants in the same process group, never daemonize.

   ```json
   {
     "links": [],
     "features": [
       {"id":"parse","depends_on":[],"passes":false,"max_attempts":3,
        "acceptance":["Reject an empty row with its line number"],"verify_cmd":"python3 -m unittest tests.test_parse"},
       {"id":"export","depends_on":["parse"],"passes":false,
        "acceptance":["Export valid rows in input order"],"verify_cmd":"python3 -m unittest tests.test_export"},
       {"id":"help","depends_on":[],"passes":false,
        "acceptance":["Show a working local example in --help"],"verify_cmd":"python3 -m unittest tests.test_help"}
     ]
   }
   ```

6. Require Python 3.9 or later, Git and Bash. Resolve `bin/kstack-overnight` from the physical stack root
   (`~/.kstack/current` on managed hosts). Run `--dry-run` to inspect the
   branch, path policy, engines and next feature without launching a model
   or changing state. If the user asked only for a dry run, stop there.
   Otherwise run `--preflight` with the exact launch flags. Require clean
   lint and an exact reply from a fresh process for each role. This uses
   CLI credits and tests login and output format. Commit permissions and
   project commands still need to work at execution time. Codex workers
   inherit host permissions. If the host cannot create a local commit,
   stop before launch. The read-only smoke test cannot prove write access.
   Print the single shell command emitted on success, with the absolute
   worktree and runner paths. Recommend Amphetamine or insert
   `caffeinate -dims` before the runner on macOS. Leave launch to the
   user unless they requested execution.

## Flags

- `--worker-engine claude|codex|antigravity` defaults to Claude.
  `--worker-model NAME` pins only the worker. `--worker-max-turns N`
  requires Claude. Other engines reject this option. All calls have a
  60-minute timeout. Antigravity uses `agy`.
- `--auditor-engine codex|claude|antigravity` pins an independent engine.
  Otherwise prefer the first other installed CLI in that order. If no
  independent CLI works, stop. Only explicit `--same-engine-audit`
  permits the same provider, always in a new process. No session resume,
  automatic account switching or fallback after failure.
- `--concurrency 1` is the only supported value. `--max-iters N` defaults
  to 24 iterations per invocation. One iteration handles one feature
  attempt or outstanding audit. `--budget-usd` defaults to 0.
- `--resume` continues a started run with the same engine, model, turn
  and budget flags. Do not edit the plan, config or spec after preflight.
  Prepare a new experiment if those inputs need to change.

## Phase 2 — unattended execution and handoff

The runner owns the state file and directory lock. It launches the
[coding worker](references/worker-prompt.md) in a disposable local clone
of the experimental branch without remotes. The worker must commit exactly
once. [verify.sh](bin/verify.sh) checks the branch, parent, clean tree
and protected paths. A fresh checkout of that commit repeats the checks
and runs lint and the feature command with a shared 30-minute timeout.
A clean result becomes `ready_for_audit`. The
[adversarial auditor](references/auditor-prompt.md) gets another clone.
Only its explicit verdict bound to feature and commit can authorize
a pass. The runner records the verdict, fast-forwards the experimental
worktree and marks the feature passed. No model writes canonical state.

Failed checks and concrete findings go to `.overnight/audit_findings.md`
and route to `needs_fix`. Exhaustion blocks the feature and its dependents.
Independent work continues. Two consecutive CLI failures stop without
charging failed coding launches against the cap. Missing or invalid verdicts,
audit edits, branch drift or inconsistent state stop immediately. Resume
restarts interrupted coding or rechecks a saved audit candidate. Review
the report, exact logs, screenshots and diff even on early exit. A nonzero
exit means incomplete work. Preserve evidence before removing the worktree.

**Enforcement limits.** Git checks and clone isolation protect what enters
the branch. The runner disables Git transports in children, removes common
credential variables and terminates child process groups on exit or signal.
Claude audit tools are limited to file reads and searches. Codex audit
requests read-only sandboxing. Antigravity read-only behavior, host policy,
no external side effects, suite selection and generated spending limits are
prompt-level beyond these checks and project tests. A same-user process
can access other paths, network or stored credentials. This is no OS
security boundary. If stronger isolation is required, use a restricted
host or refuse the run.
