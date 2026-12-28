"""Tests for .claude/skills/orchestrating-slots/scripts/slots.py. Run with: make test

A stand-in `gh` keeps its issues and PRs in a JSON file, so nothing here reaches GitHub.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from test_skills import ROOT, read

SKILL = os.path.join(ROOT, ".claude", "skills", "orchestrating-slots")
SCRIPT = os.path.join(SKILL, "scripts", "slots.py")

FAKE = """#!%s
import json, os, sys
path, args = os.environ["GITHUB"], sys.argv[1:]
if os.environ.get("OFFLINE"):
    sys.exit("error connecting to api.github.com")
with open(path) as file:
    hub = json.load(file)
def value(flag):
    return args[args.index(flag) + 1] if flag in args else None
def comment(issue, login, body):
    issue["comments"].append({"author": {"login": login}, "body": body})
if args[:2] == ["api", "user"]:
    print("robin")
elif args[:2] == ["pr", "list"]:
    print(json.dumps([p for p in hub["pulls"] if p["author"] == value("--author")]))
elif args[:2] == ["issue", "list"]:
    print(json.dumps([i for i in hub["issues"] if i["state"] == "OPEN" and value("--assignee") in [a["login"] for a in i["assignees"]]
                      and value("--label") in [l["name"] for l in i["labels"]]]))
else:
    issue = next(i for i in hub["issues"] if str(i["number"]) == args[2])
    if args[1] == "view":
        print(json.dumps(issue))
    elif args[1] == "edit":
        gone = value("--remove-label")
        issue["labels"] = [l for l in issue["labels"] if l["name"] != gone]
        if value("--add-label"):
            issue["labels"].append({"name": value("--add-label")})
        issue["assignees"] = [a for a in issue["assignees"] if a["login"] != value("--remove-assignee")]
        if value("--add-assignee"):
            issue["assignees"].append({"login": value("--add-assignee")})
    elif args[1] == "comment":
        for login, body, *stranger in hub["rivals"].pop(str(issue["number"]), []):  # somebody else claims just before
            comment(issue, login, body)
            if not stranger:  # only a collaborator can be assigned
                issue["assignees"].append({"login": login})
        comment(issue, "robin", value("--body"))
    with open(path, "w") as file:
        json.dump(hub, file)
