"""Write/read local observation records without participating in review decisions."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

STAGES = {
    "binding": "Preparing round",
    "queued": "Waiting for reviewer",
    "reviewing": "Reviewing",
    "reading": "Reading findings",
    "fixing": "Fixing findings",
    "checking_ci": "Checking CI",
    "clean": "Clean",
    "blocked": "Blocked",
    "exhausted": "Rounds exhausted",
}
TERMINAL = {"clean", "blocked", "exhausted"}


def state_root():
    return Path(os.environ.get("KSTACK_STATE") or Path.home() / ".kstack")


def directory(root, repo, number):
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repo) or ".." in repo.split("/"):
        raise ValueError("Expected owner/repo")
    if number < 1:
        raise ValueError("Expected a positive PR number")
    return root / "pr-loop" / "watch" / repo.casefold() / str(number)


def controller_stamp(pid):
    if type(pid) is not int or pid < 1:
        return None
    try:
        result = subprocess.run(["ps", "-p", str(pid), "-o", "lstart="], text=True,
                                capture_output=True, timeout=2, check=False)
        if result.stdout.strip():
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        os.kill(pid, 0)
    except OSError:
        return None
    # Some sandboxes allow process-existence checks but prohibit ps.
    return "pid-only"


def write_status(root, args):
    folder = directory(root, args.repo, args.pr)
    if not re.fullmatch(r"[a-f\d]{32}", args.run) or not re.fullmatch(r"[a-f\d]{40}", args.head):
        raise ValueError("Expected a run ID and full head SHA")
    if not 0 <= args.round <= args.max_rounds or args.max_rounds < 1:
        raise ValueError("Invalid round or round limit")
    stamp = controller_stamp(args.controller)
    if stamp is None:
        raise ValueError("Controller process is unavailable")
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / (args.run + ".json")
    previous = json.loads(path.read_text()) if path.exists() else {}
    if not isinstance(previous, dict) or (previous and (
            not isinstance(previous.get("stage"), str) or type(previous.get("round")) is not int)):
        raise ValueError("Invalid previous loop status")
    if previous and (previous["stage"] in TERMINAL or previous["controller"] != args.controller
                     or previous["controllerStamp"] != stamp or previous["round"] > args.round):
        raise ValueError("Invalid transition for this invocation")
    now = time.time()
    record = dict(repo=args.repo.casefold(), number=args.pr, head=args.head, stage=args.stage,
                  controller=args.controller, controllerStamp=stamp, round=args.round,
                  maxRounds=args.max_rounds, startedAt=previous.get("startedAt", now),
                  at=now, deferCi=args.defer_ci)
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as handle:
        json.dump(record, handle)
    os.replace(handle.name, path)


def runner_stage(args, stage):
    """Report actual reviewer queue/launch steps when a loop supplied context."""
    context = getattr(args, "watch_loop", None)
    if not context:
        return
    run, controller, round_number, max_rounds, deferred = context
    try:
        record = argparse.Namespace(repo=args.owner_repo, pr=args.pr, head=args.head, run=run,
                                    controller=int(controller), round=int(round_number),
                                    max_rounds=int(max_rounds), stage=stage, defer_ci=deferred == "true")
        write_status(state_root(), record)
    except (OSError, ValueError, KeyError) as exc:
        print(f"Could not publish local loop status: {exc}", file=sys.stderr)


def inspect(root, repo, number, head):
    runs = []
    for path in directory(root, repo, number).glob("*.json"):
        try:
            run = json.loads(path.read_text())
            if (run["repo"] == repo.casefold() and run["number"] == number and run["stage"] in STAGES
                    and isinstance(run["head"], str) and type(run["at"]) in (int, float)
                    and type(run["startedAt"]) in (int, float) and type(run["deferCi"]) is bool
                    and type(run["round"]) is int and type(run["maxRounds"]) is int):
                runs.append(run)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    for run in sorted(runs, key=lambda item: item["startedAt"], reverse=True):
        active = run["stage"] not in TERMINAL
        stamp = run.get("controllerStamp")
        if active and (not stamp or controller_stamp(run.get("controller")) != stamp
                       or (stamp == "pid-only" and time.time() - run["at"] > 3 * 3600)):
            if run["head"] == head:
                return dict(stage="Interrupted", round=run["round"], maxRounds=run["maxRounds"],
                            state="interrupted", at=run["at"], deferCi=run["deferCi"])
            continue
        if run["head"] == head:
            return dict(stage=STAGES[run["stage"]], round=run["round"], maxRounds=run["maxRounds"],
                        state="active" if active else run["stage"], at=run["at"], deferCi=run["deferCi"])
        if active:
            return dict(stage="Head changed", round=run["round"], maxRounds=run["maxRounds"],
                        state="stale", at=run["at"], deferCi=run["deferCi"])
        # A newer terminal report for an older head supersedes older runs.
        break
    return dict(stage="Unknown", state="unknown", round=None, maxRounds=None, deferCi=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", required=True, type=int)
    parser.add_argument("--run", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--controller", required=True, type=int)
    parser.add_argument("--round", required=True, type=int)
    parser.add_argument("--max-rounds", required=True, type=int)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--defer-ci", action="store_true")
    try:
        write_status(state_root(), parser.parse_args())
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Could not publish local loop status: {exc}\n")


if __name__ == "__main__":
    main()
