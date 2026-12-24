"""Check that each agent has the tools its own instructions need. Run with: make test

An agent can use only what its `tools` line names. Leave out `Skill` and it can't load the
skill it is told to follow; leave out the scheduling tools and `/loop` can't start.
"""
import functools
import glob
import os
import re
import unittest

from test_skills import MAX_DESCRIPTION, ROOT, frontmatter, read

AGENTS = os.path.join(ROOT, ".claude", "agents")
SCHEDULING = {"CronCreate", "CronList", "CronDelete", "ScheduleWakeup"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}


def for_each_agent(test):
    """Run a test once per agent, so that a failure names the agent and the rest still run."""
    @functools.wraps(test)
    def run(self):
        for path in sorted(glob.glob(os.path.join(AGENTS, "*.md"))):
            name = os.path.basename(path)[:-3]
            with self.subTest(agent=name):
                fields, body = frontmatter(quote_description(read(path)))
                tools = [tool.strip() for tool in fields.get("tools", "").split(",")]
                test(self, name, fields, tools, body)
    return run


def quote_description(text):
    """Agent descriptions hold colons and aren't always quoted. Claude Code accepts that; the
    stricter reader for skills doesn't."""
    def quoted(match):
        value = match.group(1).replace("\\", "\\\\").replace('"', '\\"')
        return 'description: "%s"' % value
    return re.sub(r'^description: (?!")(.*)$', quoted, text, count=1, flags=re.M)


class AgentTools(unittest.TestCase):
    def test_there_are_agents(self):
        self.assertTrue(glob.glob(os.path.join(AGENTS, "*.md")))

    @for_each_agent
    def test_frontmatter(self, name, fields, tools, body):
        self.assertEqual(fields.get("name"), name, "name must match the file")
        self.assertLessEqual(len(fields["description"]), MAX_DESCRIPTION)
        self.assertIn(fields.get("model"), {"haiku", "sonnet", "opus"})
        self.assertIn(fields.get("effort"), EFFORTS)
        self.assertEqual(len(tools), len(set(tools)), "a tool is listed twice")

    @for_each_agent
    def test_compact_window_matches_the_readme(self, name, fields, tools, body):
        window = fields.get("autoCompactWindow")
        rows = re.findall(r"^\| (.*) \| `--autocompact (\d+)k` \|$", read(os.path.join(ROOT, "README.md")), re.M)
        listed = [size for names, size in rows if "`%s`" % name in names]
        if window is None:
            self.assertEqual(listed, [])
        else:
            self.assertGreaterEqual(int(window), 100000, "Claude Code ignores a smaller window")
            self.assertEqual(listed, [str(int(window) // 1000)])

    @for_each_agent
    def test_can_load_the_skills_it_names(self, name, fields, tools, body):
        if re.search(r"\bload(ing)?\b", body, re.I) or "`humanizer`" in body:
            self.assertIn("Skill", tools)

    @for_each_agent
    def test_named_operating_skills_exist(self, name, fields, tools, body):
        for skill in re.findall(r"\bload(?:ing)? the `([a-z0-9-]+)` skill", body, re.I):
            path = os.path.join(ROOT, ".claude", "skills", skill, "SKILL.md")
            self.assertTrue(os.path.exists(path), "no skill called %s" % skill)

    @for_each_agent
    def test_looping_agents_can_schedule(self, name, fields, tools, body):
        if "/loop" in fields["description"]:
            self.assertEqual(SCHEDULING - set(tools), set())

    @for_each_agent
    def test_generated_copies_grant_no_more_than_the_source(self, name, fields, tools, body):
        edits_files = bool({"Edit", "Write"} & set(tools))
        kiro = re.search(r"^tools: (.*)$", read(os.path.join(ROOT, ".kiro", "agents", name + ".md")), re.M)
        self.assertEqual('"write"' in kiro.group(1), edits_files, "Kiro write category")
        self.assertEqual('"shell"' in kiro.group(1), "Bash" in tools, "Kiro shell category")
        opencode = read(os.path.join(ROOT, ".opencode", "agents", name + ".md")).split("\n---\n")[0]
        self.assertEqual("edit: deny" in opencode, not edits_files, "OpenCode edit permission")
        if edits_files:
            cursor = read(os.path.join(ROOT, ".cursor", "agents", name + ".md"))
            self.assertIn("readonly: false", cursor.split("\n---\n")[0])


if __name__ == "__main__":
    unittest.main()
