---
name: pre-flight
description: "Check the user's computer for everything the agents need in this repo: code tools, shell commands, GitHub, Jira, cloud and service logins, secrets tools, browser tools and Claude Code's own limits. Shows a cockpit of lights and the exact fix for each gap. Use on a new computer or before starting lanes, when an agent fails because a command, login or MCP server is missing, or on \"pre-flight\", \"am I set up\", \"check my machine\"."
---

# Pre-flight

Find out what would make an agent fail here before it does. This works from any session: a normal one, `dev-director` or a lane.

It only looks. It installs nothing, logs in nowhere, and never reads a secret or prints an account name.

`<skill>` below is the folder that holds this file.

## Run it

**1. Check what only this session can see.** Look at your own list of tools, deferred ones included. Each finding becomes an `--add 'panel|name|state|text|fix'` for the script.

| Look for | Pass |
|---|---|
| Claude in Chrome tools (`mcp__claude-in-chrome__…`) | `browser\|claude-in-chrome\|ok\|available`. If they are missing and the project chose this browser: `browser\|claude-in-chrome\|warn\|not connected\|/chrome` |
| Atlassian tools with `TeamworkGraph` or `GraphContext` in the name | `issues\|teamwork graph\|ok\|available`. If there are Atlassian tools without these, `issues\|teamwork graph\|warn\|not offered`. No Atlassian tools at all: pass nothing |
| Only if the repo has an `.mcp.json`: the tools of each server in it (`mcp__<server>__…`), of the browsers the project chose and of its issue tracker | `browser\|playwright\|ok\|available`, `issues\|jira\|ok\|available`, `logins\|<server>\|ok\|available`. If the tools are missing: `warn\|not connected\|/mcp`. The script doesn't look at these, because listing a repo's servers can start them |
| `checks` in the repo's `.claude/project-tools.json` (see below) | one result for each |

**2. Run the script** from the repo. It takes about 5 seconds.

```bash
python3 <skill>/scripts/preflight.py --style panels --add 'browser|claude-in-chrome|ok|available'
```

Use `--style panels` in a terminal, and `--style table` in Claude Desktop, on the web or in an IDE panel.

**3. Show the result.** The user can't see a command's output, so paste it into your reply, unchanged: the panels in a code block, the table as it is. Add nothing that it already says. In a terminal, end with one line: for the version in color, type `! python3 <skill>/scripts/preflight.py`.

**4. Help with the fixes, if the user wants that.** Run nothing from the list on your own. The user types an install or a login themselves, with `!` in front, because it can ask for a password or open a browser. Then run the script again.

If you are a lane or a sub-agent, put only the red lights in your report, and go on with the work they don't affect.

## The lights

| Light | Meaning |
|---|---|
| 🟢 | ready |
| 🟡 | works, with a gap: something is slower, waits for the user, or one command can't run |
| 🔴 | an agent that needs this will fail |
| ⚪ | not needed, or another tool covers it |

The project's own answers decide what is checked. Where there is no answer, the script goes by the repo's files: without Terraform files, no Terraform check. Agents need one browser, not all of them. `repo's MCP: not checked` means that the script left the servers in the repo's `.mcp.json` alone.

## The project's answers

They are in `.claude/project-tools.json`. The `project-init` skill asks for them and changes them. If the file is missing, the lights rest on guesses: say so, and offer `/project-init`.

Besides the topics that `project-init` lists, these keys fine-tune the pre-flight:

| Key | Meaning |
|---|---|
| `need` | any other command that must be there, such as `sqlite3`. A plain name, never a path. It isn't run |
| `skip` | names to leave out |
| `aws_profiles` | the AWS profiles to check |
| `env` | variables that must be set. Only whether they are set is checked, never the value |
| `checks` | anything else, as `{"panel": "LOGINS", "name": "stripe", "run": "stripe whoami", "fix": "stripe login"}` |

The script doesn't run `checks`: you do, with your normal shell tool, so the user's permission rules apply. They come from the repo, so read each command first and run it only if it just looks. Exit code 0 is `ok`, anything else is `bad`. Never pass on its output.

Panels: `CODE`, `SHELL`, `REPO`, `ISSUES`, `CI/CD`, `CLOUD`, `LOGINS`, `SECRETS`, `BROWSER`, `CLAUDE`.
