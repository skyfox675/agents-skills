#!/usr/bin/env python3
"""Regenerate the Cursor, Copilot, Kiro, OpenCode, and Codex agent mirrors from the
canonical Claude agents, so the same worker agent is available in every tool and
can't drift.

Canonical source : .claude/agents/<name>.md     (frontmatter: name, description, tools, model, effort)
Generated mirrors:
  .cursor/agents/<name>.md            Cursor   — name, description, model (a model id|inherit), readonly
  .github/agents/<name>.agent.md      Copilot  — name, description, model (a model id)
  .kiro/agents/<name>.md              Kiro     — description, tools (category allowlist)
  .opencode/agents/<name>.md          OpenCode — description, mode: subagent, model?, permission
  .codex/agents/<name>.toml           Codex    — TOML: name, description, model?, model_reasoning_effort?, developer_instructions

Frontmatter is transformed per platform; the body is copied verbatim (it points at
the skills, which are platform-neutral). Tools that imply writing (Edit/Write) map to
Cursor readonly:false, a Kiro `write` category, and an OpenCode writer (no edit-deny);
otherwise read-only. Cursor's readonly also blocks shell commands that change anything,
so the agents in SHELL_WRITERS, which edit no files but do change git or the tracker,
are not marked readonly there. The cheap tier (model: haiku) maps to Cursor
'composer-2.5' (its own cheapest model, included in the paid plans), Copilot
'Claude Haiku 5.5', and OpenCode 'anthropic/claude-haiku-5-5'; the workhorse tier
inherits each platform's default (see dispatching-subagents/references/model-defaults.md).
The premium tier (model: opus) names Opus 5.6 in Cursor, Copilot and OpenCode. Kiro inherits its configured
model (its model-id strings are environment-specific, so we don't pin one). Codex pins
the cheap tier to 'gpt-6-luna' and lets the other tiers inherit the session model: its
premium model isn't on every plan.

`effort` carries over to Codex as model_reasoning_effort, and to Cursor as an option of a
named Opus model. The other tools document no effort field for agent files, so their
mirrors leave it out.

Codex custom agents have no tool allowlist, only coarse `features.*` switches, and
turning the shell off would also take away file reads. So a read-only Codex agent is
held to it by its instructions, which every body already states.

OpenCode and Kiro use PLURAL directory names (`.opencode/agents/`, `.kiro/agents/`);
OpenCode accepts the singular `agent/` only for back-compat.

  python3 scripts/sync-agents.py          # regenerate (and prune stale mirrors)
  python3 scripts/sync-agents.py --check  # exit 1 if any mirror is out of date
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, ".claude", "agents")
CURSOR = os.path.join(ROOT, ".cursor", "agents")
COPILOT = os.path.join(ROOT, ".github", "agents")
KIRO = os.path.join(ROOT, ".kiro", "agents")
OPENCODE = os.path.join(ROOT, ".opencode", "agents")
CODEX = os.path.join(ROOT, ".codex", "agents")
SHELL_WRITERS = {"branch-ff", "pr-cleanup"}  # no Edit/Write, but their job is to change state through Bash


def parse(path):
    fm, body = "", open(path).read()
    if body.startswith("---"):
        _, fm, body = body.split("---", 2)
    return fm, body.lstrip("\n")


def raw_line(fm, key):
    for ln in fm.splitlines():
        if re.match(rf"\s*{re.escape(key)}\s*:", ln):
            return ln.rstrip()
    return None


def val(fm, key):
    ln = raw_line(fm, key)
    return ln.split(":", 1)[1].strip().strip('"').strip("'") if ln else ""


def tools(fm):
    # Whole names, not substrings: mcp__atlassian__addOrEditJiraIssueComment holds "Edit"
    # but edits no files.
    return {t.strip() for t in val(fm, "tools").split(",")}


def writes(fm):
    return bool(tools(fm) & {"Edit", "Write"})


def has_bash(fm):
    return "Bash" in tools(fm)


def has_mcp(fm):
    return any(t.startswith("mcp__") for t in tools(fm))


def render_cursor(fm, body):
    # The empty brackets pick the standard variant; without them Cursor may run the fast one.
    model = {"haiku": "composer-2.5[]",
             "opus": "claude-opus-5-6[effort=%s]" % val(fm, "effort")}.get(val(fm, "model"), "inherit")
    changes = writes(fm) or val(fm, "name") in SHELL_WRITERS
    head = [raw_line(fm, "name"), raw_line(fm, "description"),
            f"model: {model}", f"readonly: {'false' if changes else 'true'}"]
    return "---\n" + "\n".join(head) + "\n---\n\n" + body


def render_copilot(fm, body):
    model = {"haiku": "Claude Haiku 5.5", "opus": "Claude Opus 5.6"}.get(val(fm, "model"), "Claude Sonnet 5.6")
    head = [raw_line(fm, "name"), raw_line(fm, "description"), f"model: {model}"]
    return "---\n" + "\n".join(head) + "\n---\n\n" + body


def render_kiro(fm, body):
    # Kiro IDE agent: description + a `tools` category allowlist. The allowlist IS the
    # restriction (read-only agents simply omit write/shell), so no separate permissions
    # block is needed. Model is left to Kiro's configured default.
    cats = ["read"]
    if writes(fm):
        cats.append("write")
    if has_bash(fm):
        cats.append("shell")
    if has_mcp(fm):
        cats.append("@mcp")
    # Quote entries — `@mcp` starts with a YAML-reserved indicator and is invalid bare.
    head = [raw_line(fm, "description"), "tools: [%s]" % ", ".join('"%s"' % c for c in cats)]
    return "---\n" + "\n".join(head) + "\n---\n\n" + body


def render_opencode(fm, body):
    # OpenCode subagent: description + mode, plus a permission map that denies edit (and
    # bash, when the agent has none) for read-only agents. Writers inherit the default
    # allow. The cheap and premium tiers pin their model; the workhorse inherits the global.
    head = [raw_line(fm, "description"), "mode: subagent"]
    pinned = {"haiku": "anthropic/claude-haiku-5-5", "opus": "anthropic/claude-opus-5-6"}.get(val(fm, "model"))
    if pinned:
        head.append("model: " + pinned)
    if not writes(fm):
        head.append("permission:")
        head.append("  edit: deny")
        if not has_bash(fm):
            head.append("  bash: deny")
    return "---\n" + "\n".join(head) + "\n---\n\n" + body


def toml_basic(s):
    # TOML basic string: escape backslash and quote, \uXXXX any control character.
    s = s.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + re.sub(r"[\x00-\x1f\x7f]", lambda m: "\\u%04x" % ord(m.group()), s) + '"'


def toml_multiline(s):
    # A literal multi-line string needs no escaping; fall back to a basic one only when
    # the body holds ''' or ends in a quote that would close the literal early.
    if "'''" not in s and not s.endswith("'"):
        return "'''\n" + s + "'''"
    s = s.replace("\\", "\\\\").replace('"""', '""\\"')
    return '"""\n' + s + ("\\\n" if s.endswith('"') else "") + '"""'


