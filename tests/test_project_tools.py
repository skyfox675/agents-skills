"""Saving a project's answers, in small invented repos. Run with: make test"""
import json, os, shutil, subprocess, sys, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".claude", "skills", "project-init", "scripts", "project.py")


class ProjectTools(unittest.TestCase):
    def setUp(self):
        self.repo = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo)
        subprocess.run(["git", "init", "-q", self.repo], check=True)

    def run_script(self, command, answers=None):
        text = answers if isinstance(answers, str) else json.dumps(answers)
        return subprocess.run([sys.executable, SCRIPT, command], cwd=self.repo, input=text, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, encoding="utf-8")

    def save(self, **answers):
        done = self.run_script("save", answers)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def file(self, name, text=None):
        path = os.path.join(self.repo, name)
        if text is None:
            with open(path, encoding="utf-8") as file:
                return file.read()
        with open(path, "w", encoding="utf-8") as file:
            file.write(text)

    def test_saves_and_changes_only_what_it_gets(self):
        self.save(code_host="github", cloud=["aws"], defaults={"integration-branch": "main", "local-gate": "make test"})
        self.save(ci=["circleci"], cloud=[], defaults={"local-gate": None})
        self.assertEqual(json.loads(self.run_script("show").stdout),
                         {"code_host": ["github"], "ci": ["circleci"], "cloud": [], "defaults": {"integration-branch": "main"}})
        text = self.file("CLAUDE.md")
        for line in ("- Code host: github", "- CI/CD: circleci", "- Cloud: none", "- `<integration-branch>`: `main`"):
            self.assertIn(line + "\n", text)
        self.assertNotIn("local-gate", text)
        self.save(cloud=None)
        self.assertNotIn("Cloud", self.file("CLAUDE.md"))

    def test_keeps_the_rest_of_the_file(self):
        self.file("CLAUDE.md", "# Library\n\nBefore.\n")
        self.save(ci="jenkins")
        self.file("CLAUDE.md", self.file("CLAUDE.md") + "\nAfter.\n")
        self.save(ci="buildkite")
        text = self.file("CLAUDE.md")
        self.assertTrue(text.startswith("# Library\n\nBefore.\n\n<!-- project-tools:start -->") and text.endswith("<!-- project-tools:end -->\n\nAfter.\n"))
        self.assertEqual(text.count("## Project tools"), 1)
        self.assertNotIn("jenkins", text)

    def test_writes_to_the_files_that_agents_read(self):
        self.file("AGENTS.md", "# Rules\n")
        self.file("CLAUDE.md", "@AGENTS.md\n")
        self.save(ci="jenkins")
        self.assertIn("jenkins", self.file("AGENTS.md"))
        self.assertEqual(self.file("CLAUDE.md"), "@AGENTS.md\n")
        self.file("CLAUDE.md", "# Its own text\n")
        self.save(ci="buildkite")
        self.assertIn("buildkite", self.file("AGENTS.md"))
        self.assertIn("buildkite", self.file("CLAUDE.md"))
        self.assertEqual(self.run_script("check").returncode, 0)
        self.file("AGENTS.md", "# Rules\n")
        self.assertIn("AGENTS.md", self.run_script("check").stderr)

    def test_never_writes_outside_the_repo(self):
        other = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, other)
        with open(os.path.join(other, "notes.md"), "w") as file:
            file.write("mine\n")
        os.symlink(os.path.join(other, "notes.md"), os.path.join(self.repo, "AGENTS.md"))
        self.assertIn("out of this repo", self.run_script("save", {"ci": "jenkins"}).stderr)
        os.remove(os.path.join(self.repo, "AGENTS.md"))
        os.symlink(other, os.path.join(self.repo, ".claude"))
        self.assertIn("out of this repo", self.run_script("save", {"ci": "jenkins"}).stderr)
        self.assertEqual(os.listdir(other), ["notes.md"])
        with open(os.path.join(other, "notes.md")) as file:
            self.assertEqual(file.read(), "mine\n")
        os.remove(os.path.join(self.repo, ".claude"))
        self.file("AGENTS.md", "# Rules\n")
        os.symlink("AGENTS.md", os.path.join(self.repo, "CLAUDE.md"))
        self.save(ci="jenkins")
        self.assertEqual(self.file("CLAUDE.md").count("## Project tools"), 1)

    def test_refuses_without_saving(self):
        self.save(ci="jenkins")
        before = self.file("CLAUDE.md"), self.file(".claude/project-tools.json")
        for wrong in ({"secrets": ["AKIAABCDEFGHIJKLMNOP"]}, {"defaults": {"db": "postgres://reader:pass@db.example.invalid"}}, {"clowd": ["aws"]},
                      {"clowd": None}, {"ci": ["x; rm -rf ~"]}, {"defaults": {"local-gate": "a\nb"}}, {"defaults": {"local-gate": "`id`"}}, {"checks": [{"run": "x"}]}, {}, [], "nope"):
            done = self.run_script("save", wrong)
            self.assertEqual(done.returncode, 1, wrong)
            self.assertIn("Nothing was saved", done.stderr)
            self.assertNotIn("AKIA", done.stderr)
        self.file("CLAUDE.md", "<!-- project-tools:start -->\nbroken\n")
        self.assertIn("markers", self.run_script("save", {"ci": "buildkite"}).stderr)
        self.assertEqual(before[1], self.file(".claude/project-tools.json"))


if __name__ == "__main__":
    unittest.main()
