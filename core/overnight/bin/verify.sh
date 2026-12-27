#!/usr/bin/env bash
# The runner supplies the pinned branch, parent, candidate, path policy and gates.
set -euo pipefail
branch=$1 parent=$2 head=$3 paths=$4
guard() {
  python3 - "$branch" "$parent" "$head" "$paths" <<'PY'
import fnmatch, json, os, subprocess, sys

branch, parent, head, paths = sys.argv[1:]
def git(*args):
    return subprocess.check_output(["git", *args])

if not branch.startswith("exp/") or git("branch", "--show-current").strip() != branch.encode():
    sys.exit("wrong experimental branch")
if git("rev-list", "--parents", "-1", "HEAD").decode().split() != [head, parent]:
    sys.exit("expected one new atomic commit on the pinned parent")
if git("status", "--porcelain", "-z", "--untracked-files=all", "--ignore-submodules=none"):
    sys.exit("dirty working tree")
changes = git("diff", "--no-renames", "--name-only", "-z", parent, head)
if not changes:
    sys.exit("empty commit")
for raw in changes.rstrip(b"\0").split(b"\0"):
    path = os.fsdecode(raw).casefold()
    for pattern in json.loads(paths):
        pattern = pattern.casefold().rstrip("/")
        if fnmatch.fnmatchcase(path, pattern) or path.startswith(pattern + "/"):
            sys.exit("forbidden path: " + os.fsdecode(raw))
PY
}
guard
# Check the worker checkout before importing anything. Only the fresh
# checkout of the submitted commit gets the two executable gates.
if [[ $# == 4 ]]; then exit 0; fi
lint=$5 verify=$6
printf '$ %s\n' "$lint"
bash -eo pipefail -c "$lint"
guard
printf '$ %s\n' "$verify"
bash -eo pipefail -c "$verify"
guard