def render_codex(fm, body):
    # Codex custom agent: one standalone TOML file. `name` is what Codex spawns by (the
    # filename is only convention), so it keeps the canonical hyphenated name.
    lines = ["name = " + toml_basic(val(fm, "name")),
             "description = " + toml_basic(val(fm, "description"))]
    if val(fm, "model") == "haiku":
        lines.append('model = "gpt-6-luna"')
    # In Codex the file's effort beats the caller's. The implementer runs at the level the
    # issue's effort label asks for, so its file must not pin one.
    if val(fm, "effort") and val(fm, "name") != "implementer":
        lines.append("model_reasoning_effort = " + toml_basic(val(fm, "effort")))
    lines.append("developer_instructions = " + toml_multiline(body))
    return "\n".join(lines) + "\n"


def main():
    check = "--check" in sys.argv
    srcs = sorted(glob.glob(os.path.join(SRC, "*.md")))
    names = {os.path.basename(p)[:-3] for p in srcs}
    if not check:
        for d in (CURSOR, COPILOT, KIRO, OPENCODE, CODEX):
            os.makedirs(d, exist_ok=True)
    drift = []
    for path in srcs:
        name = os.path.basename(path)[:-3]
        fm, body = parse(path)
        targets = (
            (os.path.join(CURSOR, name + ".md"), render_cursor(fm, body)),
            (os.path.join(COPILOT, name + ".agent.md"), render_copilot(fm, body)),
            (os.path.join(KIRO, name + ".md"), render_kiro(fm, body)),
            (os.path.join(OPENCODE, name + ".md"), render_opencode(fm, body)),
            (os.path.join(CODEX, name + ".toml"), render_codex(fm, body)),
        )
        for target, content in targets:
            existing = open(target).read() if os.path.exists(target) else None
            if check:
                if existing != content:
                    drift.append(os.path.relpath(target, ROOT))
            elif existing != content:
                open(target, "w").write(content)
    stale = []
    for d in (CURSOR, KIRO, OPENCODE):
        for f in glob.glob(os.path.join(d, "*.md")):
            if os.path.basename(f)[:-3] not in names:
                stale.append(os.path.relpath(f, ROOT)); (None if check else os.remove(f))
    for f in glob.glob(os.path.join(CODEX, "*.toml")):
        if os.path.basename(f)[:-len(".toml")] not in names:
            stale.append(os.path.relpath(f, ROOT)); (None if check else os.remove(f))
    for f in glob.glob(os.path.join(COPILOT, "*.agent.md")):
        if os.path.basename(f)[:-len(".agent.md")] not in names:
            stale.append(os.path.relpath(f, ROOT)); (None if check else os.remove(f))
    if check:
        if drift or stale:
            print("agent mirrors OUT OF DATE — run: python3 scripts/sync-agents.py")
            for p in drift + stale:
                print("  ", p)
            sys.exit(1)
        print(f"agent mirrors in sync ({len(srcs)} agents)")
    else:
        print(f"synced {len(srcs)} agents -> .cursor + .github + .kiro + .opencode + .codex"
              + (f"; pruned {len(stale)} stale" if stale else ""))


if __name__ == "__main__":
    main()
