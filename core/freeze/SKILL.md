---
name: freeze
version: 0.2.0
description: Restrict file edits to one directory, hook-enforced on Claude Code and configured Antigravity, prompt-level on Codex. Use when asked to "freeze edits", "restrict edits to <dir>", "only edit this folder", "lock the editing scope", or while debugging, to stop unrelated code being "fixed" along the way. Clear it with /unfreeze. (kstack)
hooks:
  PreToolUse:
    - matcher: "Edit"
      hooks:
        - type: command
          command: "bash \"$HOME/.claude/skills/freeze/bin/check-freeze.sh\""
          statusMessage: "Checking freeze boundary..."
    - matcher: "Write"
      hooks:
        - type: command
          command: "bash \"$HOME/.claude/skills/freeze/bin/check-freeze.sh\""
          statusMessage: "Checking freeze boundary..."
---

# freeze — restrict edits to one directory

## When to invoke

Work should touch exactly one directory and nothing else: debugging one module,
a scoped refactor, or any session where "while I was there I also fixed…" is the
failure you are guarding against. Invoke on "freeze", "restrict edits", "only
edit this folder", "lock down edits".

Not for guarding destructive shell commands — that is `/careful`. Run both when
you want the edit boundary and the command guard together.

## Set the boundary

1. **Get the directory.** If the user named one, use it. If not, ask which
   directory to restrict edits to — a typed path, not a multiple choice. Do not
   guess from the current working directory; a boundary the user did not choose
   is worse than none, because it reads as enforced.

2. **Resolve it to an absolute path** and confirm it exists:

   ```bash
   FREEZE_DIR=$(cd "<user-provided-path>" 2>/dev/null && pwd -P)
   echo "$FREEZE_DIR"
   ```

   Empty output means the directory does not exist — say so and stop, rather
   than writing a boundary nothing can ever match.

3. **Write it with a trailing slash** to the state file:

   ```bash
   FREEZE_DIR="${FREEZE_DIR%/}/"
   STATE_DIR="${KSTACK_STATE:-$HOME/.kstack}"
   mkdir -p "$STATE_DIR"
   printf '%s\n' "$FREEZE_DIR" > "$STATE_DIR/freeze-dir.txt"
   echo "Freeze boundary set: $FREEZE_DIR"
   ```

   `${KSTACK_STATE:-$HOME/.kstack}/freeze-dir.txt` is the contract between this
   procedure and `bin/check-freeze.sh`, which reads the identical expression.
   Never write the boundary anywhere else: a writer and a reader that disagree
   produce a boundary that is set, reported, and never enforced — and the
   failure is silent, in the direction that allows everything.

   The trailing `/` is what stops `/src` from matching `/src-old`.

4. **Tell the user** the boundary, the actual enforcement mechanism below,
   and that `/freeze` changes it and `/unfreeze` clears it. The state file is
   shared across sessions and hosts using the same state directory.

## What is enforced, and by what mechanism

**Hook-enforced on Claude Code.** The frontmatter registers `PreToolUse` hooks
on `Edit` and `Write`; the harness runs `bin/check-freeze.sh` before each call
and honors a `deny`. The model's cooperation is not part of the mechanism.

**Hook-enforced on Antigravity only with an active `kstack-freeze` registration.**
Use the workspace `.agents/hooks.json` bundle in [host support](../../hosts/HOSTS.md#hooks).
Manual installations can also use `bin/install --host antigravity --with-hooks`.
Verify the edit and write matcher in `/hooks`. Antigravity ignores skill
frontmatter hooks. Its user and workspace hooks **fail open** on crash,
timeout, nonzero exit or invalid protojson. Denial requires valid JSON and
exit 0, even when the input is corrupt.

**Prompt-level on Codex and unregistered Antigravity.** Check the boundary
before every edit and describe it as a request.

The guard covers file edit and write tools only. It leaves reads, searches
and shell writes unrestricted. A shell command can still write outside the
boundary.

## Fail-closed polarity

With an active boundary, the script **denies** an unreadable payload. No JSON parser on `PATH`, a payload that is
not valid JSON, or a missing helper file all produce `deny` with a reason. This
is the opposite of `/careful`, which asks in the same situations, and the
asymmetry is deliberate: careful gates a decision a human is about to make
anyway, while freeze asserts a boundary, and a boundary that fails open is not a
boundary.

Two edges resolve the other way, both correctly:

- A non-file tool without a path is allowed. Antigravity's `edit_file` and
  `write_file` must supply a usable path or the guard denies the edit.
- No state file at all means the boundary was never set — allowed. Absence of a
  boundary is not a boundary of zero size.

## Path resolution

Resolve relative paths against Antigravity's reported `cwd`. An empty `cwd`
means no workspace, so only absolute targets can be checked. An omitted
`cwd` uses the hook directory. Invalid directories and unresolved parent
traversal deny the edit. Double slashes are
squeezed, a trailing slash is dropped, and symlinks are resolved through the
**final** component (bounded at 40 hops, cycle-safe) on both the file and the
boundary. Resolving only the parent would let an in-boundary symlink whose
target sits outside the boundary pass the check while the write lands outside
it. A final component that does not exist yet — the normal case for a new file —
has nothing to follow, and parent resolution is the correct answer.

Boundaries containing spaces work: the state file is trimmed at its ends only,
never internally.

## Deactivate

`/unfreeze` deletes the shared state file. Registered hooks then allow edits
anywhere. Ending a session clears Claude Code's skill hook. Antigravity's
registration and the state file persist across sessions.
