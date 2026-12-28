"""Tests for .claude/skills/directing-fleets/scripts/fleet.py. Run with: make test"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from test_lanes import FAKE, lanes
from test_skills import ROOT, read

SKILL = os.path.join(ROOT, ".claude", "skills", "directing-fleets")
SCRIPT = os.path.join(SKILL, "scripts", "fleet.py")
PLUGIN = os.path.join(ROOT, "plugins", "agents-skills", "skills", "directing-fleets", "scripts", "fleet.py")


class Fleet(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = os.path.realpath(folder.name)
        self.folder = os.path.join(self.home, "code")
        for repo in ("library-app", "library-web"):
            subprocess.run(["git", "init", "-q", self.repo(repo)], check=True)
            shutil.copytree(os.path.join(ROOT, ".claude", "agents"), os.path.join(self.repo(repo), ".claude", "agents"))
        os.mkdir(self.repo("notes"))
        fake = os.path.join(self.home, "bin", "claude")
        os.mkdir(os.path.dirname(fake))
        with open(fake, "w") as file:
            file.write(FAKE)
        os.chmod(fake, 0o755)
        self.calls = os.path.join(self.home, "calls")
        self.path = os.path.dirname(fake) + os.pathsep + os.environ["PATH"]

    def repo(self, name):
        return os.path.join(self.folder, name)

    def fleet(self, *arguments, sessions=(), script=SCRIPT, code=0, **env):
        env = dict(os.environ, SESSIONS=json.dumps(sessions), CALLS=self.calls, HOME=self.home, PATH=self.path, **env)
        done = subprocess.run([sys.executable, script, *arguments], cwd=self.folder, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(done.returncode, code, done.stdout)
        return done.stdout

    def called(self):
        return [json.loads(line) for line in read(self.calls).splitlines()] if os.path.exists(self.calls) else []

    def session(self, agent, repo, **extra):
        return dict({"kind": "background", "id": "aaaa1111", "cwd": self.repo(repo), "startedAt": time.time() * 1000, "pid": 7,
                     "state": "working", "name": lanes.title(agent, self.repo(repo))}, **extra)

    def test_keeps_the_list(self):
        self.assertIn("no directors yet", self.fleet("status"))
        self.fleet("add", "app", "library-app", "--owns", "the app and its API")
        self.fleet("add", "web", "library-web", "--say", "the PR lanes")
        self.assertEqual(json.loads(read(os.path.join(self.folder, ".claude", "fleet.json"))), {"directors": {
            "app": {"folder": "library-app", "owns": "the app and its API"}, "web": {"folder": "library-web", "say": "the PR lanes"}}})
        for arguments, reason in ((("add", "again", "library-app"), "app already has dev-director"), (("add", "x", "nowhere"), "there is no folder"),
                                  (("add", "all", "library-app"), "a name is one word"), (("add", "x", "library-app", "--agent", "p:q"), "without a plugin"),
                                  (("start", "docs"), "no director called docs; the fleet has app, web")):
            self.assertIn(reason, self.fleet(*arguments, code=1))
        self.fleet("add", "keys", "library-app", "--agent", "key-director")  # another area of the same repo
        self.fleet("remove", "web")
        self.assertEqual(list(json.loads(read(os.path.join(self.folder, ".claude", "fleet.json")))["directors"]), ["app", "keys"])
        self.assertEqual(self.called(), [])

    def test_starts_directors_in_their_repos(self):
        self.fleet("add", "app", "library-app")
        self.fleet("add", "web", "library-web", "--say", "the PR lanes")
        self.assertEqual(self.fleet("start", "all"), "app: started 1a2b3c4d\nweb: started 1a2b3c4d\n")
        flags = ["--agent", "dev-director", "--effort", "medium"]  # its own file already says "start"
        self.assertEqual(self.called(), [[self.repo("library-app"), "--bg", "--name", "🔄 Dev-Director: library-app", *flags],
                                         [self.repo("library-web"), "--bg", "--name", "🔄 Dev-Director: library-web", *flags, "the PR lanes"]])

    def test_starts_the_plugins_directors_by_their_full_name(self):
        shutil.rmtree(os.path.join(self.repo("library-app"), ".claude"))
        self.fleet("add", "app", "library-app", "--say", "the PR lanes", script=PLUGIN)
        self.fleet("add", "web", "library-web", script=PLUGIN)
        self.fleet("start", "all", script=PLUGIN)
        app, web = self.called()
        self.assertEqual(app[4:], ["--agent", "agents-skills:dev-director", "--effort", "medium", "start the PR lanes"])
        self.assertEqual(web[4:], ["--agent", "dev-director", "--effort", "medium"], "the repo's own agent comes first")

    def test_starts_a_director_of_your_own(self):
        os.makedirs(os.path.join(self.home, ".claude", "agents"))
        with open(os.path.join(self.home, ".claude", "agents", "handbook-director.md"), "w") as file:
            file.write("---\nname: handbook-director\neffort: high\nautoCompactWindow: 200000\n---\nx\n")
        self.fleet("add", "handbook", "notes", "--agent", "handbook-director")
        self.fleet("add", "missing", "notes", "--agent", "other-director")
        done = self.fleet("start", "all", script=PLUGIN, code=1)
        self.assertIn("missing: NOT started: no agent called other-director", done)
        self.assertEqual(self.called(), [[self.repo("notes"), "--bg", "--name", "🔄 Handbook-Director: notes", "--agent", "handbook-director",
                                          "--effort", "high", "--autocompact", "200000", "start"]])

    def test_no_field_can_become_an_option_of_claude(self):
        """Else "say": "--dangerously-skip-permissions" would start a director without permission checks."""
        flag, folder = "--dangerously-skip-permissions", self.repo("library-app")
        with open(os.path.join(folder, ".claude", "agents", flag + ".md"), "w") as file:
            file.write("---\nname: x\n---\nx\n")
        os.makedirs(os.path.join(self.folder, ".claude"))
        for field, value in (("say", flag), ("say", "  -p x"), ("say", [flag]), ("agent", flag), ("agent", "../agents/dev-director"), ("agent", 3)):
            with open(os.path.join(self.folder, ".claude", "fleet.json"), "w") as file:
                json.dump({"directors": {"app": {"folder": "library-app", field: value}}}, file)
            for script in (SCRIPT, PLUGIN):
                self.assertIn("app: NOT started: " + field, self.fleet("start", "app", script=script, code=1), value)
        self.fleet("remove", "app")
        self.assertIn("say", self.fleet("add", "app", "library-app", "--say=" + flag, code=1))
        self.assertIn("agent", self.fleet("add", "app", "library-app", "--agent=" + flag, code=1))
        self.assertEqual(self.called(), [])

    def test_never_starts_a_director_twice(self):
        """One that has nothing to do is listed as done, and still answers."""
        self.fleet("add", "app", "library-app")
        for up in ({}, {"state": "done", "status": "idle"}, {"state": "blocked", "waitingFor": "input needed"},
                   {"kind": "interactive", "state": None}):
            self.assertIn("app: already up", self.fleet("start", "app", sessions=[self.session("dev-director", "library-app", **up)]))
        self.assertEqual(self.called(), [])
        for over in ({"state": "done", "pid": None}, {"state": "stopped", "pid": None}, {"cwd": self.repo("library-web")}):
            self.assertIn("app: started", self.fleet("start", "app", sessions=[self.session("dev-director", "library-app", **over)]))

    def test_status_shows_directors_and_their_lanes(self):
        self.fleet("add", "app", "library-app", "--owns", "the app")
        self.fleet("add", "web", "library-web")
        old = (time.time() - 9 * 86400) * 1000
        found = [self.session("dev-director", "library-app", state="blocked", waitingFor="input needed", startedAt=old),
                 self.session("pr-checks", "library-app", id="bbbb2222"), self.session("pr-checks", "library-web", id="cccc3333", state="failed", pid=None)]
        self.assertEqual(self.fleet("status", sessions=found).splitlines(), [
            "app: needs you (input needed), 9 days old  aaaa1111", "  dev-director in %s · the app" % self.repo("library-app"),
            "  write to: 🔄 Dev-Director: library-app", "  pr-checks: running  bbbb2222",
            "web: not started  ", "  dev-director in " + self.repo("library-web"), "  pr-checks: failed  cccc3333"])
        self.assertIn("app: up, waiting for work  aaaa1111", self.fleet("status", sessions=[self.session("dev-director", "library-app", state="done")]))

    def test_stop(self):
        self.fleet("add", "app", "library-app")
        self.fleet("add", "web", "library-web")
        found = [self.session("dev-director", "library-app", state="done"), self.session("dev-director", "library-web", kind="interactive")]
        self.assertEqual(self.fleet("stop", "all", sessions=found), "app: stopped aaaa1111\nweb: running in a terminal; close it there\n")
        self.assertEqual([call[1:] for call in self.called()], [["stop", "aaaa1111"]])

    def test_passes_on_why_a_start_failed(self):
        self.fleet("add", "app", "library-app")
        self.assertIn("app: NOT started: Workspace not trusted.", self.fleet("start", "app", REFUSE="1", code=1))
        with open(os.path.join(self.folder, ".claude", "fleet.json"), "w") as file:
            file.write('{"directors": {"app": "library-app"}}')
        self.assertIn("must look like", self.fleet("status", code=1))

    def test_the_template_is_a_working_director(self):
        template = read(os.path.join(SKILL, "references", "director-template.md"))
        agent = template.split("```markdown\n")[1].split("```")[0]
        director = read(os.path.join(ROOT, ".claude", "agents", "dev-director.md"))
        tools = {tool for text in (agent, director) for tool in [next(line for line in text.splitlines() if line.startswith("tools: "))]}
        self.assertEqual(len(tools), 1, "a director of your own needs the same tools as dev-director")
        self.assertIn("name: handbook-director\n", agent)
        for skill in ("directing-projects",):
            self.assertIn("`%s`" % skill, agent)
            self.assertTrue(os.path.exists(os.path.join(ROOT, ".claude", "skills", skill, "SKILL.md")))


if __name__ == "__main__":
    unittest.main()
