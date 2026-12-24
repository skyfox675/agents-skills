# Setup

The [README](../README.md) covers the short way for Claude Code. This page has the other tools, installing by hand, the helper skills, and the connectors for Jira, AWS, browsers and Figma.

Jump to: [Claude Code](#claude-code) · [Cursor](#cursor) · [GitHub Copilot](#github-copilot-vs-code) · [Kiro](#kiro) · [OpenCode](#opencode) · [OpenAI Codex](#openai-codex) · [ChatGPT](#chatgpt)

## Which way to install

| Tool | Plugin | What you get |
|---|---|---|
| Claude Code | yes | skills, commands, agents |
| Cursor | yes | skills, commands, agents |
| GitHub Copilot in VS Code | no, copy the folders | skills, commands, agents |
| Kiro, OpenCode | no, copy the folders | skills, agents |
| OpenAI Codex | yes, for the skills | skills; agents and commands by copying |
| ChatGPT on the web and on mobile | by upload | skills |

To install by hand, clone this repo and copy your tool's folders into the root of your project. Each section below names them.

```bash
git clone https://github.com/skyfox675/agents-skills.git
```

If you only want to try things out, open the cloned folder in your tool. Everything is already in place there.

Every [release](https://github.com/skyfox675/agents-skills/releases) also has zip files: `agents-skills-plugin.zip` for Claude Code, `agents-skills-cursor-plugin.zip` for Cursor, `agents-skills-codex-plugin.zip` for Codex and ChatGPT, and one zip per skill. In Claude Desktop, upload a skill's zip under Settings, then Capabilities, then Skills. Releases are versioned `YYYY.M.D.N` and tagged `v<version>`.

After installing, run `/project-init` once in your project and `/pre-flight` on each computer. They are described in [commands and skills](commands-and-skills.md#project-init-and-pre-flight).

## Claude Code

Install the plugin with two lines:

```
/plugin marketplace add skyfox675/agents-skills
/plugin install agents-skills@agents-skills
```

The commands then start with `/agents-skills:`, as in `/agents-skills:gh-issue`.

By hand: copy this repo's `.claude/` folder into your project root. Skills, commands and agents load from there by themselves, and the commands have their short names, as in `/gh-issue`.

## Cursor

The short path is the plugin: install `agents-skills` from Cursor's plugin marketplace, or point Cursor at this repository, which carries its own `.cursor-plugin/marketplace.json`. That gets you every skill, agent, and command at once.

To wire it up by hand instead: Cursor reads skills from `.claude/skills/`, commands from `.cursor/commands/`, and agents from `.cursor/agents/`, all of which are already in this repo. To use them in your own project, copy this repo's `.cursor/` and `.claude/skills/` folders into your project root. Type `/` in chat to see the commands. For the Jira, AWS, browser, and Figma flows, add the matching MCP (see [MCPs and external tools](#connect-other-tools)).


Try it: `/gh-issue the export button on the reports page does nothing`.

## GitHub Copilot (VS Code)

Copilot reads skills from `.claude/skills/`, commands (prompt files) from `.github/prompts/`, and agents from `.github/agents/`, all of which are already in this repo. To use them in your own project, copy this repo's `.github/` and `.claude/skills/` folders into your project root. Type `/` in Copilot Chat to see the commands. For the Jira, AWS, browser, and Figma flows, add the matching MCP (see [MCPs and external tools](#connect-other-tools)).

Custom commands work in VS Code Copilot. The Copilot CLI does not support them yet.


Try it: `/gh-issue the export button on the reports page does nothing`.

## Kiro

Kiro reads agents from `.kiro/agents/` and skills from `.kiro/skills/`, both of which are already in this repo. Kiro uses the same Agent Skills format as Claude, so `.kiro/skills` is a symlink to `.claude/skills` rather than a second copy. That means you need both folders: copy this repo's `.kiro/` and `.claude/skills/` into your project root, or the link will dangle.

Slash commands are not mirrored to Kiro yet. Skills and agents are.

## OpenCode

OpenCode reads agents from `.opencode/agents/` and skills from `.opencode/skills/`, both of which are already in this repo. Like Kiro, it uses the standard Agent Skills format, so `.opencode/skills` is a symlink to `.claude/skills`. Copy both `.opencode/` and `.claude/skills/` into your project root so the link resolves.

Slash commands are not mirrored to OpenCode yet. Skills and agents are.

## OpenAI Codex

This covers the CLI, the IDE extension and the ChatGPT desktop app. The plugin brings the skills:

```
codex plugin marketplace add skyfox675/agents-skills
codex plugin add agents-skills@agents-skills
```

They show up as `agents-skills:<name>`. A Codex plugin can't carry agents, so those come from `.codex/agents/`.

Codex reads `AGENTS.md` for project instructions, skills from `.agents/skills/`, and custom agents from `.codex/agents/*.toml`, all of which are already in this repo. Codex uses the same Agent Skills format as Claude, so `.agents/skills` is a symlink to `.claude/skills`. To use them in your own project, copy this repo's `.agents/`, `.codex/`, and `.claude/skills/` folders into your project root so the link resolves.

Codex only loads a project's `.codex/` folder once you trust the project. It asks the first time you open the folder. You can also add the project to `~/.codex/config.toml` yourself:

```toml
[projects."/path/to/your/project"]
trust_level = "trusted"
```

The agents keep their names, so you ask for them the same way, for example "spawn a scout agent to find where the session is refreshed". `scout` and `branch-ff` run on `gpt-6-luna`, the cheap tier, and the rest run on your session's model. To have them in every project, copy `.codex/agents/*.toml` into `~/.codex/agents/` instead. Codex has no per-agent tool allowlist, so the read-only agents (`scout`, `reviewer`, `verifier`, `diagnostician`) stay read-only because their instructions say so, not because a tool is switched off. Run Codex with `-s read-only` if you need that enforced.

Commands come as Codex custom prompts in `.codex/prompts/`. Codex only reads prompts from your home folder, so copy them there (`cp .codex/prompts/*.md ~/.codex/prompts/`) and run them as `/prompts:<name>`, for example `/prompts:gh-issue the export button does nothing`. OpenAI has deprecated custom prompts in favour of skills, but they still work.

Codex has no `/loop`. To run a watcher or hunter lane, ask for one tick at a time, or loop it from your shell with `codex exec`.

## ChatGPT

The ChatGPT desktop app runs Codex on your machine, so it uses the same setup as the Codex section above: the plugin for the skills, and `.codex/agents/` in a trusted project (or `~/.codex/agents/`) for the agents.

ChatGPT on the web and on mobile can run skills, but not custom agents or commands. There are two ways to get the skills there:

- **The plugin.** On Business, Enterprise, and Edu workspaces an admin can upload `agents-skills-codex-plugin.zip` from a [release](https://github.com/skyfox675/agents-skills/releases) in the admin console. The skills inside it then work in ChatGPT on the web, desktop, and mobile.
- **One skill at a time.** Upload a per-skill zip from a release under Skills, then Create, then Upload from your computer. This only works on plans that allow skill uploads.

The skills that orchestrate other agents (`dispatching-subagents`, `orchestrating-slots`, and the watcher and hunter lanes) need a tool that can spawn agents and run commands. Use those from Codex or the desktop app, not from ChatGPT on the web.

## Helper skills

Ten skills here, such as `caveman`, `humanizer` and `docx`, hold only a name and a link to a project maintained elsewhere. Install those from the source, so you get the current version. Paste one of these prompts and let your assistant do it.

In Claude Code:

```text
Install these skills and put each where Claude Code looks (~/.claude/skills/ for every project, or .claude/skills/ for this one):
1. Anthropic skills: run /plugin marketplace add anthropics/skills, then /plugin install document-skills@anthropic-agent-skills and /plugin install example-skills@anthropic-agent-skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer into the skills folder
Then tell me what you installed.
```

In Cursor, Copilot, Kiro, OpenCode or Codex:

```text
Install these skills into the skills folder of the tool you run in: .cursor/skills/ (Cursor), .github/skills/ (Copilot), .kiro/skills/ (Kiro), .opencode/skills/ (OpenCode) or .agents/skills/ (Codex). For every project instead of this one, use the same folder in my home folder; for Copilot that is ~/.copilot/skills/. Each skill is a folder with a SKILL.md inside it:
1. Anthropic skills (docx, pdf, pptx, xlsx, skill-creator, doc-coauthoring, mcp-builder): copy each skills/<name>/ folder from github.com/anthropics/skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer
Then tell me what you installed.
```

The caveman installer is a script (`curl ... | bash`) that runs code on your machine. Read [`install.sh`](https://raw.githubusercontent.com/JuliusBrussee/caveman/main/install.sh) first if you want to know what it does. For `figma`, see the table below.

## Connect other tools

Most commands need nothing extra. An MCP server is a connector between your AI tool and another service. Install only the ones you use.

| Tool / MCP | Powers | Required? | Install |
|---|---|---|---|
| GitHub `gh` CLI | the `gh-issue-*` commands, `/dispatch`, `/rescue` | yes, for the GitHub flow | install the GitHub CLI, then `gh auth login` |
| Atlassian (Jira) MCP | the `jira-issue-*` commands | yes, for the Jira flow | `claude mcp add --transport http atlassian https://mcp.atlassian.com/v2/mcp`, then authenticate with `/mcp` |
| AWS CLI | the `*-use-aws*` commands | optional (cloud-traced diagnosis) | install the AWS CLI and configure read-only credentials |
| A browser MCP (pick one) | the `*-use-browser`, `-chrome`, `-playwright`, and `-cypress` commands | optional (front-end diagnosis) | Playwright: `claude mcp add playwright npx @playwright/mcp@latest`. Cypress: build [yashpreetbathla/cypress-mcp](https://github.com/yashpreetbathla/cypress-mcp) and register it under server key `cypress` (steps in the `browser-diagnosis` skill; the npm package called `cypress-mcp` is a different tool). Chrome: the claude-in-chrome extension. Chrome DevTools: `chrome-devtools-mcp`. |
| Figma MCP | the `figma-*` commands | optional (design drift) | `/plugin install figma@claude-plugins-official`, or register Figma's MCP under server key `figma`, then authenticate. Both work as they are. |

Register each MCP under the server key shown: `playwright`, `cypress`, `chrome-devtools`, `figma`, `atlassian`. The bundled commands pre-approve `mcp__<key>__*` in `allowed-tools`, and the agents can use only what their `tools` line names. With a different key, commands ask for permission (allowlist your prefix in `.claude/settings.json`) and agents don't see the server at all (add your prefix to the agent's `tools`).
