# agents-skills

Ready-made helpers for AI coding assistants. You say what is wrong or what you want in plain words. They write it up as a clear [ticket](GLOSSARY.md#ticket), build it, test it and get it [merged](GLOSSARY.md#merge), and they ask you when something is unclear.

```text
"the export button does nothing" → ticket → code and tests → review → merged
```

You choose how far it goes. One [command](GLOSSARY.md#command) only writes the ticket, another builds it, and an [agent](GLOSSARY.md#agent) called `dev-director` can take care of the whole line.

It works in Claude Code, Cursor, GitHub Copilot, Kiro, OpenCode and OpenAI Codex. Some of it also runs in ChatGPT. The helpers are free; your AI tool's usual costs apply.

## Start here

These steps are for Claude Code. For any other tool, see [setup](docs/setup.md).

1. Install it by typing these two lines in Claude Code, then restart Claude Code:

   ```
   /plugin marketplace add skyfox675/agents-skills
   /plugin install agents-skills@agents-skills
   ```

2. Open your project and type `/agents-skills:project-init`. It asks which tools the project uses, and you only do this once per project.

3. Type `/agents-skills:pre-flight`. It checks your computer and shows a green, yellow or red light for each thing the helpers need, with the fix next to each gap.

4. Ask for something:

   ```
   /agents-skills:gh-issue the export button on the reports page does nothing
   ```

   It finds the cause in the code and files a ticket on GitHub. It doesn't change any code.

## What do you want to do?

| You want to | Type |
|---|---|
| report a bug or an idea | `/gh-issue the export button does nothing` |
| have the bug reproduced in a browser first | `/gh-issue-use-browser the export button does nothing` |
| turn a vague ticket into a clear one | `/gh-issue-groom 530` |
| know how much work a ticket is | `/gh-issue-recon 530` |
| have tickets built, three at a time | `/dispatch 3` |
| get a stuck [pull request](GLOSSARY.md#pull-request) moving | `/rescue 1234` |
| understand a codebase nobody documented | `/spelunking-init-spec` |
| stop agents that overload your computer | `/kill` |

With the plugin, put `agents-skills:` after the slash. The browser command needs a [connected browser](docs/setup.md#connect-other-tools). If your tickets are in Jira, type `jira-issue` instead of `gh-issue`.

The [full list](docs/commands-and-skills.md) also has commands for AWS and Figma.

## Or tell one agent what you need

In Claude Code you can skip the commands and talk to `dev-director`. Start it in your terminal, inside your project:

```
claude --agent agents-skills:dev-director --effort medium start
```

Bring it a question, a bug, a feature or a stuck pull request. It passes the work to other agents, comes back with their questions and answers, and tells you when something is merged. It never writes code itself.

It can also keep a crew working in the background: one agent builds tickets, others fix failing checks, answer review comments and clean up. For a large project it shows you a plan first, and after your yes [many agents build it at once](docs/agents-and-lanes.md#large-projects-many-builders-at-once).

If you have several repos, start [`fleet-operator`](docs/agents-and-lanes.md#fleet-operator-several-repos) in the folder above them. It runs a [director](GLOSSARY.md#director) for each one and passes your requests on. [Agents and lanes](docs/agents-and-lanes.md) explains who does what.

## Good to know before you let it run

- `/dispatch`, `/rescue` and the background crew change code and merge it on their own. GitHub holds a merge back only for what your branch rules require, so require your tests there, and a review if a person should approve first.
- Building and merging needs your code on GitHub. Tickets can be on GitHub or in Jira.
- The ticket commands never change code. `/pre-flight` only looks.
- Every agent uses your AI plan or API credit. Searching goes to cheap models and most building to a mid-priced one. The most expensive one runs `dev-director`, the codebase mapper and the agents that [hunt](GLOSSARY.md#hunting) for [slow tests](GLOSSARY.md#ci-speed), [flaky tests](GLOSSARY.md#flake) and [wasted tokens](GLOSSARY.md#token-bleed). The hunters only run if you start them.
- `/project-init` saves where your secrets are kept, never the secrets.

## How it works, for engineers

- Everything is Markdown in `.claude/`, plus a few Python scripts. `make sync` generates the copies for the other tools and the plugins.
- `/gh-issue` reads the code first, so the ticket has `file:line` evidence and acceptance criteria an agent can build from.
- One number limits how many agents build at once in a repo, whoever starts them. It is 3 until you change it.
- `/dispatch` gives each ticket its own agent, git worktree and branch. The agent writes tests first and opens a PR.
- The label `agent-claimed` keeps two agents off the same ticket. Put `do-not-dispatch` on one that agents should leave alone.
- In Claude Code a hook stops the agents that push code from using `--no-verify`, a force-push without a lease, or `gh pr merge --admin`. It catches slips and is not a sandbox.
- Agents talk to each other in a clipped style called caveman to save tokens. Tickets, PRs and reports to you are in normal sentences.

## Words you will meet

| Word | Meaning |
|---|---|
| [ticket](GLOSSARY.md#ticket), issue | a written bug report or request, kept on GitHub or in Jira |
| [pull request](GLOSSARY.md#pull-request), PR | a proposed code change that waits for checks and review |
| [merge](GLOSSARY.md#merge) | make that change part of the project |
| [command](GLOSSARY.md#command) | a shortcut you type, starting with `/` |
| [skill](GLOSSARY.md#skill) | instructions the AI loads by itself when your task matches them |
| [agent](GLOSSARY.md#agent) | an AI worker with one job, such as finding code or reviewing a change |
| [lane](GLOSSARY.md#lane) | the one area of work an agent owns, usually on a timer, such as fixing failed checks every 5 minutes |
| [MCP server](GLOSSARY.md#mcp-server) | a connector to another tool, such as Jira, Figma or a browser |

## More

- [Setup](docs/setup.md): other tools, installing by hand, connecting Jira, AWS, browsers and Figma
- [Commands and skills](docs/commands-and-skills.md): the full list
- [Agents and lanes](docs/agents-and-lanes.md): `dev-director`, large projects, several repos, the background crew, what each agent may do
- [Models and cost](.claude/skills/dispatching-subagents/references/model-defaults.md): which model does which job
- [Glossary](GLOSSARY.md): the exact meaning of [slot](GLOSSARY.md#slot), [dispatcher](GLOSSARY.md#dispatcher), [watcher](GLOSSARY.md#watcher), [hunter](GLOSSARY.md#hunting), [flake](GLOSSARY.md#flake), [token bleed](GLOSSARY.md#token-bleed), [spec](GLOSSARY.md#spec), [director](GLOSSARY.md#director), [fleet](GLOSSARY.md#fleet) and [project](GLOSSARY.md#project)
- [Git hooks](hooks/README.md): templates that check commits for secrets and format, for any repo
- [Contributing](CONTRIBUTING.md) and [security](SECURITY.md)

## License

MIT, see [LICENSE](LICENSE). Ten skills only link to projects maintained elsewhere, such as `caveman` and `docx`. Those projects have their own licenses, some of them restrictive, and they apply once you install them.
