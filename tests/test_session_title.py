"""Check the hook that titles a lane's session. Run with: make test"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from test_agents import AGENTS, source
from test_skills import ROOT

HOOKS = os.path.join(ROOT, ".claude", "hooks")
SCRIPT = os.path.join(HOOKS, "session-title.py")
LANES = {
    "fleet-operator": "🔄 Fleet-Operator: library",
    "dev-director": "🔄 Dev-Director: library",
    "pr-dispatcher": "🔄 PR-Dispatcher: library",
    "pr-checks": "🔄 PR-Checks: library",
    "pr-comments": "🔄 PR-Comments: library",
    "pr-cleanup": "🔄 PR-Cleanup: library",
    "ci-speed-hunter": "🔄 CI-Speed-Hunter: library",
    "ci-flake-hunter": "🔄 CI-Flake-Hunter: library",
    "branch-ff": "🔄 Branch-FF: library",
}


def title(command, agent, cwd, env=None, **session):
    call = dict(session, hook_event_name="SessionStart", source="startup", agent_type=agent, cwd=cwd)
    done = subprocess.run(command, input=json.dumps(call), universal_newlines=True, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return json.loads(done.stdout)["hookSpecificOutput"]["sessionTitle"] if done.stdout else None


class SessionTitle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.repo = os.path.join(cls.folder.name, "library")
        cls.worktree = os.path.join(cls.folder.name, "loan-dates")
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(git + ["init", "-q", cls.repo], check=True)
        subprocess.run(git + ["-C", cls.repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", "start"], check=True)
        subprocess.run(git + ["-C", cls.repo, "worktree", "add", "-q", cls.worktree], check=True, stderr=subprocess.DEVNULL)
        os.mkdir(os.path.join(cls.repo, "src"))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_each_lane(self):
        for agent, expected in LANES.items():
            self.assertEqual(title([sys.executable, SCRIPT], agent, self.repo), expected)

    def test_names_the_repo_from_anywhere_in_it(self):
        for folder in (self.worktree, os.path.join(self.repo, "src")):
            self.assertEqual(title([sys.executable, SCRIPT], "pr-checks", folder), LANES["pr-checks"])
        plain = os.path.join(self.folder.name, 'no "git" here')
        os.mkdir(plain)
        self.assertEqual(title([sys.executable, SCRIPT], "pr-checks", plain), '🔄 PR-Checks: no "git" here')

    def test_leaves_other_sessions_alone(self):
        self.assertIsNone(title([sys.executable, SCRIPT], "pr-checks", self.repo, session_title="mine"))
        for agent in ("scout", "another-plugin:pr-checks", "", None):
            self.assertIsNone(title([sys.executable, SCRIPT], agent, self.repo), agent)

    def test_plugin_hook_command(self):
        """Run the command from hooks.json as Claude Code would."""
        with open(os.path.join(HOOKS, "hooks.json")) as file:
            command = json.load(file)["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=os.path.join(ROOT, "plugins", "agents-skills"))
        for agent, expected in (("agents-skills:pr-checks", LANES["pr-checks"]), ("pr-checks", None), ("agents-skills:scout", None)):
            self.assertEqual(title(["sh", "-c", command], agent, self.repo, env), expected, agent)

    def test_wired_for_exactly_these_lanes(self):
        wired = {f[:-3] for f in os.listdir(AGENTS) if "session-title.py" in source(f[:-3])}
        self.assertEqual(wired, set(LANES))


if __name__ == "__main__":
    unittest.main()