""" % sys.executable


def marker(login, branch, minutes_ago=0, extra=""):
    at = (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return "<!-- claude-lock: %soperator=%s worktree=/w branch=%s at=%s -->" % (extra, login, branch, at)


def issue(number, *labels, owner=None, comments=(), state="OPEN"):
    return {"number": number, "state": state, "labels": [{"name": name} for name in labels],
            "assignees": [{"login": owner}] if owner else [],
            "comments": [{"author": {"login": login}, "body": body} for login, body in comments]}


def claimed(number, branch):
    return issue(number, "agent-claimed", owner="robin", comments=[("robin", marker("robin", branch, 60))])


class Slots(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo, self.hub = os.path.join(folder.name, "library"), os.path.join(folder.name, "hub.json")
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        os.mkdir(os.path.join(folder.name, "bin"))
        fake = os.path.join(folder.name, "bin", "gh")
        with open(fake, "w") as file:
            file.write(FAKE)
        os.chmod(fake, 0o755)
        self.env = dict(os.environ, GITHUB=self.hub, HOME=folder.name, PATH=os.path.dirname(fake) + os.pathsep + os.environ["PATH"])
        self.github()

    def github(self, *issues, pulls=(), rivals=None):
        with open(self.hub, "w") as file:
            json.dump({"issues": issues, "pulls": pulls, "rivals": rivals or {}}, file)

    def slots(self, *arguments, code=0, script=SCRIPT, **env):
        done = subprocess.run([sys.executable, script, *arguments], cwd=self.repo, env=dict(self.env, **env), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(done.returncode, code, done.stdout)
        return done.stdout.strip()

    def now(self, number):
        found = next(one for one in json.loads(read(self.hub))["issues"] if one["number"] == number)
        return ([label["name"] for label in found["labels"]], [person["login"] for person in found["assignees"]],
                [comment["body"] for comment in found["comments"]])

    def test_counts_claims_without_a_pr(self):
        self.github(claimed(12, "fix/12"), claimed(13, "fix/13"), claimed(14, "fix/14"),
                    issue(15, "agent-claimed", owner="robin", comments=[("robin", "<!-- claude-lock: bundled_with=#12 operator=robin at=x -->")]),
                    issue(16, "agent-claimed", owner="sam", comments=[("sam", marker("sam", "fix/16"))]), issue(17),
                    pulls=[{"headRefName": "fix/13", "state": "OPEN", "author": "robin"},
                           {"headRefName": "fix/14", "state": "CLOSED", "author": "robin"}])
        self.assertEqual(self.slots(), "slots 3 (the default) · held 2: #12 #14 · free 1")

    def test_the_count_comes_from_this_computer_then_the_project(self):
        os.mkdir(os.path.join(self.repo, ".claude"))
        with open(os.path.join(self.repo, ".claude", "project-tools.json"), "w") as file:
            json.dump({"defaults": {"slot-count": "5"}}, file)
        self.assertIn("slots 5 (set by the project)", self.slots())
        self.assertEqual(self.slots("set", "8"), "slots 8 (set on this computer)")
        self.assertIn("free 8", self.slots())
        self.assertEqual(self.slots("reset"), "slots 5 (set by the project)")
        self.slots("reset")
        self.slots("set", "0", code=2)

    def test_claims_into_a_free_slot(self):
        self.github(issue(12, "blocked", "bug"))
        self.assertEqual(self.slots("claim", "12", "--branch", "fix/12-dates", "--worktree", "/my work/12", "--unblock"),
                         "claimed #12 on fix/12-dates · slots 3 (the default) · free 2")
        labels, owners, comments = self.now(12)
        self.assertEqual((labels, owners), (["bug", "agent-claimed"], ["robin"]))
        self.assertRegex(comments[0], r"<!-- claude-lock: operator=robin worktree=/my%20work/12 branch=fix/12-dates at=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ -->")
        self.assertIn("- worktree: `/my work/12`", comments[0])
        self.assertIn("held 1: #12", self.slots())
        self.assertIn("already claimed by you, on branch fix/12-dates", self.slots("claim", "12", "--branch", "x", code=1))

    def test_never_claims_beyond_the_slots(self):
        self.github(claimed(1, "a"), claimed(2, "b"), claimed(3, "c"), issue(12))
        self.assertIn("no free slot: 3 of 3 are held (#1 #2 #3)", self.slots("claim", "12", "--branch", "x", code=1))
        self.assertEqual(self.now(12), ([], [], []))

    def test_two_sessions_cannot_take_the_last_slot(self):
        self.github(claimed(1, "a"), claimed(2, "b"), issue(12), issue(13), issue(14))
        both = [subprocess.Popen([sys.executable, SCRIPT, "claim", str(number), "--branch", "fix/%d" % number], cwd=self.repo, env=self.env,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for number in (12, 13, 14)]
        for process in both:
            process.communicate()
        self.assertEqual(sorted(process.returncode for process in both), [0, 1, 1])
        self.assertIn("free 0", self.slots())

    def test_leaves_what_is_not_free(self):
        self.github(issue(12, "do-not-dispatch"), issue(13, owner="sam"), issue(14, "agent-claimed"), issue(15, state="CLOSED"))
        for number, reason in ((12, "operator's hold"), (13, "(sam)"), (14, "(someone)"), (15, "closed")):
            before = self.now(number)
            self.assertIn(reason, self.slots("claim", str(number), "--branch", "x", code=1))
            self.assertEqual(self.now(number), before)

    def test_backs_out_of_a_lost_race(self):
        self.github(issue(12), issue(13), issue(14), rivals={
            "12": [("sam", marker("sam", "s", 1))], "13": [("sam", marker("sam", "s", 60 * 48))],
            "14": [("sam", marker("sam", "s", 1)), ("sam", "Session lock released — PR #9 closed without merging.")]})
        self.assertIn("#12 went to sam", self.slots("claim", "12", "--branch", "x", code=1))
        labels, owners, comments = self.now(12)
        self.assertEqual((labels, owners), (["agent-claimed"], ["sam"]), "the label stays for the winner")
        self.assertIn("lost the claim race", comments[-1])
        self.slots("claim", "13", "--branch", "y")  # a stale lock is no race
        self.slots("claim", "14", "--branch", "z")  # nor is one that was released
        self.assertIn("held 2: #13 #14", self.slots())

    def test_a_stranger_cannot_fake_a_lock(self):
        """Anyone can comment on a public repo, also with somebody else's name in the marker."""
        fake = marker("robin", "fix/13", 5)
        mine = claimed(12, "fix/12")
        mine["comments"] += [{"author": {"login": "mallory"}, "body": fake},
                             {"author": {"login": "mallory"}, "body": "<!-- claude-lock: bundled_with=#1 operator=robin at=x -->"}]
        self.github(mine, issue(14), issue(15), pulls=[{"headRefName": "fix/13", "state": "OPEN", "author": "robin"}], rivals={
            "14": [("mallory", marker("mallory", "m", 5), "stranger")], "15": [("mallory", marker("sam", "m", 5), "stranger")]})
        self.assertIn("held 1: #12", self.slots(), "the slot is still taken")
        self.slots("claim", "14", "--branch", "fix/14")
        self.slots("claim", "15", "--branch", "fix/15")
        self.assertIn("held 3: #12 #14 #15", self.slots())

    def test_release(self):
        self.github(claimed(12, "fix/12"), claimed(13, "fix/13"), pulls=[{"headRefName": "fix/13", "state": "OPEN", "author": "robin"}])
        self.assertEqual(self.slots("release", "12", "--why", "the build failed twice."), "released #12")
        self.assertEqual(self.now(12)[:2], ([], []))
        self.assertEqual(self.now(12)[2][-1], "Session lock released — the build failed twice; issue remains open.")
        self.assertIn("nothing to give up", self.slots("release", "13", "--why", "x", code=1))

    def test_check(self):
        self.github(claimed(12, "fix/12"), claimed(13, "fix/13"), issue(14), pulls=[{"headRefName": "fix/13", "state": "OPEN", "author": "robin"}])
        self.slots("check", "#12", "13")
        self.assertIn("claim #14 first", self.slots("check", "12", "14", code=1))
        self.github(*[claimed(number, "b%d" % number) for number in (1, 2, 3, 4)])
        self.assertIn("4 slots are held and the repo allows 3", self.slots("check", code=1))
        self.github()
        self.assertIn("another tracker", self.slots("check", code=2))
        self.assertIn("error connecting", self.slots("check", "12", code=2, OFFLINE="1"))

    def test_uses_the_projects_own_names(self):
        os.mkdir(os.path.join(self.repo, ".claude"))
        with open(os.path.join(self.repo, ".claude", "project-tools.json"), "w") as file:
            json.dump({"defaults": {"claim-label": "bot-has-it", "lock-marker": "bot-lock:", "hold-label": "hands-off"}}, file)
        self.github(issue(12), issue(13, "hands-off"))
        self.slots("claim", "12", "--branch", "x")
        self.assertEqual(self.now(12)[0], ["bot-has-it"])
        self.assertIn("<!-- bot-lock: operator=robin", self.now(12)[2][0])
        self.slots("claim", "13", "--branch", "x", code=1)

    def test_refuses_text_that_would_break_the_lock(self):
        self.github(issue(12))
        for branch in ("a b", "a`b", "a-->b"):
            self.slots("claim", "12", "--branch", branch, code=2)
        self.assertEqual(self.now(12), ([], [], []))

    def test_writes_the_lock_that_the_locking_skill_describes(self):
        skill = read(os.path.join(ROOT, ".claude", "skills", "gh-issue-locking", "SKILL.md"))
        self.github(issue(12))
        self.slots("claim", "12", "--branch", "fix/12", "--worktree", "/w")
        for line in self.now(12)[2][0].splitlines():
            start = line.split("`")[0].split("operator=")[0].replace("claude-lock:", "<lock-marker>").split(" after ")[0].strip()
            self.assertIn(start, skill)

    def test_ships_with_the_plugin(self):
        copy = os.path.join(ROOT, "plugins", "agents-skills", "skills", "orchestrating-slots", "scripts", "slots.py")
        self.assertEqual(read(copy), read(SCRIPT))


if __name__ == "__main__":
    unittest.main()
