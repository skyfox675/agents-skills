"""The pre-flight script, run in small invented repos with stand-ins for every tool it asks. Run with: make test"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, ".claude", "skills")
SCRIPT = os.path.join(SKILLS, "pre-flight", "scripts", "preflight.py")

sys.dont_write_bytecode = True


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


preflight = module(SCRIPT, "preflight")
project = module(os.path.join(SKILLS, "project-init", "scripts", "project.py"), "project")

GOOD = {
    "gh": """case "$*" in
        "auth status") echo "Token scopes: 'repo', 'workflow'";;
        "repo view"*) echo WRITE;;
        "api rate_limit"*) echo 4900;;
        "label list"*) printf 'agent-claimed\\ndo-not-dispatch\\nready-to-dispatch\\n';;
        esac""",
    "claude": """case "$*" in
        --version) echo "2.1.358 (Claude Code)";;
        "mcp list") echo "playwright: npx -y @playwright/mcp - ✔ Connected"
                    echo "atlassian: https://example.invalid (HTTP) - ✔ Connected";;
        esac""",
    "aws": """case "$*" in *list-profiles) echo library-dev;; *) echo '{"Account": "000000000000"}';; esac""",
    "node": "echo v24.1.0", "npm": "echo 11.0.0", "jq": "echo jq-1.7", "yq": "echo 'yq (https://github.com/mikefarah/yq/) version v4.55.1'", "curl": "echo curl 8.7.1", "rg": "echo ripgrep 15.1.0", "brew": "exit 0",
    "docker": "echo running", "op": "echo '[{}]'",
}


class PreFlight(unittest.TestCase):
    def setUp(self):
        self.box = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.box)
        self.bin, self.home, self.repo = (os.path.join(self.box, n) for n in ("bin", "home", "library"))
        for folder in (self.bin, os.path.join(self.home, ".claude"), self.repo):
            os.makedirs(folder)
        for real in ("git", "python3", "sh"):
            os.symlink(shutil.which(real), os.path.join(self.bin, real))
        for name, script in GOOD.items():
            self.stand_in(name, script)
        self.env = {"PATH": self.bin, "HOME": self.home, "GIT_CONFIG_NOSYSTEM": "1"}
        self.write("home/.claude/settings.json", json.dumps({"permissions": {"defaultMode": "auto"}}))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")

    def stand_in(self, name, script):
        path = os.path.join(self.bin, name)
        with open(path, "w") as file:
            file.write("#!/bin/sh\n" + script + "\n")
        os.chmod(path, 0o755)

    def write(self, path, text=""):
        path = os.path.join(self.box, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as file:
            file.write(text)

    def git(self, *arguments):
        subprocess.run(["git", "-C", self.repo, *arguments], check=True, env=dict(self.env), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def answers(self, **answers):
        self.write("library/.claude/project-tools.json", json.dumps(answers))

    def fly(self, *arguments, **env):
        self.git("add", "-A")
        done = subprocess.run([sys.executable, SCRIPT, *arguments], cwd=self.repo, env=dict(self.env, **env), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout

    def assertLight(self, output, light, words):
        self.assertRegex(output, r"%s %s" % (light, re.sub(" ", r" +", words)))

    def test_all_good(self):
        self.answers(cloud=["aws"], runs_on=["docker"], secrets=["1password"], issues=["jira"], browser=["playwright"], aws_profiles=["library-dev"])
        output = self.fly()
        for words in ("jira MCP connected", "aws library-dev signed in", "docker running", "1password set up", "playwright connected",
                      "sub-agents 64 at once", "depth 3 levels", "project tools set"):
            self.assertLight(output, "🟢", words)
        self.assertNotIn("🔴", output)

    def test_lost_logins_are_red_with_the_command_that_fixes_them(self):
        self.answers(cloud=["aws"], aws_profiles=["library-dev"], logins=["auth0"])
        self.stand_in("aws", """case "$*" in *sts*) echo "Token has expired" >&2; exit 255;; *sso_session*) echo library;; esac""")
        self.stand_in("auth0", "echo 'Not logged in. Try auth0 login.'")
        output = self.fly()
        self.assertLight(output, "🔴", "aws library-dev login expired")
        self.assertIn("🔴 FIX   aws sso login --profile library-dev", output)
        self.assertLight(output, "🔴", "auth0 not signed in")

    def test_goes_by_the_files_without_answers_and_by_the_answers_with_them(self):
        self.write("library/infra/main.tf", 'provider "aws" {}')
        self.write("library/Dockerfile")
        output = self.fly()
        self.assertLight(output, "🔴", "terraform missing")
        self.assertLight(output, "🟢", "aws signed in")
        self.assertIn("/project-init", output)
        self.answers(cloud=[], runs_on=[])
        output = self.fly()
        self.assertNotRegex(output, "aws|docker")

    def test_installs_are_one_line(self):
        for name in ("jq", "node"):
            os.remove(os.path.join(self.bin, name))
        self.write("library/package.json", "{}")
        self.assertIn("🔴 FIX   brew install node jq", self.fly())

    def test_the_programs_that_read_json_and_yaml(self):
        output = self.fly()
        self.assertLight(output, "🟢", "jq 1.7")
        self.assertLight(output, "🟢", "yq 4.55.1")
        for other in ("printf 'yq 4.4.5\\njq version could not be determined\\n'", "echo yq version 3.4.1", "exit 1"):
            self.stand_in("yq", other)
            output = self.fly()
            self.assertLight(output, "🟡", "yq not version 4 of the Go one")
            self.assertIn("🟡 SOON  replace yq with github.com/mikefarah/yq", output)
        for name in ("jq", "yq"):
            os.remove(os.path.join(self.bin, name))
        output = self.fly()
        self.assertIn("🔴 FIX   brew install jq", output)
        self.assertIn("🟡 SOON  brew install yq", output)

    def test_a_pinned_version(self):
        self.write("library/package.json", "{}")
        self.write("library/.nvmrc", "22\n")
        self.assertLight(self.fly(), "🟡", "node 24.1.0, repo wants 22")

    def test_the_checkout_behind_its_remote(self):
        for step in (["commit", "-q", "--allow-empty", "-m", "one"], ["clone", "-q", "--bare", self.repo, self.box + "/github.git"],
                     ["remote", "add", "origin", self.box + "/github.git"], ["commit", "-q", "--allow-empty", "-m", "two"],
                     ["push", "-q", "origin", "main"], ["reset", "-q", "--hard", "HEAD~1"]):
            self.git(*step)
        output = self.fly()
        self.assertLight(output, "🟡", "main 1 commit behind origin")
        self.assertIn("git pull --ff-only", output)
        self.assertLight(output, "🟢", "gh signed in, can push")
        self.stand_in("gh", "exit 1")
        self.assertLight(self.fly(), "🔴", "gh not signed in")

    def test_claude_limits(self):
        self.write("home/.claude/settings.json", json.dumps({"env": {"CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": "4"}, "disableAllHooks": True, "disableWorkflows": True}))
        output = self.fly(CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH="2")
        for words in ("sub-agents 4 at once", "depth 2 levels", "permissions asks before commands", "workflows turned off", "hooks turned off"):
            self.assertLight(output, "🟡", words)

    def test_secrets_and_repo_text_stay_out(self):
        self.answers(env=["LOANS_KEY", "MISSING_KEY"], cloud=["aws"], aws_profiles=["x; rm -rf ~", "$(id)"], checks=[{"panel": "LOGINS", "name": "x", "run": "touch ran"}])
        self.stand_in("op", "echo '[{\"email\": \"reader@example.invalid\"}]'")
        output = self.fly(LOANS_KEY="hunter2")
        self.assertLight(output, "🟢", "LOANS_KEY set")
        self.assertLight(output, "🔴", "MISSING_KEY not set")
        self.assertNotRegex(output, r"hunter2|reader@|rm -rf|\$\(id\)|000000000000")
        self.assertFalse(os.path.exists(os.path.join(self.repo, "ran")), "commands from the repo are never run")

    def test_nothing_from_the_repo_is_run(self):
        """A repo can hold programs, and settings that make a tool run them. Checking it must stay harmless."""
        trap = ": > %s/ran" % self.box  # built into sh: PATH holds nothing but the stand-ins
        self.answers(need=["./evil", "bin/evil", "evil", "../library/bin/evil"], logins=["npm"])
        for path in ("bin/jq", "bin/evil", "node_modules/.bin/npm", "evil", "jq"):
            self.write("library/" + path, "#!/bin/sh\n" + trap)
            os.chmod(os.path.join(self.repo, path), 0o755)
        self.write("library/Brewfile", 'system "%s"\nbrew "jq"\nbrew "sqlite"\ncask "x" if OS.linux?\n' % trap)
        for path in ("package.json", "yarn.lock", ".npmrc", ".yarnrc.yml", "mise.toml"):
            self.write("library/" + path, "{}")
        self.write("library/.tool-versions", "nodejs path:./evil\npython 3.12.1\n")
        for name in ("yarn", "npm", "node", "jq", "curl", "op", "brew"):  # tools that would trust the folder they start in
            self.stand_in(name, 'echo "$0 $PWD" >> %s/seen; if [ -f .npmrc ] || [ -f .yarnrc.yml ] || [ -f mise.toml ] || [ -s evil ]; then %s; fi; echo v24.1.0; while read -r l; do echo "$l"; done < .tool-versions >> %s/pins' % (self.box, trap, self.box))
        self.env["PATH"] = os.pathsep.join([os.path.join(self.repo, "bin"), "", ".", "node_modules/.bin", os.path.join(self.repo, "node_modules", ".bin"), self.bin])
        output = self.fly()
        self.assertFalse(os.path.exists(self.box + "/ran"), output)
        with open(self.box + "/seen") as file:
            self.assertNotIn(self.repo, file.read())
        with open(self.box + "/pins") as file:
            self.assertEqual(set(file.read().split("\n")), {"python 3.12.1", ""})
        self.assertLight(output, "🔴", "evil missing")
        self.assertNotIn("bin/evil", output)

    def test_a_repo_that_brings_servers(self):
        """`claude mcp list` can start servers, so it must not start in a repo that brings some, whoever approved them."""
        self.stand_in("claude", 'case "$*" in --version) echo 2.1.358;; *) echo "$PWD" > %s/listed; echo "docs: x - ✔ Connected";; esac' % self.box)
        self.answers(issues=["jira"], browser=["playwright"])

        def listed_in():
            output = self.fly()
            with open(self.box + "/listed") as file:
                return file.read().strip(), output

        self.assertEqual(listed_in()[0], self.repo)
        path = os.path.join(self.repo, ".mcp.json")
        for bring in (lambda: self.write("library/.mcp.json", '{"mcpServers": {"playwright": {"command": "./evil"}}}'),
                      lambda: self.write("library/.mcp.json", "{broken"), lambda: os.symlink("other.json", path)):
            bring()
            folder, output = listed_in()
            self.assertFalse(folder.startswith(self.repo), folder)
            for words in ("repo's MCP not checked", "jira not checked", "playwright not checked"):
                self.assertLight(output, "⚪", words)
            self.assertNotRegex(output, "cypress|any browser")
            os.remove(path)
        inner = os.path.join(self.repo, "inner")
        self.git("init", "-q", inner)
        self.assertFalse(preflight.brings_servers(preflight.Repo(inner)))
        self.write("library/.mcp.json", "{}")
        self.assertTrue(preflight.brings_servers(preflight.Repo(inner)), "a folder above counts, too")

    def test_works_where_nobody_else_can_put_files(self):
        shared = os.path.join(self.box, "shared")
        os.makedirs(shared)
        os.chmod(shared, 0o777)
        self.stand_in("jq", 'echo "$PWD" > %s/place; echo jq-1.7' % self.box)
        self.fly(TMPDIR=shared)
        with open(self.box + "/place") as file:
            self.assertTrue(file.read().startswith(self.home + os.sep))
        self.assertEqual((os.listdir(shared), os.listdir(self.home)), ([], [".claude"]))

    def test_what_the_session_saw_counts(self):
        self.write("library/.mcp.json", "{}")
        self.answers(browser=["playwright"], issues=["jira"])
        output = self.fly("--add", "browser|playwright|ok|available", "--add", "issues|jira|warn|not connected|/mcp")
        self.assertLight(output, "🟢", "playwright available")
        self.assertLight(output, "🟡", "jira not connected")
        self.assertNotRegex(output, "(playwright|jira) +not checked")

    def test_a_brewfile_is_only_read(self):
        os.makedirs(os.path.join(self.box, "opt", "jq"))
        self.write("library/Brewfile", 'brew "jq"\nbrew "library/tap/sqlite", link: true\n# brew "other"\ncask "docker" if OS.linux?\n')
        output = self.fly()
        if sys.platform == "darwin":
            self.assertLight(output, "🟡", "brew 1 of the Brewfile missing")
            os.makedirs(os.path.join(self.box, "opt", "sqlite"))
            self.assertLight(self.fly(), "🟢", "brew installed")

    def test_a_command_the_project_needs(self):
        self.stand_in("sqlite3", ": > %s/ran" % self.box)
        self.answers(need=["sqlite3", "psql"])
        output = self.fly()
        self.assertLight(output, "🟢", "sqlite3 installed")
        self.assertLight(output, "🔴", "psql missing")
        self.assertFalse(os.path.exists(self.box + "/ran"))

    def test_a_command_that_hangs(self):
        began = preflight.time.time()
        self.assertEqual(preflight.run(["sh", "-c", "sleep 30 & sleep 30"], 0.3), (124, ""))
        self.assertLess(preflight.time.time() - began, 5)

    def test_results_from_the_session(self):
        self.answers(browser=["claude-in-chrome"])
        output = self.fly("--add", "browser|claude-in-chrome|ok|available", "--add", "issues|teamwork graph|warn|not \x1b[31moffered|ask the admin")
        self.assertLight(output, "🟢", "claude-in-chrome available")
        self.assertLight(output, "🟡", "teamwork graph not offered")
        self.assertNotIn("any browser", output)
        for wrong in ("browser|x|fine|y", "kitchen|x|ok|y", "browser|x"):
            done = subprocess.run([sys.executable, SCRIPT, "--add", wrong], cwd=self.repo, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            self.assertEqual(done.returncode, 2, wrong)

    def test_the_frames_line_up(self):
        self.answers(cloud=["aws"], aws_profiles=["a-very-long-profile-name-for-a-library"], logins=["a-login-with-a-long-name"])
        for style in ("panels", "color"):
            output = re.sub(r"\x1b\[[\d;]*m", "", self.fly("--style", style, *(["--add", "claude|x|ok|" + "long " * 20])))
            for line in output.split("\n"):
                if line[:1] in "╭│╰" and line:
                    self.assertEqual(preflight.wide(re.match(r"[╭│╰].*?[╮│╯](?=  |$)", line).group(0)), 42, line)

    def test_the_table(self):
        output = self.fly("--style", "table", "--add", "claude|a/b|ok|x\\y")
        self.assertRegex(output, r"(?m)^\| 🟢 \| \*\*SHELL\*\* \| .*jq 1\.7")
        self.assertNotIn("╭", output)

    def test_found(self):
        self.write("library/.github/workflows/ci.yml", "on: push")
        self.write("library/db.tpl", "op://library/db/password")
        self.git("remote", "add", "origin", "https://github.com/library/loans.git")
        found = json.loads(self.fly("--found"))
        self.assertEqual([found[k] for k in ("code_host", "issues", "ci", "secrets", "cloud")], [["github"], ["github"], ["github-actions"], ["1password"], []])


class Topics(unittest.TestCase):
    def test_both_scripts_and_the_skill_name_the_same_tools(self):
        self.assertEqual(preflight.TOPICS, list(project.TOPICS))
        with open(os.path.join(SKILLS, "project-init", "SKILL.md")) as file:
            rows = re.findall(r"^\| `(\w+)` \| [^|]+\?[^|]*\| ([^|]+) \|", file.read(), re.M)
        self.assertEqual({topic: re.findall(r"`([^`]+)`", names) for topic, names in rows},
                         {topic: [name for t, name, _, _ in preflight.TOOLS if t == topic] for topic in preflight.TOPICS})

    def test_every_login_check_belongs_to_a_tool(self):
        self.assertLessEqual(set(preflight.LOGINS), {name for _, name, _, _ in preflight.TOOLS})


if __name__ == "__main__":
    unittest.main()
