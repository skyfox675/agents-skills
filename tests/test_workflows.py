"""Run the saved workflows with stand-in agents. Needs Node.js. Run with: make test"""
import json
import os
import re
import shutil
import subprocess
import unittest

from test_agents import AGENTS
from test_skills import ROOT, read

WORKFLOWS = os.path.join(ROOT, ".claude", "workflows")
SCRIPT = os.path.join(WORKFLOWS, "build-issues.js")

# The parts of Claude Code's workflow runtime that the script uses. `answers` maps an agent's label to
# what it returns, one entry per call; null stands for an agent that died.
RUNTIME = """
const [source, args, answers] = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const calls = []
let running = 0, most = 0
const agent = async (prompt, options) => {
  calls.push({ prompt, ...options })
  if (options.agentType.endsWith('implementer')) most = Math.max(most, ++running)
  await new Promise(done => setTimeout(done, 5))
  if (options.agentType.endsWith('implementer')) running--
  const answer = (answers[options.label] || []).shift()
  if (answer === 'throw') throw new Error('agent failed')
  return answer === undefined ? null : answer
}
const parallel = thunks => Promise.all(thunks.map(thunk => Promise.resolve().then(thunk).catch(() => null)))
const Async = Object.getPrototypeOf(async function () {}).constructor
new Async('agent', 'parallel', 'log', 'args', source.replace('export const meta', 'const meta'))(agent, parallel, () => {}, args)
  .then(result => console.log(JSON.stringify({ result, calls, most })), error => console.log(JSON.stringify({ error: error.message, calls })))
"""


def one(number, **more):
    return dict({"issue": "#%d" % number, "brief": "Build #%d." % number}, **more)


def opened(number):
    return {"state": "opened", "pr": "#%d" % (number + 100), "branch": "fix/%d" % number, "summary": "done"}


