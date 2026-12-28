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
from test_lanes import lanes
from test_skills import MAX_DESCRIPTION, ROOT, frontmatter, read

AGENTS = os.path.join(ROOT, ".claude", "agents")
LANES_DOC = os.path.join(ROOT, "docs", "agents-and-lanes.md")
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
    def test_lane_flags_match_the_docs(self, name, fields, tools, body):
        """Claude Code ignores effort and autoCompactWindow with --agent, so the flags in docs/agents-and-lanes.md carry them."""
        flags, window = "--effort " + fields["effort"], fields.get("autoCompactWindow")
        if window:
            self.assertGreaterEqual(int(window), 100000, "Claude Code ignores a smaller window")
            flags += " --autocompact %dk" % (int(window) // 1000)
        rows = re.findall(r"^\| (.*) \| (?:\d+ min|you choose) \| `(.*)` \|$", read(LANES_DOC), re.M)
        listed = [row for names, row in rows if "`%s`" % name in names]
        self.assertEqual(listed, [flags] if name in lanes.LANES else [])

    @for_each_agent
    def test_tier_and_effort_match_the_docs(self, name, fields, tools, body):
        tier = {"haiku": "cheap", "sonnet": "workhorse", "opus": "premium"}[fields["model"]]
        self.assertRegex(read(LANES_DOC), r"(?m)^\| `%s` \| %s \|" % (name, tier))
        defaults = read(os.path.join(ROOT, ".claude", "skills", "dispatching-subagents", "references", "model-defaults.md"))
        rows = re.findall(r"^\| \*\*(\w+)\*\* \| (.*?) \|", defaults, re.M)
        self.assertEqual([effort for effort, names in rows if "`%s`" % name in names], [fields["effort"]])

    @for_each_agent
    def test_copies_name_the_same_tier(self, name, fields, tools, body):
        copilot = read(os.path.join(ROOT, ".github", "agents", name + ".agent.md"))
        self.assertRegex(copilot, r"(?m)^model: Claude %s " % fields["model"].capitalize())
        pinned = fields["model"] != "sonnet"
        for tool, inherits in ((".cursor", "model: inherit\n"), (".opencode", None)):
            head = read(os.path.join(ROOT, tool, "agents", name + ".md")).split("\n---\n")[0] + "\n"
            self.assertEqual("\nmodel: " in head and (inherits is None or inherits not in head), pinned, tool)

    @for_each_agent
    def test_loop_matches_the_docs(self, name, fields, tools, body):
        """A lane that starts its own loop needs the scheduling tools, and the interval in docs/agents-and-lanes.md."""
        prompt = fields.get("initialPrompt")
        rows = re.findall(r"^\| (.*) \| (\d+) min \|", read(LANES_DOC), re.M)
        listed = ["/loop %sm start" % minutes for names, minutes in rows if "`%s`" % name in names]
        loops = prompt and prompt.startswith("/loop")
        self.assertEqual([prompt] if loops else [], listed)
        if loops:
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

    def test_directors_can_only_route(self):
        needed = {"fleet-operator": {"SendMessage", "AskUserQuestion", "ListAgents"}, "project-lead": {"Agent", "SendMessage"},
                  "dev-director": {"Agent", "SendMessage", "AskUserQuestion", "Workflow"}}
        self.assertEqual(guard.ROUTERS, set(needed))
        for name, least in needed.items():
            tools = set(re.search(r"^tools: (.*)$", source(name), re.M).group(1).split(", "))
            self.assertEqual({"Edit", "Write", "NotebookEdit"} & tools, set(), name)
            self.assertLessEqual(least, tools, name)
        self.assertNotIn("Agent", re.search(r"^tools: (.*)$", source("fleet-operator"), re.M).group(1).split(", "), "directors are sessions")

    @for_each_agent
    def test_guard_sees_the_calls_that_start_builders(self, name, fields, tools, body):
        """A rule in the guard does nothing unless the agent's hook also fires for that tool."""
        matcher = re.search(r'PreToolUse:\n    - matcher: "(.*)"', source(name))
        starts = (guard.ROUTERS | guard.DISPATCHERS | {"implementer"}) & {name}
        for tool in {"Agent", "Workflow"} & set(tools) if starts else ():
            self.assertIn(tool, matcher.group(1).split("|"))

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


if __name__ == "__main__":
    unittest.main()
