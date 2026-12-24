"""Tests for .claude/skills/directing-lanes/scripts/lanes.py. Run with: make test

A stand-in `claude` lists the sessions a test gives it and records how it was called.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_skills import ROOT, read

SCRIPT = os.path.join(ROOT, ".claude", "skills", "directing-lanes", "scripts", "lanes.py")

sys.dont_write_bytecode = True
loader = importlib.util.spec_from_file_location("lanes", SCRIPT)
lanes = importlib.util.module_from_spec(loader)
loader.loader.exec_module(lanes)

FAKE = """#!%s
import json, os, sys
if sys.argv[1] == "agents":
    print(os.environ["SESSIONS"])
elif os.environ.get("REFUSE"):
    sys.exit("Workspace not trusted.")
else:
    with open(os.environ["CALLS"], "a") as calls:
        calls.write(json.dumps([os.path.realpath(os.getcwd())] + sys.argv[1:]) + "\\n")
    print("backgrounded · 1a2b3c4d · name" if sys.argv[1] == "--bg" else "stopped " + sys.argv[2])
""" % sys.executable


class Lanes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = os.path.realpath(folder.name)
        self.repo, self.other = (os.path.join(self.folder, f, "library") for f in ("one", "two"))
        self.worktree = os.path.join(self.folder, "loan-dates")
        for repo in (self.repo, self.other):
            subprocess.run(["git", "init", "-q", repo], check=True)
        git = ["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(git + ["commit", "-q", "--no-verify", "--allow-empty", "-m", "start"], check=True)
        subprocess.run(git + ["worktree", "add", "-q", self.worktree], check=True, stderr=subprocess.DEVNULL)
        shutil.copytree(os.path.join(ROOT, ".claude", "agents"), os.path.join(self.repo, ".claude", "agents"))
        self.fake = os.path.join(self.folder, "bin", "claude")
        os.mkdir(os.path.dirname(self.fake))
        with open(self.fake, "w") as file:
            file.write(FAKE)
        os.chmod(self.fake, 0o755)
        self.calls = os.path.join(self.folder, "calls")

    def run_script(self, *arguments, sessions=(), script=SCRIPT, cwd=None, **env):
        env = dict(os.environ, SESSIONS=json.dumps(sessions), CALLS=self.calls, HOME=self.folder,
                   PATH=os.path.dirname(self.fake) + os.pathsep + os.environ["PATH"], **env)
        return subprocess.run([sys.executable, script, *arguments], cwd=cwd or self.repo, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)

    def called(self):
        return [json.loads(line) for line in read(self.calls).splitlines()] if os.path.exists(self.calls) else []

    def session(self, lane, state="working", **extra):
        return dict({"kind": "background", "id": "aaaa1111", "cwd": self.repo, "startedAt": 1, "pid": 7,
                     "state": state, "name": lanes.title(lane, self.repo)}, **extra)

    def test_starts_lanes_in_the_primary_checkout(self):
        done = self.run_script("start", "pr-checks", "branch-ff", "token-bleed-hunter=6h", "spec-refresh", "spec-init", cwd=self.worktree)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("pr-checks: started 1a2b3c4d", done.stdout)
        begin = [self.repo, "--bg", "--name"]
        self.assertEqual(self.called(), [
            begin + ["🔄 PR-Checks: library", "--agent", "pr-checks", "--effort", "high", "--autocompact", "200000"],  # loops by itself
            begin + ["🔄 Branch-FF: library", "--agent", "branch-ff", "--effort", "medium", "--autocompact", "100000", "/loop 15m start"],
            begin + ["🔄 Token-Bleed-Hunter: library", "--agent", "token-bleed-hunter", "--effort", "xhigh", "/loop 6h start"],
            begin + ["🔄 Spec-Refresh: library", "--model", "sonnet", "--effort", "medium",
                     "/loop 1d " + lanes.SPEC_PROMPTS["spec-refresh"] % ""],
            begin + ["🔄 Spec-Init: library", "--model", "sonnet", "--effort", "medium", "/spelunking-init-spec"]])

    def test_starts_a_plugins_lanes_by_their_full_name(self):
        """Claude Code ignores initialPrompt in a plugin's agents, so each one gets its loop here."""
        script = os.path.join(ROOT, "plugins", "agents-skills", "skills", "directing-lanes", "scripts", "lanes.py")
        self.run_script("start", "pr-checks", "spec-refresh", script=script)
        checks, spec = self.called()
        self.assertEqual(checks[4:], ["--agent", "agents-skills:pr-checks", "--effort", "high", "--autocompact", "200000", "/loop 5m start"])
        self.assertIn("/agents-skills:spelunking-refresh-spec", spec[-1])

    def test_never_starts_a_lane_twice(self):
        live = [self.session("pr-checks"), self.session("pr-comments", "blocked", waitingFor="permission prompt"),
                {"kind": "interactive", "cwd": self.worktree, "startedAt": 1, "pid": 8, "name": lanes.title("branch-ff", self.repo)}]
        done = self.run_script("start", "pr-checks", "pr-comments", "branch-ff", sessions=live)
        self.assertEqual(done.stdout.count("already"), 3, done.stdout)
        self.assertEqual(self.called(), [])

    def test_starts_a_lane_again_when_it_is_over_or_in_another_repo(self):
        for old in (self.session("pr-checks", "stopped", pid=None), self.session("pr-checks", "failed", pid=None),
                    self.session("pr-checks", "done"), self.session("pr-checks", pid=None), self.session("pr-checks", cwd=self.other)):
            self.assertIn("started", self.run_script("start", "pr-checks", sessions=[old]).stdout)
        self.assertEqual(len(self.called()), 5)

    def test_status(self):
        old = self.session("pr-checks", "failed", pid=None, id="old", startedAt=9)
        found = [old, self.session("pr-checks"), self.session("pr-comments", "blocked", waitingFor="input needed"),
                 self.session("pr-cleanup", "stopped", pid=None), self.session("branch-ff", cwd=self.other)]
        self.assertEqual(self.run_script("status", sessions=found).stdout.splitlines(), [
            "pr-checks: running  aaaa1111", "pr-comments: needs you (input needed)  aaaa1111", "pr-cleanup: stopped  aaaa1111"])
        self.assertIn("no lanes", self.run_script("status").stdout)

    def test_stop(self):
        found = [self.session("pr-checks"), {"kind": "interactive", "cwd": self.repo, "startedAt": 1, "name": lanes.title("branch-ff", self.repo)}]
        done = self.run_script("stop", "pr-checks", "branch-ff", "pr-cleanup", sessions=found)
        self.assertEqual(done.stdout.splitlines(), ["pr-checks: stopped aaaa1111", "branch-ff: running in a terminal; close it there",
                                                    "pr-cleanup: not running"])
        self.assertEqual([call[1:] for call in self.called()], [["stop", "aaaa1111"]])

    def test_refuses_what_it_cannot_do(self):
        for arguments, reason in ((["start", "pr-reviews"], "no lane called pr-reviews"), (["start", "branch-ff=soon"], "an interval looks like"),
                                  (["start", "pr-checks=10m"], "starts its own loop every 5m"), (["start"], "lanes.py status")):
            done = self.run_script(*arguments)
            self.assertNotEqual(done.returncode, 0, arguments)
            self.assertIn(reason, done.stdout)
        self.assertEqual(self.called(), [])
        os.remove(os.path.join(self.repo, ".claude", "agents", "deploy-watcher.md"))
        done = self.run_script("start", "deploy-watcher", "pr-cleanup")
        self.assertIn("deploy-watcher: NOT started: no agent file", done.stdout)
        self.assertIn("pr-cleanup: started", done.stdout, "one missing agent doesn't hold up the others")
        done = self.run_script("start", "pr-checks", REFUSE="1")
        self.assertIn("NOT started: Workspace not trusted.", done.stdout)
        self.assertEqual(done.returncode, 1)

    def test_sees_a_lane_someone_started_in_a_terminal(self):
        """Claude Code lists such a session under a name it made up."""
        for flags, seen in ((["--agent", "branch-ff"], True), (["--agent=agents-skills:branch-ff", "--effort", "medium"], True),
                            (["--agent", "branch-ff-notes"], False), ([], False)):
            process = subprocess.Popen([sys.executable, "-c", "input()", *flags], stdin=subprocess.PIPE)
            found = [{"kind": "interactive", "cwd": self.repo, "startedAt": 1, "pid": process.pid, "name": "quiet-otter"}]
            status = self.run_script("status", sessions=found).stdout
            process.communicate(b"\n")
            self.assertEqual("branch-ff: running in a terminal" in status, seen, flags)

    def test_lanes_match_the_agent_files_and_the_skill(self):
        titles = read(os.path.join(ROOT, ".claude", "hooks", "session-title.py"))
        table = dict(re.findall(r"^\| `([\w-]+)` \| (\d+ \w)", read(os.path.join(os.path.dirname(SCRIPT), "..", "SKILL.md")), re.M))
        for lane, (title, interval) in lanes.LANES.items():
            with self.subTest(lane=lane):
                self.assertEqual(table.get(lane), interval and "%s %s" % (interval[:-1], interval[-1]))
                self.assertIn(re.findall(r'"%s": "(.*)"' % lane, titles), ([title], []))
                if lane not in lanes.SPEC_PROMPTS:
                    own = lanes.settings(lane, ROOT, None).get("initialPrompt")
                    self.assertIn(own, (None, "/loop %s start" % interval))


if __name__ == "__main__":
    unittest.main()