HOLDS, FAILS = {"holds": True, "problems": []}, {"holds": False, "problems": ["no test for members"]}


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class BuildIssues(unittest.TestCase):
    def run_script(self, args, answers=None):
        done = subprocess.run(["node", "-e", RUNTIME], input=json.dumps([read(SCRIPT), args, answers or {}]), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_builds_side_by_side_and_checks_each_pr(self):
        ran = self.run_script({"slots": 3, "agents": "agents-skills:", "issues": [one(12), one(13, model="opus", effort="xhigh"), one(14)]},
                              {"build #%d" % n: [opened(n)] for n in (12, 13, 14)} | {"check #%d" % n: [HOLDS] for n in (12, 13, 14)})
        self.assertEqual([(r["issue"], r["state"], r["pr"]) for r in ran["result"]],
                         [("#12", "opened", "#112"), ("#13", "opened", "#113"), ("#14", "opened", "#114")])
        self.assertEqual(ran["most"], 3)
        builds = {call["label"]: call for call in ran["calls"] if call["phase"] == "Build"}
        self.assertEqual({call["agentType"] for call in builds.values()}, {"agents-skills:implementer"})
        self.assertEqual((builds["build #13"]["model"], builds["build #13"]["effort"]), ("opus", "xhigh"))
        self.assertFalse({"model", "effort"} & set(builds["build #12"]), "else the agent's own file applies")
        self.assertTrue(builds["build #12"]["prompt"].startswith("Build #12."))

    def test_never_takes_more_issues_than_slots(self):
        ran = self.run_script({"slots": 2, "issues": [one(12), one(13), one(14)]})
        self.assertIn("3 issues but 2 slots", ran["error"])
        self.assertEqual(ran["calls"], [])

    def test_refuses_arguments_it_cannot_use(self):
        for args, reason in ((None, "slots"), ({"slots": "3", "issues": [one(12)]}, "slots"), ({"slots": 0, "issues": [one(12)]}, "slots"),
                             ({"slots": 3}, "issues"), ({"slots": 3, "issues": []}, "issues"), ({"slots": 3, "issues": [{"issue": "#12"}]}, "brief"),
                             ({"slots": 3, "issues": [one(12, issue="the dates")]}, "number"),
                             ({"slots": 3, "issues": [one(12), one(12, issue="12")]}, "twice")):
            ran = self.run_script(args)
            self.assertIn(reason, ran["error"], args)
            self.assertEqual(ran["calls"], [])
        self.assertIn("result", self.run_script(json.dumps({"slots": 1, "issues": [one(12, issue="LIB-12")]})))

    def test_repairs_a_pr_once(self):
        ran = self.run_script({"slots": 2, "issues": [one(12), one(13)]}, {
            "build #12": [opened(12)], "check #12": [FAILS, HOLDS], "repair #12": [{"state": "opened", "summary": "added the test"}],
            "build #13": [opened(13)], "check #13": [FAILS, FAILS], "repair #13": [opened(13)]})
        first, second = ran["result"]
        self.assertEqual((first["state"], first["pr"], first["summary"]), ("opened", "#112", "added the test"))
        self.assertEqual((second["state"], second["problems"]), ("opened, check it yourself", ["no test for members"]))
        repair = next(call for call in ran["calls"] if call["label"] == "repair #12")
        self.assertEqual(repair["agentType"], "pr-rescuer", "its slot is free again, so it can't be an implementer")
        for words in ("Build #12.", "PR #112", "no test for members", "no second PR"):
            self.assertIn(words, repair["prompt"])
        self.assertEqual(len(ran["calls"]), 8)

    def test_reports_every_issue_whatever_happens(self):
        ran = self.run_script({"slots": 6, "issues": [one(n) for n in range(1, 7)]}, {
            "build #1": [None], "build #2": [{"state": "failed", "summary": "the tests need a database"}],
            "build #3": [{"state": "question", "summary": "unclear", "question": "Do guests count? Yes or no; I'd say no."}],
            "build #4": ["throw"], "build #5": [opened(5)], "check #5": [None], "build #6": [{"state": "opened", "summary": "forgot the PR"}]})
        self.assertEqual([(r["issue"], r["state"]) for r in ran["result"]], [
            ("#1", "failed"), ("#2", "failed"), ("#3", "question"), ("#4", "failed"), ("#5", "opened, check it yourself"), ("#6", "failed")])
        self.assertIn("guests", ran["result"][2]["question"])
        self.assertEqual(ran["result"][4]["problems"], ["the check gave no answer"])


class Files(unittest.TestCase):
    def test_each_file_is_named_after_its_workflow(self):
        for name in os.listdir(WORKFLOWS):
            text = read(os.path.join(WORKFLOWS, name))
            self.assertTrue(text.startswith("export const meta = {\n"), "Claude Code reads meta as the first statement")
            self.assertEqual(re.search(r"name: '(.*)'", text).group(1) + ".js", name)
            self.assertIsNone(re.search(r"Date\.now|Math\.random|new Date\(\)", text), "these stop a run from being resumed")
            self.assertEqual(text, read(os.path.join(ROOT, "plugins", "agents-skills", "workflows", name)))

    def test_agents_and_results_exist_where_they_are_named(self):
        self.assertEqual(set(re.findall(r"agents \+ '([\w-]+)'", read(SCRIPT))), {"implementer", "verifier", "pr-rescuer"})
        text, skill = read(SCRIPT), read(os.path.join(ROOT, ".claude", "skills", "directing-projects", "SKILL.md"))
        for agent in re.findall(r"agents \+ '([\w-]+)'", text):
            self.assertTrue(os.path.exists(os.path.join(AGENTS, agent + ".md")), agent)
        for state in ("opened", "opened, check it yourself", "question", "failed"):
            self.assertIn("`%s`" % state, skill)
            self.assertIn("'%s'" % state, text)


if __name__ == "__main__":
    unittest.main()
