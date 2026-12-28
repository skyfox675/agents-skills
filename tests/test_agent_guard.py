"""Check the hook that stops an agent from breaking its own hard rules. Run with: make test"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, ".claude", "hooks", "agent-guard.py")

spec = importlib.util.spec_from_file_location("agent_guard", SCRIPT)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

HEREDOC = """git commit -F - <<'EOF'
docs: explain why git push --force is banned
git push --force
don't use --no-verify
EOF
git push -u origin fix/loan-dates"""

BLOCKED = {
    "pr-checks": [
        "git commit --no-verify -m 'fix: loan dates'",
        "git commit -nm 'fix: loan dates'",
        "git commit -an -m 'fix: loan dates'",
        "git push --no-verify",
        "git push --force origin fix/loan-dates",
        "git push -f",
        "git push -uf origin fix/loan-dates",
        "git push origin +fix/loan-dates",
        "git push --force-with-lease --force",
        "git -C ../library push --force",
        "git -c user.name=x push --force",
        "cd ../library && git push --force",
        "make check; git push --force 2>&1 | tail -5",
        "GIT_TRACE=1 git push --force",
        "mise exec -- git push --force",
        "bash -lc 'nvm use && git push --force'",
        "eval \"git push --force\"",
        "OUT=$(git push --force)",
        "OUT=\"$(git push --force)\"",
        "git add . && \\\n  git push --force",
        "# don't stop here\ngit push --force",
        "gh pr merge 12 --admin --squash",
        "gh -R library/loans pr merge 12 --admin",
        HEREDOC + " --force",
        "git commit -m ';' --no-verify",
        "git commit -m \"a && b\" --no-verify",
        "git push origin main &> push.log --force",
        "echo `git push --force`",
        "echo \"done: `git push --force`\"",
        "echo $(basename $(git push --force))",
        "(cd ../library; git push --force)",
        "echo \"$((git push --force); echo done)\"",
        "if git push --force; then echo done; fi",
        "bash <<'EOF'\ngit push --force\nEOF",
        "git status # it's fine\ngit push --force",
        "gh pr -R library/loans merge 12 --admin",
        "echo a\u00a0b; git push --force",
        "echo $'it\\'s'; git push --force",
        "cat <<\\EOF\nit's\nEOF\ngit push --force",
        "echo 'unclosed\ngit push --force",
        "bash -c $'cd ../library\\ngit push --force'",
        "git push $'\\x2d-force'",
        "bash <<'EOF'\ngit push --force\necho 'unclosed\nEOF",
        "gh pr merge 12 --admin=true",
    ],
    "implementer": ["git reset --hard origin/main", "git rebase -i HEAD~3", "git push --force"],
    "deploy-watcher": ["git revert abc123", "gh pr revert 12"],
    "branch-ff": [
        "git pull", "git pull --rebase", "git pull -r --ff-only", "git -C /repo stash", "git reset --hard",
        "git checkout -f", "git clean -fd", "git merge origin/main", "git push", "git switch main",
    ],
    "reviewer": [
        "gh pr review 12 --approve", "gh pr review 12 -a -b 'fine'", "git push", "git commit -m x",
        "gh api repos/library/loans/pulls/12/reviews -f event=APPROVE",
        "gh api repos/library/loans/pulls/12/reviews -fevent=APPROVE",
        "gh api graphql -f query='mutation{addPullRequestReview(input:{event:APPROVE}){id}}'",
        "gh pr -R library/loans review 12 --approve",
        "gh pr review 12 --approve=true",
    ],
    "fleet-operator": ["git commit -m x", "gh pr merge 12"],
    "project-lead": ["git push", "gh pr create --fill", "gh pr merge 12 --auto"],
    "dev-director": [
        "git commit -m x", "git push", "gh pr create --fill", "gh pr merge 12 --auto", "gh issue create --title x",
    ],
    "diagnostician": [
        "aws secretsmanager get-secret-value --secret-id loans",
        "aws ssm get-parameter --name /loans/key --with-decryption",
        "aws --with-decryption ssm get-parameter --name /loans/key",
        "aws ssm --with-decryption get-parameter --name /loans/key",
        "aws ssm get-parameters --cli-input-json file://in.json",
        "aws configure get aws_secret_access_key",
        "aws sts get-session-token",
        "aws ecr get-login-password --region us-east-1",
        "aws redshift get-cluster-credentials-with-iam --cluster-identifier loans",
        "aws ec2 get-password-data --instance-id i-1",
        "aws lambda invoke --function-name loans out.json",
        "aws --region us-east-1 s3 rm s3://loans/a.txt",
        "aws ec2 --region us-east-1 stop-instances --instance-ids i-1",
        "gh pr create --fill",
    ],
}

ALLOWED = {
    "pr-checks": [
        "git push --force-with-lease origin fix/loan-dates",
        "git push --force-with-lease=fix/loan-dates --force-if-includes",
        "git push -n",
        "git push -o ci.skip=false origin fix/loan-dates",
        "git push -u origin fix/loan-dates",
        "git commit -m 'never use --no-verify or git push --force'",
        "git commit -m --no-verify",
        "git commit -mnew",
        "git commit -am 'fix: renew a loan'",
        "git merge -n origin/main",
        "git revert abc123",
        "git log -n 5 --no-merges",
        "git fetch --force origin main",
        "gh pr merge 12 --auto --squash",
        "gh pr merge 12 --disable-auto",
        "gh pr comment 12 --body 'do not merge with --admin'",
        "echo git push --force",
        "grep -rn 'git push --force' docs",
        "rm -f out.txt && git push",
        "git status > --force",
        "git commit -m 'one; git push --force'",
        "git commit -m \"$(cat <<'EOF'\ndon't git push --force\nEOF\n)\"",
        "git push # --force",
        "cat <<EOF > notes.md\ngit push --force\nEOF",
        "echo $((1 + 2)) && git push",
        "gh api graphql -f query='query{reviews(states:APPROVED){id}}'",
        "it's not a command (",
        "",
        HEREDOC,
    ],
    "implementer": ["git reset --soft HEAD~1", "git rebase origin/main", "git rebase --continue"],
    "deploy-watcher": ["git log --grep revert", "gh pr create --title 'fix: revert the loan limit change'"],
    "branch-ff": [
        "PRIMARY=\"$(dirname \"$(git rev-parse --path-format=absolute --git-common-dir)\")\"\n"
        "LC_ALL=C git -C \"$PRIMARY\" pull --ff-only --no-stat origin main 2>&1",
        "git fetch origin", "git merge-base HEAD origin/main", "git log --oneline origin/main..HEAD",
    ],
    "reviewer": [
        "gh pr review 12 --comment --body 'a -a flag is missing'", "gh pr review 12 --request-changes -b '-a'",
        "gh pr diff 12", "git diff origin/main...HEAD",
    ],
    "project-lead": ["gh issue view 12", "gh issue edit 12 --remove-label blocked", "git -C /w status", "gh pr view 13"],
    "dev-director": [
        "gh issue view 12", "gh pr list", "gh issue comment 12 --body 'Yes, for members too.'",
        "gh issue edit 12 --remove-label blocked", "git status",
    ],
    "diagnostician": [
        "aws sts get-caller-identity", "aws --profile loans logs tail /loans --since 1h",
        "aws logs filter-log-events --log-group-name loans --start-time 1", "aws logs start-query --log-group-name loans",
        "aws cloudtrail lookup-events --max-results 5", "aws s3 ls s3://loans",
        "aws configure get region", "aws iam get-account-password-policy", "aws lambda get-function --function-name loans",
        "aws secretsmanager describe-secret --secret-id loans", "aws ssm get-parameter --name /loans/limit",
    ],
    "pr-dispatcher": ["git push --force"],
    "some-other-agent": ["git push --force"],
    "": ["git push --force"],
}


def run(agent, tool, tool_input, *args):
    call = {"agent_type": agent, "tool_name": tool, "tool_input": tool_input}
    return subprocess.run([sys.executable, SCRIPT] + list(args), input=json.dumps(call), text=True, capture_output=True)


class AgentGuard(unittest.TestCase):
    def test_blocks(self):
        for agent, commands in BLOCKED.items():
            for command in commands:
                with self.subTest(agent=agent, command=command):
                    self.assertTrue(guard.problem(agent, "Bash", {"command": command}))

    def test_allows(self):
        for agent, commands in ALLOWED.items():
            for command in commands:
                with self.subTest(agent=agent, command=command):
                    self.assertIsNone(guard.problem(agent, "Bash", {"command": command}))

    def test_directors_do_not_start_implementers(self):
        for agent in ("dev-director", "fleet-operator", "implementer"):
            for tool in ("Agent", "Task"):
                self.assertTrue(guard.problem(agent, tool, {"subagent_type": "agents-skills:implementer", "prompt": "x"}), agent)
            self.assertIsNone(guard.problem(agent, "Agent", {"subagent_type": "scout", "prompt": "x"}), agent)
        self.assertIsNone(guard.problem("pr-checks", "Agent", {"subagent_type": "pr-rescuer", "prompt": "x"}))
        self.assertTrue(guard.problem("dev-director", "Workflow", {"script": "agent('x', {agentType: 'implementer'})"}))
        self.assertIsNone(guard.problem("dev-director", "Workflow", {"script": "agent('look')"}))
        self.assertIsNone(guard.problem("dev-director", "Workflow", {"name": "deep-research", "args": "x"}))
        self.assertIsNone(guard.problem("some-other-agent", "Agent", {"subagent_type": "implementer"}))

    def test_no_implementer_without_a_slot(self):
        """slots.py says yes (0), no (1), or that it can't tell (2)."""
        build = {"name": "agents-skills:build-issues", "args": {"slots": 2, "issues": [{"issue": "#12"}, {"issue": "13"}]}}
        lead = {"subagent_type": "implementer", "prompt": "Run `gh issue view 12 --comments`. Then #99."}
        with tempfile.TemporaryDirectory() as folder:
            script, asked = os.path.join(folder, "slots.py"), os.path.join(folder, "asked")
            with unittest.mock.patch.object(guard, "SLOTS", script):
                self.assertIsNone(guard.problem("project-lead", "Agent", lead), "without slots.py nothing is known")
                for code, blocked in ((0, False), (1, True), (2, False)):
                    with open(script, "w") as file:
                        file.write("import sys; open(%r, 'w').write(' '.join(sys.argv[1:])); print('4 slots are held', file=sys.stderr); sys.exit(%d)" % (asked, code))
                    for agent, tool, call, question in (
                            ("dev-director", "Workflow", build, "check 12 13"), ("project-lead", "Agent", lead, "check 12"),
                            ("pr-dispatcher", "Agent", lead, "check 12"), ("pr-dispatcher", "Agent", dict(lead, prompt="LIB-4"), "check"),
                            ("dev-director", "Workflow", dict(build, args=json.dumps(build["args"])), "check 12 13")):
                        reason = guard.problem(agent, tool, call)
                        self.assertEqual(bool(reason), blocked, (agent, code))
                        self.assertIn("4 slots are held" if blocked else "None", str(reason))
                        with open(asked) as file:
                            self.assertEqual(file.read(), question)
                jira = {"name": "build-issues", "args": {"slots": 1, "issues": [{"issue": "LIB-12"}]}}
                with open(script, "w") as file:
                    file.write("raise SystemExit(1)")
                self.assertIsNone(guard.problem("dev-director", "Workflow", jira))
        for args in (None, {}, {"issues": 3}, "not json"):
            self.assertIn("needs args", guard.problem("dev-director", "Workflow", {"name": "build-issues", "args": args}))

    def test_no_way_around_the_slots_in_a_workflow(self):
        with tempfile.TemporaryDirectory() as folder:
            def write(name, text):
                path = os.path.join(folder, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as file:
                    file.write(text)
                return path
            with open(os.path.join(ROOT, ".claude", "workflows", "build-issues.js")) as file:
                copy = write("scripts/build-issues-wf_1.js", file.read())  # where Claude Code keeps the script of a run
            builds = write("own.js", "agent('x', {agentType: 'implementer'})")
            looks = write("look.js", "agent('look')")
            write(".claude/workflows/all.js", "export const meta = { name: 'build-all' }\nagent('x', {agentType: 'implementer'})")
            write(".claude/workflows/look.js", "export const meta = { name: 'look' }\nagent('look')")
            slots = write("slots.py", "import sys; sys.exit('12' in sys.argv[2:] and 'claim #12 first')")
            args = {"slots": 1, "issues": [{"issue": "#12"}]}
            blocked = [{"scriptPath": builds}, {"scriptPath": os.path.join(folder, "gone.js")}, {"scriptPath": builds, "name": "look"},
                       {"scriptPath": copy, "args": args}, {"scriptPath": copy}, {"name": "build-all"},
                       {"script": "await workflow('build-issues', args)"}, {"script": "agent('look')", "name": "build-issues", "args": args},
                       {"name": "build-issues", "args": {"slots": 2, "issues": [{"issue": "#12"}, {"issue": "LIB-1"}]}},
                       {"name": "build-issues", "args": {"slots": 1, "issues": [{"issue": "12 "}]}}]
            free = [{"scriptPath": looks}, {"name": "look"}, {"name": "deep-research"}, {"script": "agent('look')"},
                    {"scriptPath": copy, "resumeFromRunId": "wf_abc123", "args": {"slots": 1, "issues": [{"issue": "#13"}]}},
                    {"name": "build-issues", "args": {"slots": 1, "issues": [{"issue": "LIB-1"}]}}]
            with unittest.mock.patch.object(guard, "SLOTS", slots), unittest.mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": folder, "HOME": folder}):
                for call in blocked:
                    self.assertTrue(guard.problem("dev-director", "Workflow", call), call)
                for call in free:
                    self.assertIsNone(guard.problem("dev-director", "Workflow", call), call)

    def test_the_slot_script_is_where_the_guard_looks(self):
        for root in (os.path.join(ROOT, ".claude"), os.path.join(ROOT, "plugins", "agents-skills")):
            self.assertTrue(os.path.exists(os.path.join(root, "workflows", "build-issues.js")))
        self.assertTrue(os.path.exists(guard.SLOTS))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "plugins", "agents-skills", "skills", "orchestrating-slots", "scripts", "slots.py")))

    def test_reads_any_text_quickly(self):
        """Broken shell must not crash the hook or hang it."""
        for text in ("'", '"', "`", "$(", "<<EOF", "<<EOF\n", "\\", "((", "))", "a\\\nb", "\"$(\"", "<<<x", "$'a'", "x" * 200000,
                     "$(" * 200, "\f", "\v", "\u00a0", "a\u2028b", "\0", "echo \f x", "<<A <<B\n1\nA\n2\nB\ngit status"):
            with self.subTest(text=text[:20]):
                self.assertIsNone(guard.problem("pr-checks", "Bash", {"command": text}))

    def test_reviewer_writes_only_its_notes(self):
        notes = "/repo/.claude/agent-memory/reviewer/MEMORY.md"
        self.assertIsNone(guard.problem("reviewer", "Write", {"file_path": notes}))
        for path in ("/repo/src/loan.py", "/repo/.claude/agent-memory/../../src/loan.py", ""):
            self.assertTrue(guard.problem("reviewer", "Edit", {"file_path": path}), path)
        self.assertIsNone(guard.problem("implementer", "Edit", {"file_path": "/repo/src/loan.py"}))

    def test_exit_codes(self):
        push = {"command": "git push --force"}
        blocked = run("pr-checks", "Bash", push)
        self.assertEqual((blocked.returncode, blocked.stdout), (2, ""))
        self.assertIn("--force-with-lease", blocked.stderr)
        self.assertEqual(run("pr-checks", "Bash", {"command": "git push"}).returncode, 0)
        unreadable = subprocess.run([sys.executable, SCRIPT], input="", text=True, capture_output=True)
        self.assertEqual(unreadable.returncode, 1, "exit 2 would block every call")
        self.assertEqual(run("pr-checks", "Bash", {"command": "$(" * 20000}).returncode, 2, "too deep to check")
        endless = "".join("<<E%d " % n for n in range(20000)) + "\n" + "x\n" * 200000
        self.assertEqual(run("pr-checks", "Bash", {"command": endless}).returncode, 2, "too slow to check")

    def test_plugin_prefix(self):
        push = {"command": "git push --force"}
        self.assertEqual(run("agents-skills:pr-checks", "Bash", push, "agents-skills:").returncode, 2)
        for agent in ("pr-checks", "another-plugin:pr-checks", ""):
            self.assertEqual(run(agent, "Bash", push, "agents-skills:").returncode, 0, agent)

    def test_plugin_hook_command(self):
        """Run the command from hooks.json as Claude Code would."""
        with open(os.path.join(ROOT, ".claude", "hooks", "hooks.json")) as file:
            command = json.load(file)["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=os.path.join(ROOT, "plugins", "agents-skills"))
        for agent, code in (("agents-skills:pr-checks", 2), ("pr-checks", 0), ("agents-skills:scout", 0)):
            call = {"agent_type": agent, "tool_name": "Bash", "tool_input": {"command": "git push --force"}}
            done = subprocess.run(["sh", "-c", command], input=json.dumps(call), text=True, env=env, capture_output=True)
            self.assertEqual(done.returncode, code, (agent, done.stderr))


if __name__ == "__main__":
    unittest.main()
