"""Check every skill against the Agent Skills specification. Run with: make test

The rules come from https://agentskills.io/specification. Two are this repo's own and
stricter: descriptions stay under 500 characters, and the limits the specification only
recommends for the body (500 lines, 5,000 tokens) are required here.
"""
import functools
import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, ".claude", "skills")
FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
MAX_DESCRIPTION = 499
MAX_LINES = 499
MAX_TOKENS = 4999
CHARS_PER_TOKEN = 4  # an estimate; there is no tokenizer in the standard library


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def frontmatter(text):
    """Return the top-level fields and the body. Covers the YAML these files use."""
    match = re.match(r"---\n(.*?)\n---\n(.*)\Z", text, re.S)
    if not match:
        raise ValueError("no frontmatter at the top of the file")
    fields = {}
    for line in match.group(1).split("\n"):
        if not line.strip() or line[0] in " \t#-":
            continue
        key, colon, value = line.partition(":")
        if not colon:
            raise ValueError("not a field: %s" % line[:60])
        value = value.strip()
        if value.startswith('"'):
            value = json.loads(value)
        elif " #" in value or ": " in value:
            raise ValueError("%s needs quotes: YAML cuts it at ' #' and breaks on ': '" % key)
        fields[key] = value
    return fields, match.group(2)


def skill_dirs():
    return sorted(os.path.dirname(p) for p in glob.glob(os.path.join(SKILLS, "*", "SKILL.md")))


def for_each_skill(test):
    """Run a test once per skill, so that a failure names the skill and the rest still run."""
    @functools.wraps(test)
    def run(self):
        for path in skill_dirs():
            with self.subTest(skill=os.path.basename(path)):
                test(self, path, read(os.path.join(path, "SKILL.md")))
    return run


def links(text):
    """Relative link targets, leaving out code blocks."""
    text = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        target = target.split("#")[0]
        if target and not re.match(r"[a-z]+:", target):
            yield target


class SkillFormat(unittest.TestCase):
    def test_there_are_skills(self):
        self.assertGreater(len(skill_dirs()), 0)

    @for_each_skill
    def test_frontmatter(self, path, text):
        fields, _ = frontmatter(text)
        name = os.path.basename(path)
        self.assertEqual(fields.get("name"), name, "name must match the folder")
        self.assertRegex(name, r"\A[a-z0-9]+(-[a-z0-9]+)*\Z")
        self.assertLessEqual(len(name), 64)
        self.assertEqual(set(fields) - FIELDS, set(), "field not in the specification")
        self.assertLessEqual(len(fields.get("compatibility", "")), 500)

    @for_each_skill
    def test_description(self, path, text):
        description = frontmatter(text)[0].get("description", "")
        self.assertTrue(description.strip(), "description is empty")
        self.assertLessEqual(len(description), MAX_DESCRIPTION)

    @for_each_skill
    def test_body_size(self, path, text):
        body = frontmatter(text)[1]
        self.assertLessEqual(len(text.splitlines()), MAX_LINES, "move detail to references/")
        self.assertLessEqual(len(body) // CHARS_PER_TOKEN, MAX_TOKENS, "move detail to references/")

    def test_no_plugin_command_hides_a_skill(self):
        plugin = os.path.join(ROOT, "plugins", "agents-skills")
        commands = {f[:-3] for f in os.listdir(os.path.join(plugin, "commands"))}
        self.assertEqual(commands & set(os.listdir(os.path.join(plugin, "skills"))), set())

    @for_each_skill
    def test_commands_it_names_exist(self, path, text):
        for command in re.findall(r"`/(?:agents-skills:)?((?:gh-issue|jira-issue|spelunking|figma|dispatch|rescue|kill)[a-z-]*)[ `]", text):
            self.assertTrue(os.path.exists(os.path.join(ROOT, ".claude", "commands", command + ".md")), command)

    @for_each_skill
    def test_links_resolve_inside_the_skill(self, path, text):
        for page in glob.glob(os.path.join(path, "**", "*.md"), recursive=True):
            for target in links(read(page)):
                full = os.path.normpath(os.path.join(os.path.dirname(page), target))
                where = "%s -> %s" % (os.path.relpath(page, path), target)
                self.assertTrue(full.startswith(path + os.sep), "leaves the skill: " + where)
                self.assertTrue(os.path.exists(full), "missing: " + where)

    @for_each_skill
    def test_skill_names_its_references_and_scripts(self, path, text):
        """An agent only finds a bundled file that SKILL.md points to."""
        for folder in ("references", "scripts"):
            for item in sorted(glob.glob(os.path.join(path, folder, "*"))):
                if os.path.isfile(item):
                    relative = "%s/%s" % (folder, os.path.basename(item))
                    self.assertIn(relative, text, "SKILL.md never mentions it")


class AgentAndCommandDescriptions(unittest.TestCase):
    def test_description(self):
        for folder in ("agents", "commands"):
            for path in sorted(glob.glob(os.path.join(ROOT, ".claude", folder, "*.md"))):
                with self.subTest(file=os.path.relpath(path, ROOT)):
                    description = frontmatter(read(path))[0].get("description", "")
                    self.assertTrue(description.strip(), "description is empty")
                    self.assertLessEqual(len(description), MAX_DESCRIPTION)


if __name__ == "__main__":
    unittest.main()
