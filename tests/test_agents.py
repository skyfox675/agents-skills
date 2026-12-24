"""Check that each agent has the tools its own instructions need. Run with: make test

An agent can use only what its `tools` line names. Leave out `Skill` and it can't load the
skill it is told to follow; leave out the scheduling tools and `/loop` can't start.
"""
import functools
import glob
import os
import re
import unittest

from test_agent_guard import guard
from test_skills import MAX_DESCRIPTION, ROOT, frontmatter, read

AGENTS = os.path.join(ROOT, ".claude", "agents")
SCHEDULING = {"CronCreate", "CronList", "CronDelete", "ScheduleWakeup"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
COLORS = {"red", "blue", "green", "yellow", "purple", "orange", "pink", "cyan"}
FIELDS = {"name", "description", "tools", "model", "effort", "autoCompactWindow", "initialPrompt",
          "maxTurns", "omitClaudeMd", "memory", "color", "skills", "hooks"}


def source(name):
    return read(os.path.join(AGENTS, name + ".md")).split("\n---\n")[0]


def nested_list(name, field):
    found = re.search(r"^%s:\n((?:  - .*\n?)+)" % field, source(name), re.M)
    return re.findall(r"- (.*)", found.group(1)) if found else []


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
    def test_loop_matches_the_readme(self, name, fields, tools, body):
        """A lane that starts its own loop needs the scheduling tools, and the README's interval."""
        prompt = fields.get("initialPrompt")
        rows = re.findall(r"^\| (.*) \| (\d+) min \|", read(os.path.join(ROOT, "README.md")), re.M)
        listed = ["/loop %sm start" % minutes for names, minutes in rows if "`%s`" % name in names]
        self.assertEqual([prompt] if prompt else [], listed)
        if prompt:
            self.assertEqual((SCHEDULING | {"Skill"}) - set(tools), set())

    @for_each_agent
    def test_preloads_skills_that_exist_and_that_it_names(self, name, fields, tools, body):
        """Claude Code skips a missing skill without an error. It also preloads only for a
        sub-agent, so the body still has to name the skill for a session started with --agent."""
        skills = nested_list(name, "skills")
        self.assertTrue(skills, "every agent preloads at least one skill")
        for skill in skills:
            self.assertTrue(os.path.exists(os.path.join(ROOT, ".claude", "skills", skill, "SKILL.md")), skill)
            self.assertIn(skill, body)

    @for_each_agent
    def test_optional_fields_have_values_claude_code_accepts(self, name, fields, tools, body):
        self.assertEqual(set(fields) - FIELDS, set(), "Claude Code ignores a field it doesn't know")
        self.assertIn(fields.get("color"), COLORS | {None})
        self.assertIn(fields.get("memory"), {"project", None})
        self.assertGreater(int(fields.get("maxTurns", 1)), 0)

    @for_each_agent
    def test_memory_does_not_open_up_a_read_only_agent(self, name, fields, tools, body):
        """Memory adds Write and Edit. An agent without them needs the guard to keep it to its notes."""
        if "memory" in fields:
            self.assertIn("**Memory folder**", body)
            if not {"Write", "Edit"} & set(tools):
                self.assertIn(name, guard.READERS)
                self.assertIn('matcher: "Bash|Write|Edit"', source(name))

    @for_each_agent
    def test_guard_is_wired_for_the_agents_it_has_rules_for(self, name, fields, tools, body):
        self.assertEqual(".claude/hooks/agent-guard.py" in source(name), name in guard.GUARDED)

    @for_each_agent
    def test_can_load_the_skills_it_names(self, name, fields, tools, body):
        if re.search(r"\bload(ing)?\b", body, re.I) or "`humanizer`" in body:
            self.assertIn("Skill", tools)

    @for_each_agent
    def test_named_operating_skills_exist(self, name, fields, tools, body):
        for skill in re.findall(r"\b(?:load(?:ing)?|follow|is) the `([a-z0-9-]+)` skill", body, re.I):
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


class Team(unittest.TestCase):
    """The pr-team lead starts the other lanes as teammates, so its skill has to match their files."""

    def setUp(self):
        self.skill = read(os.path.join(ROOT, ".claude", "skills", "pr-team", "SKILL.md"))
        self.roster = dict(re.findall(r"^\| `([a-z-]+)` \| `([-0-9/*, ]+)` \|", self.skill, re.M))

    def test_lead_keeps_the_dispatcher_rules(self):
        """The lead does the pr-dispatcher lane's job. Change a rule in one file, change it in both."""
        def rules(name):
            return [line for line in read(os.path.join(AGENTS, name + ".md")).split("\n") if line.startswith("- **")]
        own = {"- **End:**", "- **Memory folder**"}
        shared = [rule for rule in rules("pr-dispatcher") if not rule.startswith(tuple(own))]
        self.assertGreater(len(shared), 5)
        self.assertEqual([rule for rule in shared if rule not in rules("pr-team")], [])

    def test_lanes_can_be_teammates(self):
        self.assertEqual(len(self.roster), 7)
        for lane in self.roster:
            fields, _ = frontmatter(quote_description(read(os.path.join(AGENTS, lane + ".md"))))
            tools = {tool.strip() for tool in fields["tools"].split(",")}
            self.assertEqual({"Skill", "Read", "CronCreate", "CronList"} - tools, set(), lane)
            self.assertIn(lane, guard.GUARDED)

    def test_schedules(self):
        """A lane that has its own interval keeps it in the team, and no two lanes share a minute."""
        def minutes(cron):
            found = set()
            for part in cron.split()[0].split(","):
                span, _, step = part.partition("/")
                first, _, last = span.replace("*", "0-59").partition("-")
                found |= set(range(int(first), int(last or first) + 1, int(step or 1)))
            return sorted(found)
        taken = [minute for cron in self.roster.values() for minute in minutes(cron)]
        self.assertEqual(sorted(taken), sorted(set(taken)))
        for lane, cron in self.roster.items():
            prompt = re.search(r'^initialPrompt: "/loop (\d+)m start"$', source(lane), re.M)
            if prompt:
                self.assertEqual(len(minutes(cron)), 60 // int(prompt.group(1)), lane)

    def test_only_the_hunters_run_on_the_premium_tier(self):
        rows = re.findall(r"^\| `([a-z-]+)` \| `[-0-9/*, ]+` \| (.*?) \|", self.skill, re.M)
        premium = {"ci-flake-hunter": "`opus`, `xhigh`", "ci-speed-hunter": "`opus`, `xhigh`"}
        self.assertEqual(dict(rows), {lane: premium.get(lane, "its own") for lane in self.roster})

    def test_messages_go_to_members_of_the_team(self):
        members = set(self.roster) | {"team-lead"}
        rows = re.findall(r"^\| (`.*) \| .* \| (`.*) \| `.*` \|$", self.skill.split("## Who wakes whom")[1], re.M)
        self.assertGreater(len(rows), 8)
        for row in rows:
            for lanes in row:
                self.assertEqual(set(re.findall(r"`([a-z-]+)`", lanes)) - members, set())


if __name__ == "__main__":
    unittest.main()
