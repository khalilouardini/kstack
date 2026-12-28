"""Offline end-to-end tests with real Git and process boundaries."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

BIN = Path(__file__).resolve().parents[1] / "kstack-overnight"
STUB = r'''
import json, os, subprocess, sys
from pathlib import Path

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

engine = Path(sys.argv[0]).name
def reply(text):
    if engine == "claude":
        print(json.dumps(dict(type="result", subtype="success", is_error=False,
                              result=text, permission_denials=[])))
    elif engine == "agy":
        print(json.dumps(dict(status="SUCCESS", response=text)))
    else:
        print(text)
    sys.exit(0)

prompt = sys.argv[-1]
mode = os.environ.get("MODE", "")
assert not git("remote")
assert os.environ["OVERNIGHT_BUDGET_USD"] == "0"
assert "GITHUB_TOKEN" not in os.environ
if prompt.startswith("Smoke test"):
    reply("no" if mode == "bad-smoke" else "OVERNIGHT_OK")

feature = json.loads(prompt.split("Feature: ")[-1])
key = feature["id"]
assert prompt.startswith("TARGET FEATURE: " + key + "\n")
audit = "adversarial auditor" in prompt
with open(os.environ["CALLS"], "a") as out:
    print(engine, key, "audit" if audit else "work", file=out)
if mode == "wait":
    import time
    time.sleep(30)
if mode == "quota" or (audit and mode == "auth"):
    print("authentication failed" if audit else "quota exceeded", file=sys.stderr)
    sys.exit(3)
if mode == "quota-stderr":
    print("quota exceeded", file=sys.stderr)
    reply("partial output")
if audit:
    if mode == "silent":
        sys.exit(0)
    if mode == "tamper":
        Path(key).write_text("auditor edit")
    reject = mode == "reject" and feature["attempts"] == 1
    reply(json.dumps(dict(id=key, head="bad" if mode == "stale" else git("rev-parse", "HEAD"),
                          passes=not reject, findings=[key + ":1: wrong color"] if reject else [])))
if mode == "reject" and feature["attempts"] == 2:
    assert "wrong color" in Path(".overnight/audit_findings.md").read_text()
    assert Path(".overnight/previous.patch").is_file()
if mode == "forge":
    p = Path(".overnight/features.json")
    data = json.loads(p.read_text())
    data["features"][0].update(passes=True, status="passed")
    p.write_text(json.dumps(data))
if mode == "delete-plan":
    Path(".overnight/features.json").unlink()
if mode == "commit-link":
    link = Path(".deps")
    link.unlink()
    link.mkdir()
    (link / "tracked").touch()
    git("add", "-f", ".deps/tracked")
if mode == "branch":
    git("switch", "-qc", "main")
if mode == "ignored":
    Path(".overnight/worker-result").touch()
path = {"scope":"scope.md", "forbidden":"docs/sensitive.md"}.get(mode, key)
Path(path).parent.mkdir(exist_ok=True)
Path(path).write_text("candidate")
git("add", path)
git("commit", "-qm", "implement " + key)
if mode == "dirty":
    Path("extra").touch()
if mode == "auth-feature":
    reply("Added the handler.\nUnauthorized requests now return 401.\nRate limit: 10 requests.")
reply("done")
'''


class Overnight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.calls = home / "calls"
        self.calls.touch()
        self.env = dict(HOME=str(home), CALLS=str(self.calls), GITHUB_TOKEN="fake",
                        PATH=str(home) + os.pathsep + os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1")
        for name in ("claude", "codex", "agy"):
            exe = home / name
            exe.write_text("#!" + sys.executable + "\n" + STUB)
            exe.chmod(0o755)
        self.root = home / "source"
        self.root.mkdir()
        self.git("init", "-qb", "main")
        self.git("config", "--global", "user.email", "fixture@example.org")
        self.git("config", "--global", "user.name", "Fixture")
        self.config = dict(gates=dict(lint="echo lint-ok", test_full="make heavy"),
                           scope_doc="scope.md", overnight=dict(forbidden_paths=["docs/sens*.md"]))
        (self.root / ".agents").mkdir()
        (self.root / ".agents/stack.yml").write_text(json.dumps(self.config))
        (self.root / "scope.md").write_text("protected")
        (self.root / ".gitignore").write_text(".deps/\n")
        (self.root / ".git/info/exclude").write_text("/.overnight/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        work = home / "work tree"
        self.git("worktree", "add", "-qb", "exp/demo", str(work))
        self.root = work
        self.run_dir = work / ".overnight"
        self.run_dir.mkdir()
        (self.run_dir / "SPEC.md").write_text("Use offline fixtures.")
        self.stack()
        self.features = [dict(id=key, depends_on=["A"] if key == "B" else [],
                              passes=False, acceptance=["exists"], verify_cmd="echo verified-" + key)
                         for key in "ABC"]
        self.plan = self.run_dir / "features.json"
        self.write()

    def stack(self):
        sha = hashlib.sha256((self.root / ".agents/stack.yml").read_bytes()).hexdigest()
        (self.run_dir / "stack.json").write_text(json.dumps(dict(sha256=sha, stack=self.config)))

    def write(self):
        self.plan.write_text(json.dumps(dict(features=self.features)))

    def git(self, *args):
        return subprocess.check_output(["git", *args], env=self.env, cwd=self.root, text=True).strip()

    def runner(self, *args, mode="", ok=True):
        result = subprocess.run([str(BIN), *args], cwd=self.root, env=dict(self.env, MODE=mode),
                                text=True, capture_output=True, timeout=45)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout if ok else result.stderr

    def states(self):
        return json.loads(self.plan.read_text())["features"]

    def report(self):
        return (self.run_dir / "OVERNIGHT_REPORT.md").read_text()

    def test_partial_resume(self):
        self.features[0]["verify_cmd"] += " && test ! -e .overnight/worker-result && touch .overnight/example.png"
        self.write()
        self.assertIn("cd ", self.runner("--preflight"))
        self.runner("--max-iters", "1", mode="ignored", ok=False)
        self.assertEqual([f["passes"] for f in self.states()], [True, False, False])
        for token in ("max_iters", "verified-A", "example.png", "/land", "worktree remove"):
            self.assertIn(token, self.report())
        self.runner("--resume")
        self.assertTrue(all(f["passes"] for f in self.states()))
        self.assertEqual(self.git("rev-list", "--count", "main..HEAD"), "3")
        self.assertEqual(self.calls.read_text().count("A work"), 1)
        self.assertIn("implement C", self.report())

    def test_reject_before_audit(self):
        self.features[0]["max_attempts"] = 6
        self.features[0]["verify_cmd"] = "echo broken >&2; exit 7"
        self.write()
        self.runner("--preflight")
        for i, (mode, reason) in enumerate([("forge", "worker changed"), ("dirty", "dirty working"),
                                             ("forbidden", "forbidden path"), ("scope", "scope.md"),
                                             ("branch", "wrong experimental"), ("", "broken")]):
            with self.subTest(mode=mode):
                self.runner("--max-iters", "1", *(["--resume"] if i else []), mode=mode, ok=False)
                f = self.states()[0]
                self.assertFalse(f["passes"])
                self.assertIn(reason, f["reason"])
                self.assertEqual(f["status"], "blocked" if i == 5 else "needs_fix")
                self.assertNotIn("audit", self.calls.read_text())
                self.assertEqual(self.git("rev-parse", "HEAD"), self.git("rev-parse", "main"))
        self.runner("--resume", ok=False)
        self.assertEqual([f["status"] for f in self.states()], ["blocked", "blocked", "passed"])
        self.assertEqual(self.calls.read_text().count("A work"), 6)

    def test_cli_failures_preserve_attempts_and_audit(self):
        self.features[0]["max_attempts"] = 1
        self.write()
        self.runner("--preflight")
        self.runner(mode="quota", ok=False)
        self.assertEqual(self.states()[0]["attempts"], 0)
        self.assertEqual(self.calls.read_text().count("work"), 2)
        self.assertIn("quota exceeded", self.report())
        report = self.report()
        self.assertIn("--resume", self.runner(ok=False))
        self.assertEqual(self.report(), report)
        self.runner("--resume", mode="auth", ok=False)
        self.assertEqual(self.states()[0]["status"], "ready_for_audit")
        self.assertEqual(self.calls.read_text().count("audit"), 2)
        self.runner("--resume", "--max-iters", "1", ok=False)
        self.assertTrue(self.states()[0]["passes"])
        self.assertEqual(self.calls.read_text().count("work"), 3)

    def test_cli_diagnostics_are_separate_from_worker_summaries(self):
        self.runner("--preflight")
        self.runner(mode="quota-stderr", ok=False)
        self.assertIn("two consecutive CLI failures", self.report())
        self.assertEqual(self.states()[0]["attempts"], 0)
        self.runner("--resume", "--max-iters", "1", mode="auth-feature", ok=False)
        self.assertTrue(self.states()[0]["passes"])
        self.assertEqual(self.states()[0]["attempts"], 1)

    def test_missing_plan_and_tracked_fixture_reject_only_the_attempt(self):
        (self.root / ".deps").mkdir()
        self.plan.write_text(json.dumps(dict(features=self.features, links=[".deps"])))
        self.runner("--preflight")
        self.runner("--max-iters", "1", mode="delete-plan", ok=False)
        self.assertEqual(self.states()[0]["status"], "needs_fix")
        self.assertIn("worker changed features.json", self.report())
        self.runner("--resume", "--max-iters", "1", mode="commit-link", ok=False)
        self.assertEqual(self.states()[0]["status"], "needs_fix")
        self.assertIn("forbidden path: .deps/tracked", self.report())
        self.assertNotIn("audit", self.calls.read_text())
        self.assertFalse((self.root / ".deps/tracked").exists())

    def test_audit_must_return_valid_verdict_and_leave_code_untouched(self):
        self.runner("--preflight")
        for mode in ("silent", "tamper", "stale"):
            self.runner(*([] if mode == "silent" else ["--resume"]), mode=mode, ok=False)
            self.assertEqual(self.states()[0]["status"], "ready_for_audit")
            self.assertFalse((self.root / "A").exists())
        self.assertEqual(self.calls.read_text().count("work"), 1)

    def test_same_engine_retry(self):
        flags = ["--worker-engine", "antigravity", "--same-engine-audit"]
        self.runner("--preflight", *flags)
        self.runner("--max-iters", "2", *flags, mode="reject", ok=False)
        self.assertEqual(self.calls.read_text().splitlines(), ["agy A work", "agy A audit"] * 2)
        self.assertTrue(self.states()[0]["passes"])

    def test_directory_only_ignore_and_background_process_cleanup(self):
        (self.root / ".deps").mkdir()
        (self.root / ".deps/value").write_text("asset")
        marker = self.root.parent / "leaked"
        self.features[0]["verify_cmd"] = (
            'test "$(cat .deps/value)" = asset && echo fixture-ok\n'
            '(sleep 2 && touch "$HOME/leaked") &'
        )
        self.plan.write_text(json.dumps(dict(features=self.features, links=[".deps"])))
        self.runner("--preflight")
        self.runner("--max-iters", "1", ok=False)
        self.assertTrue(self.states()[0]["passes"])
        self.assertIn("fixture-ok", self.report())
        time.sleep(2.1)
        self.assertFalse(marker.exists())

    def test_refuses_changed_inputs_and_nonisolated_checkout(self):
        self.runner("--preflight")
        self.runner("--budget-usd", "1", ok=False)
        state = json.loads(self.plan.read_text())
        state["features"][0]["verify_cmd"] = "echo substituted"
        self.plan.write_text(json.dumps(state))
        self.assertIn("checkpoint", self.runner(ok=False))
        self.assertEqual(self.calls.read_text(), "")
        self.root = self.root.parent / "source"
        self.git("switch", "-qc", "exp/unlinked")
        (self.root / ".overnight").mkdir()
        self.assertIn("linked worktree", self.runner("--dry-run", ok=False))

    def test_interrupted_worker_resumes_without_double_charge(self):
        self.features[0]["max_attempts"] = 1
        self.write()
        self.runner("--preflight")
        with subprocess.Popen([str(BIN)], cwd=self.root, env=dict(self.env, MODE="wait"),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            for _ in range(200):
                if self.calls.read_text():
                    break
                time.sleep(0.05)
            proc.terminate()
            proc.communicate(timeout=10)
        self.assertIn("interrupted by signal", self.report())
        self.assertEqual(self.states()[0]["status"], "in_progress")
        self.runner("--resume", "--max-iters", "1", ok=False)
        self.assertTrue(self.states()[0]["passes"])
        self.assertEqual(self.states()[0]["attempts"], 1)

    def test_preflight_and_dry_run(self):
        before = self.plan.read_bytes()
        self.assertIn("codex", self.runner("--dry-run"))
        self.assertEqual(before, self.plan.read_bytes())
        self.runner("--preflight", mode="bad-smoke", ok=False)
        self.runner("--concurrency", "2", ok=False)
        self.runner("--worker-engine", "codex", "--auditor-engine", "codex", ok=False)
        self.features[0]["depends_on"] = ["B"]
        self.write()
        self.assertIn("precede", self.runner("--dry-run", ok=False))
        self.config["gates"]["lint"] = None
        self.stack()
        self.assertIn("gates.lint", self.runner("--dry-run", ok=False))
        self.git("switch", "-qc", "master")
        self.assertIn("exp/", self.runner("--dry-run", ok=False))
        self.assertEqual(self.calls.read_text(), "")
