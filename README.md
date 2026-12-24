# agents-skills

A toolbox of skills, slash commands, and agents for AI coding assistants. It runs in Claude Code, Cursor, GitHub Copilot, Kiro, OpenCode, and OpenAI Codex, and its skills also run in ChatGPT.

Four kinds of thing live here:

- **Skills** load themselves when your task matches. Set them up once and forget about them.
- **Commands** are shortcuts you type, like `/gh-issue the login button does nothing`. Each one runs a fixed workflow.
- **Agents** are the specialized workers those commands spawn, already wired up. A locator, an implementer, a reviewer, and a dozen more.
- **MCPs** are optional connectors for Jira, AWS, a browser, or Figma. Install only the ones your flows need.

The whole set is tuned to get an accurate answer for as few tokens as it can manage. It talks in a terse "caveman" mode and pushes cheap work down to cheap models. The model policy lives in [`model-defaults.md`](.claude/skills/dispatching-subagents/references/model-defaults.md) and [`CLAUDE.md`](CLAUDE.md).

Do the Quickstart for whichever tool you use. The full inventory is under [What's included](#whats-included).

## Install as a plugin

This repo is its own plugin marketplace for Claude Code, Cursor, and Codex. On Claude Code and Cursor the plugin brings every skill, agent, and command. A Codex plugin can only carry skills, so on Codex it brings the skills and the agents come from `.codex/agents/` (see the Codex section).

On Claude Code, two lines:

```
/plugin marketplace add skyfox675/agents-skills
/plugin install agents-skills@agents-skills
```

On Cursor, install `agents-skills` from the plugin marketplace, or point Cursor at this repository. It carries a `.cursor-plugin/marketplace.json` at the root, so Cursor can source the plugin straight from git.

On Codex (the CLI, the IDE extension, or the ChatGPT desktop app), also two lines:

```
codex plugin marketplace add skyfox675/agents-skills
codex plugin add agents-skills@agents-skills
```

The skills then show up as `agents-skills:<name>`.

Every [release](https://github.com/skyfox675/agents-skills/releases) attaches all three plugins: `agents-skills-plugin.zip` for Claude Code, `agents-skills-cursor-plugin.zip` for Cursor, and `agents-skills-codex-plugin.zip` for Codex and ChatGPT. It also attaches one zip per skill. Those are for Claude Desktop, where you upload them under Settings, then Capabilities, then Skills, and for ChatGPT (see the ChatGPT section). Releases are versioned `YYYY.M.D.N` and tagged `v<version>`.

For any other tool, or if you would rather copy the raw files into your own project, use the Quickstart.

## Quickstart

1. **Get the files.** Clone this repo and open the folder in your tool. Skills, commands, and agents are already set up inside `.claude/`, and mirrored to `.cursor/`, `.github/`, `.kiro/`, `.opencode/`, `.codex/`, and `.agents/`. To use them in your own project instead, copy your tool's folders (named below) into your project root.

   ```bash
   git clone https://github.com/skyfox675/agents-skills.git
   ```

2. **Install the helper skills.** The small pointer skills (caveman, humanizer, docx, and the rest) only record a name and a link to a tool maintained elsewhere, so you install the current version from the source. Paste the prompt from your tool's section below and let your assistant run it.

3. **Add the MCPs you need.** Optional. The Jira, AWS, browser, and Figma commands each need a matching MCP. Install only the ones for the flows you actually use, and register each under the server key shown in [MCPs and external tools](#mcps-and-external-tools).

4. **Check that you're ready.** In your project, run `/project-init` once to say which tools it uses, then [`/pre-flight`](#ready-for-takeoff-project-init-and-pre-flight) on each computer.

5. **Use it.** Type `/` in the chat to list the commands, or just describe your task and let the skills and agents pick themselves.

Open your tool's section and ignore the rest.

<details>
<summary><b>Claude Code</b></summary>

&nbsp;

Skills, commands, and agents load automatically from the `.claude/` folder, so if you opened this repo they already work. Type `/` to see the commands. To use them in your own project, copy this repo's `.claude/` folder into your project root. For the Jira, AWS, browser, and Figma flows, add the matching MCP (see [MCPs and external tools](#mcps-and-external-tools)).

Install the helper skills by pasting this to Claude Code:

```text
Install these skills and put each where Claude Code looks (~/.claude/skills/ for every project, or .claude/skills/ for this one):
1. Anthropic skills: run /plugin marketplace add anthropics/skills, then /plugin install document-skills@anthropic-agent-skills and /plugin install example-skills@anthropic-agent-skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer into the skills folder
Then tell me what you installed.
```

Try it: `/gh-issue the export button on the reports page does nothing`.

</details>

<details>
<summary><b>Cursor</b></summary>

&nbsp;

The short path is the plugin: install `agents-skills` from Cursor's plugin marketplace, or point Cursor at this repository, which carries its own `.cursor-plugin/marketplace.json`. That gets you every skill, agent, and command at once.

To wire it up by hand instead: Cursor reads skills from `.claude/skills/`, commands from `.cursor/commands/`, and agents from `.cursor/agents/`, all of which are already in this repo. To use them in your own project, copy this repo's `.cursor/` and `.claude/skills/` folders into your project root. Type `/` in chat to see the commands. For the Jira, AWS, browser, and Figma flows, add the matching MCP (see [MCPs and external tools](#mcps-and-external-tools)).

Install the helper skills by pasting this to Cursor:

```text
Install these skills into .cursor/skills/ (or ~/.cursor/skills/ for every project):
1. Anthropic skills (docx, pdf, pptx, xlsx, skill-creator, doc-coauthoring, mcp-builder): copy each skills/<name>/ folder from github.com/anthropics/skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer
Then tell me what you installed.
```

Try it: `/gh-issue the export button on the reports page does nothing`.

</details>

<details>
<summary><b>GitHub Copilot (VS Code)</b></summary>

&nbsp;

Copilot reads skills from `.claude/skills/`, commands (prompt files) from `.github/prompts/`, and agents from `.github/agents/`, all of which are already in this repo. To use them in your own project, copy this repo's `.github/` and `.claude/skills/` folders into your project root. Type `/` in Copilot Chat to see the commands. For the Jira, AWS, browser, and Figma flows, add the matching MCP (see [MCPs and external tools](#mcps-and-external-tools)).

Custom commands work in VS Code Copilot. The Copilot CLI does not support them yet.

Install the helper skills by pasting this to Copilot:

```text
Install these skills into .github/skills/ (or ~/.copilot/skills/ for every project):
1. Anthropic skills (docx, pdf, pptx, xlsx, skill-creator, doc-coauthoring, mcp-builder): copy each skills/<name>/ folder from github.com/anthropics/skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer
Then tell me what you installed.
```

Try it: `/gh-issue the export button on the reports page does nothing`.

</details>

<details>
<summary><b>Kiro</b></summary>

&nbsp;

Kiro reads agents from `.kiro/agents/` and skills from `.kiro/skills/`, both of which are already in this repo. Kiro uses the same Agent Skills format as Claude, so `.kiro/skills` is a symlink to `.claude/skills` rather than a second copy. That means you need both folders: copy this repo's `.kiro/` and `.claude/skills/` into your project root, or the link will dangle.

Slash commands are not mirrored to Kiro yet. Skills and agents are.

Install the helper skills by pasting this to Kiro:

```text
Install these skills into .kiro/skills/ (or ~/.kiro/skills/ for every project). Each skill is a folder with a SKILL.md inside it:
1. Anthropic skills (docx, pdf, pptx, xlsx, skill-creator, doc-coauthoring, mcp-builder): copy each skills/<name>/ folder from github.com/anthropics/skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer
Then tell me what you installed.
```

</details>

<details>
<summary><b>OpenCode</b></summary>

&nbsp;

OpenCode reads agents from `.opencode/agents/` and skills from `.opencode/skills/`, both of which are already in this repo. Like Kiro, it uses the standard Agent Skills format, so `.opencode/skills` is a symlink to `.claude/skills`. Copy both `.opencode/` and `.claude/skills/` into your project root so the link resolves.

Slash commands are not mirrored to OpenCode yet. Skills and agents are.

Install the helper skills by pasting this to OpenCode:

```text
Install these skills into .opencode/skills/ (or ~/.opencode/skills/ for every project). Each skill is a folder with a SKILL.md inside it:
1. Anthropic skills (docx, pdf, pptx, xlsx, skill-creator, doc-coauthoring, mcp-builder): copy each skills/<name>/ folder from github.com/anthropics/skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer
Then tell me what you installed.
```

</details>

<details>
<summary><b>OpenAI Codex (CLI and IDE extension)</b></summary>

&nbsp;

Codex reads `AGENTS.md` for project instructions, skills from `.agents/skills/`, and custom agents from `.codex/agents/*.toml`, all of which are already in this repo. Codex uses the same Agent Skills format as Claude, so `.agents/skills` is a symlink to `.claude/skills`. To use them in your own project, copy this repo's `.agents/`, `.codex/`, and `.claude/skills/` folders into your project root so the link resolves.

Codex only loads a project's `.codex/` folder once you trust the project. It asks the first time you open the folder. You can also add the project to `~/.codex/config.toml` yourself:

```toml
[projects."/path/to/your/project"]
trust_level = "trusted"
```

The agents keep their names, so you ask for them the same way, for example "spawn a scout agent to find where the session is refreshed". `scout` and `branch-ff` run on `gpt-6-luna`, the cheap tier, and the rest run on your session's model. To have them in every project, copy `.codex/agents/*.toml` into `~/.codex/agents/` instead. Codex has no per-agent tool allowlist, so the read-only agents (`scout`, `reviewer`, `verifier`, `diagnostician`) stay read-only because their instructions say so, not because a tool is switched off. Run Codex with `-s read-only` if you need that enforced.

Commands come as Codex custom prompts in `.codex/prompts/`. Codex only reads prompts from your home folder, so copy them there (`cp .codex/prompts/*.md ~/.codex/prompts/`) and run them as `/prompts:<name>`, for example `/prompts:gh-issue the export button does nothing`. OpenAI has deprecated custom prompts in favour of skills, but they still work.

Codex has no `/loop`. To run a watcher or hunter lane, ask for one tick at a time, or loop it from your shell with `codex exec`.

Install the helper skills by pasting this to Codex:

```text
Install these skills into .agents/skills/ (or ~/.agents/skills/ for every project). Each skill is a folder with a SKILL.md inside it:
1. Anthropic skills (docx, pdf, pptx, xlsx, skill-creator, doc-coauthoring, mcp-builder): copy each skills/<name>/ folder from github.com/anthropics/skills
2. caveman: run its official installer from github.com/JuliusBrussee/caveman
3. humanizer: git clone github.com/blader/humanizer
Then tell me what you installed.
```

</details>

<details>
<summary><b>ChatGPT</b></summary>

&nbsp;

The ChatGPT desktop app runs Codex on your machine, so it uses the same setup as the Codex section above: the plugin for the skills, and `.codex/agents/` in a trusted project (or `~/.codex/agents/`) for the agents.

ChatGPT on the web and on mobile can run skills, but not custom agents or commands. There are two ways to get the skills there:

- **The plugin.** On Business, Enterprise, and Edu workspaces an admin can upload `agents-skills-codex-plugin.zip` from a [release](https://github.com/skyfox675/agents-skills/releases) in the admin console. The skills inside it then work in ChatGPT on the web, desktop, and mobile.
- **One skill at a time.** Upload a per-skill zip from a release under Skills, then Create, then Upload from your computer. This only works on plans that allow skill uploads.

The skills that orchestrate other agents (`dispatching-subagents`, `orchestrating-slots`, and the watcher and hunter lanes) need a tool that can spawn agents and run commands. Use those from Codex or the desktop app, not from ChatGPT on the web.

</details>

One note on caveman. It installs by running a script (`curl ... | bash`), which runs code on your machine. That is normal for installers, but read [`install.sh`](https://raw.githubusercontent.com/JuliusBrussee/caveman/main/install.sh) first if you want to know what it does.

## What's included

### Commands (you type these)

A common flow: groom a vague ticket, size it with recon, build it with dispatch, unstick it with rescue. Or skip straight to a ready-to-build ticket with `/gh-issue`. Every `gh-issue-*` command has a `jira-issue-*` twin, so use whichever tracker you run.

| Command (GitHub / Jira) | What it does |
|---|---|
| `/project-init` | Asks which tools the project uses (code host, issues, CI/CD, cloud, secrets, logins, browser) and saves the answers as defaults for every agent. Run it again to change one. |
| `/pre-flight` | Checks your computer for everything the agents need, and shows a cockpit of lights with the exact fix for each gap. |
| `/gh-issue` · `/jira-issue` | Files a fully groomed bug or feature ticket from a one-line description. It reads the code, verifies evidence, checks for duplicates, and labels it. |
| `/gh-issue-use-aws` · `/jira-issue-use-aws` | Same, plus a read-only AWS dig (logs, config, CloudTrail) so the ticket carries a cloud-traced root cause. |
| `/gh-issue-use-browser` · `/jira-issue-use-browser` | Same, plus a live browser repro on whatever browser MCP is connected (Chrome, Playwright, or Cypress). It watches network, console, and DOM. |
| `/…-use-chrome` · `/…-use-playwright` · `/…-use-cypress` | Same as `use-browser`, but pinned to one engine when you want to pick. Each has a `gh-issue-` and a `jira-issue-` form. |
| `/gh-issue-use-aws-browser` · `/jira-issue-use-aws-browser` | Browser and AWS together, correlated, for when nobody knows which layer is failing. |
| `/…-use-aws-chrome` · `/…-use-aws-playwright` · `/…-use-aws-cypress` | The same full-stack dive, browser phase pinned to one engine. |
| `/gh-issue-groom` · `/jira-issue-groom` | Takes a vague existing ticket and asks you questions until the story is clear (90 percent or better). It leaves approved acceptance criteria alone unless you say otherwise. |
| `/gh-issue-recon` · `/jira-issue-recon` | Reads the code and adds an implementation plan, an effort estimate, and the risks to a groomed ticket, so you can size work before building it. |
| `/spelunking-init-spec` | Digs through an unfamiliar codebase and writes living specs that describe how it actually works, in the `writing-specs` format. |
| `/spelunking-refresh-spec` | Updates those specs after the code moves. It never rewrites a scenario the owner has settled. |
| `/figma-init-spec` | Snapshots a Figma file into living design specs anchored to stable IDs, so they survive a reorganization. |
| `/figma-refresh-spec` | Diffs Figma against the design specs and reports drift, separating real changes from pure moves. |
| `/dispatch` | Runs an N-agent loop that picks up ready tickets, builds them, and drives the PRs to merge. |
| `/rescue` | Unsticks a stuck PR or a failing environment: red CI, merge conflict, blocked review. |
| `/kill` | Emergency brake. Kills runaway agents when the machine is overloaded, then salvages their work. |

#### Ready for takeoff: /project-init and /pre-flight

Agents fail in dull ways: an expired login, a missing command, a browser that isn't connected. These two find that out first. They work in a normal session, in `dev-director` and in every lane.

**`/project-init`, once per project.** It looks at the repo, then asks where code, issues and CI/CD live, which cloud, how the app runs, where secrets are kept, and which browser agents should drive. The answers go into `.claude/project-tools.json`, and as a short block into `CLAUDE.md` or `AGENTS.md`, where every agent reads them. Commit both files. They say where a secret is kept, never the secret.

**`/pre-flight`, on each computer.** It checks this computer against those answers, or against the repo's files if there are none:

```text
✈  PRE-FLIGHT  library-app   █████████████████████░░░░ 84% ready   4.8 s

╭─ 🟢 CODE ──────────────────────────────╮  ╭─ 🔴 CLOUD ─────────────────────────────╮
│ 🟢 git     2.54.0                      │  │ 🔴 aws library-dev login expired       │
│ 🟢 node    24.16.0                     │  │ 🟢 docker          running             │
│ 🟢 python3 3.15.3                      │  ╰────────────────────────────────────────╯
╰────────────────────────────────────────╯  ╭─ 🟡 BROWSER ───────────────────────────╮
╭─ 🟢 CLAUDE ────────────────────────────╮  │ 🟢 claude-in-chrome available          │
│ 🟢 sub-agents  64 at once              │  │ 🟡 playwright       not set up         │
│ 🟢 depth       3 levels                │  ╰────────────────────────────────────────╯
│ 🟢 permissions auto                    │
╰────────────────────────────────────────╯

🔴 FIX   aws sso login --profile library-dev   (deploy-watcher and /gh-issue-use-aws need it)
🟡 SOON  claude mcp add playwright -- npx -y @playwright/mcp@latest
```

It only looks: it installs nothing, logs in nowhere, and reads no secret. The script also runs nothing that the repo brings along, so you can use it in a repo you just cloned. In Claude Desktop you get a table. For full color in a terminal, run `preflight.py` in `.claude/skills/pre-flight/scripts/` yourself.

### Skills (load automatically)

These power the commands above, plus the `/loop` watcher and CI-hunter lanes, so you rarely call them by hand.

| Skill | What it does |
|---|---|
| `project-init` | Behind `/project-init`: looks at the repo, asks you, then stores the answers in `.claude/project-tools.json` and a short block in `CLAUDE.md` or `AGENTS.md`. |
| `pre-flight` | Behind `/pre-flight`: a script that checks commands, logins, MCP servers, secrets tools, browsers and Claude Code's limits in about 5 seconds. Only looks. |
| `dispatching-subagents` | Turns a ready ticket into a running implementation agent and a PR. |
| `driving-prs-to-merge` | Gets an opened PR all the way to merged: CI triage, review threads, conflicts, merge queue. |
| `pr-comments` · `pr-checks` · `pr-cleanup` | Single-lane interval watchers. One drives review threads to resolved and arms auto-merge, one keeps CI green and the merge queue healthy, one tidies up after PRs close. |
| `deploy-watching` | Interval watcher for the integration environment's deploy. Tells a transient red from a real one, re-runs the first, and fixes the second forward. Never reverts. |
| `ci-speed-hunting` · `ci-flake-hunting` | Continuous CI lanes. One mines timing to cut wall-clock latency without losing coverage. The other root-causes flakes and fixes them forward. Both exist to raise merge-queue throughput. |
| `token-bleed-hunting` | Continuous token-efficiency lane. Mines OpenTelemetry metrics and session transcripts for tokens agent sessions waste, then fixes the cause in the repo's harness config, never by cutting capability. Every fix records a baseline, and a later tick checks that the saving actually showed up. |
| `fast-forwarding-branches` | Keeps the primary checkout fast-forwarded on a loop, so every worktree an agent cuts starts from a current base. When the pull is blocked it alerts and changes nothing. |
| `request-intake` | How `dev-director` takes any request, passes it to the right sub-agent, brings back questions and answers, and follows it until it's merged. Only routes. Claude Code only. |
| `directing-lanes` | How `dev-director` starts the lanes as background sessions, checks on them and stops them. Has a script that never starts a lane twice. Claude Code only. |
| `orchestrating-slots` | The N-slot loop that keeps a fixed number of agents working the queue. |
| `gh-issue-filing` · `jira-issue-filing` | How to write a ticket an agent can build without asking a single follow-up question. |
| `gh-issue-locking` · `jira-issue-locking` | Claims and locks tickets so two people never double-work the same one. |
| `gh-issue-labels` · `jira-issue-fields` | The label and field control plane: priority, model tier, do-not-touch holds. |
| `grooming-issues` | Clarifies a vague ticket's intent to 90 percent before any work starts. |
| `technical-recon` | Sizes a groomed ticket: implementation approach, effort, risks. |
| `writing-specs` | How to write a spec: one HTML file in git with permanent IDs, plain-word requirements and Given/When/Then scenarios, each marked settled, assumed or problem. Comes with a template, an example, and a script that draws the scenario map and checks the file. |
| `spelunking-specs` | Digs a codebase into living specs in that format. What it finds in code stays assumed until the owner confirms it. |
| `browser-diagnosis` | Reproduces a front-end bug in whichever browser MCP is connected (Chrome, Playwright, or Cypress) and captures the evidence. |
| `figma-specs` | Tracks Figma design drift using stable IDs and a repo-owned design-to-code map, so a file reorganization does not trigger needless re-touches. |

The helper skills below point at tools maintained elsewhere. You install them in the Quickstart.

| Skill | What it does |
|---|---|
| `caveman` | Terse mode. Roughly 75 percent fewer tokens at the same accuracy. |
| `humanizer` | Strips the tell-tale signs of AI writing out of prose. |
| `skill-creator` | Builds, tests, and tunes your own skills. |
| `docx` · `pdf` · `pptx` · `xlsx` | Read and create Word, PDF, PowerPoint, and Excel files. |
| `doc-coauthoring` | Co-writes docs, specs, and proposals with a structured workflow. |
| `mcp-builder` | Builds MCP servers that connect AI tools to outside services. |
| `figma` | Points at Figma's official plugin and Dev Mode MCP for design context, tokens, and design-to-code. It powers the `figma-*` commands. |

### Agents

These are the workers the commands spawn, plus the single-lane watchers and CI hunters you run continuously with `/loop`. Each one runs on the cheapest model that fits, which is how heavy work stays cheap. The canonical agents live in `.claude/agents/`. Running `make sync-agents` generates the Cursor (`.cursor/agents/`), Copilot (`.github/agents/`), Kiro (`.kiro/agents/`), OpenCode (`.opencode/agents/`), and Codex (`.codex/agents/`) copies, so every supported tool gets them.

To ask for work in plain words, or to start several lanes at once, use [`dev-director`](#one-contact-for-everything-dev-director). To run one lane yourself, give it a session of its own:

```text
claude --agent pr-checks --effort high --autocompact 200k
```

Six lanes start their own loop, so there is nothing to type after that. The others wait for you to give an interval, such as `/loop 10m start`.

| Lane | Runs every | Flags |
|---|---|---|
| `pr-checks` | 5 min | `--effort high --autocompact 200k` |
| `pr-dispatcher`, `pr-comments` | 5 min | `--effort medium --autocompact 200k` |
| `pr-cleanup` | 30 min | `--effort medium` |
| `ci-flake-hunter`, `ci-speed-hunter` | 30 min | `--effort xhigh --autocompact 500k` |
| `deploy-watcher` | you choose | `--effort high --autocompact 200k` |
| `token-bleed-hunter` | you choose | `--effort xhigh` |
| `branch-ff` | you choose | `--effort medium --autocompact 100k` |

To change an interval, edit `initialPrompt` in the agent's file. Don't type a second `/loop`: both would run. The loop lasts as long as the session. A lane that another session starts as a sub-agent can't keep a schedule, so it runs one tick and reports.

**The flags matter.** The agent files carry the same values as `effort` and `autoCompactWindow`, but Claude Code applies those only to a sub-agent. A session started with `--agent` takes its model from the file, and its effort from your saved settings unless you pass `--effort`.

`--autocompact` sets how full the context gets before Claude Code summarizes it. A lane that runs all day costs less with a small window, and the hunters need more history. For a sub-agent, `autoCompactWindow` can only lower the window.

**If you installed the plugin,** use the full name and start the loop yourself, because Claude Code ignores `initialPrompt` in a plugin's agents: run `claude --agent agents-skills:pr-checks --effort high --autocompact 200k`, then type `/loop 5m start`.

**Session titles.** `dev-director`, the PR lanes, `ci-speed-hunter`, `ci-flake-hunter` and `branch-ff` title their session after the lane and the repo, such as `🔄 PR-Checks: library`. To use a name of your own, start the lane with `-n "my name"`.

**Memory.** Every lane except `pr-cleanup` and `branch-ff`, plus `implementer`, `pr-rescuer` and `reviewer`, keeps notes between sessions in `.claude/agent-memory/<agent>/` of the repo they run in. Commit that folder to share the notes with your team, or add it to `.gitignore`. In a public repo, ignore it.

**Guard hook.** [`.claude/hooks/agent-guard.py`](.claude/hooks/agent-guard.py) checks each command of the agents below before it runs, and blocks the ones their instructions already forbid. It catches slips and is not a sandbox, so keep your branch protection and permission rules.

| Agents | Blocked |
|---|---|
| `implementer`, `pr-rescuer`, `pr-checks`, `pr-comments`, `pr-cleanup`, `deploy-watcher`, and the three hunters | `--no-verify`, a force-push without a lease, `gh pr merge --admin` |
| `implementer` | also `git reset --hard` and `git rebase -i` |
| `deploy-watcher` | also `git revert` |
| `branch-ff` | anything but a fast-forward |
| `dev-director` | commits, pushes, new issues and PRs, merging |
| `reviewer` | approving a PR, commits, pushes, and writes outside its own notes |
| `diagnostician` | AWS calls that change something or read a secret, commits, pushes, new PRs |

The guard and the session titles are hooks and need `python3`. They come with the plugin, and with the `.claude/` folder if you copy that into a project, where they run once you have trusted the folder. If you copy agents to `~/.claude/agents/` instead, copy the scripts to `~/.claude/hooks/` and change the paths in each agent's `hooks` field.

#### One contact for everything: dev-director

```text
claude --agent dev-director --effort medium
```

From the plugin, run `claude --agent agents-skills:dev-director --effort medium start`. Then tell it what you want, in your own words. It only routes: sub-agents and lanes do the work, and it brings back their questions, answers and news.

| You bring | What happens |
|---|---|
| a question | a sub-agent reads the code and you get the answer, with where it is in the code |
| a bug | a sub-agent traces it and files an issue that is ready to build |
| a feature | you get the questions that matter, then ready issues; with a spec first if the repo has specs |
| a spec | a sub-agent turns it into the repo's format in a draft PR. Your yes in the chat releases it, and its issues follow |
| an existing issue, a stuck PR, a broken environment | it goes to the agent or lane that handles it |

Once an issue is in the backlog, the lanes take over: `pr-dispatcher` has it built, and the PR lanes get it merged.

**The lanes.** The director asks which ones you want and starts each, with the flags above, as its own [background session](https://code.claude.com/docs/en/agent-view).

- **PR lanes, on by default:** `pr-dispatcher`, `pr-checks`, `pr-comments`, `pr-cleanup` and `branch-ff` (every 15 minutes).
- **Extra lanes, if you pick them:** `ci-flake-hunter`, `ci-speed-hunter`, `token-bleed-hunter` (once a day) and a daily `/spelunking-refresh-spec`. If the repo has no specs yet, it runs `/spelunking-init-spec` once instead. These run on Opus at `xhigh` and cost the most.
- **Watching, if you want it:** every 30 minutes it restarts a lane that died, tells you when one needs you, and reports news on your requests.

`claude agents` lists the lanes and `claude attach <id>` opens one. Ask the director for `status`, or tell it to `stop` a lane or all of them. The lanes keep running when you close the director, and stop when the computer shuts down. They start in your own permission mode, so a lane that needs an approval waits for you.

In a background session, Claude Code keeps file edits out of your main checkout. A lane may therefore be unable to save its memory notes there.

| Agent | Tier | Backs | What it does |
|---|---|---|---|
| `scout` | cheap | every command | Read-only `file:line` locator, the mechanical-offload worker. |
| `builder` | workhorse | small dispatches | Surgical one- or two-file edits. Refuses bigger scope. |
| `reviewer` | workhorse | `/dispatch`, pre-merge | Adversarial diff review, tagged by severity. |
| `implementer` | workhorse | `/dispatch` dev slots | Builds one issue, writes tests, opens a PR. |
| `pr-dispatcher` | workhorse | `/loop` dev lane | Keeps dev slots full. Claims groomed issues, spawns `implementer`, and refills the slot as soon as the PR opens. Run it with `pr-checks` and `pr-comments`, which take the PR from there. |
| `dev-director` | premium | you | Your one contact for a repo. Routes questions, bugs, features and specs to the right sub-agent, reports back, and runs the lanes. Never codes. Claude Code only. |
| `pr-rescuer` | workhorse | `/rescue` | Unsticks stuck PRs and red CI. |
| `pr-comments` | workhorse | `/loop` review lane | Drives bot and human review threads to resolved, then arms auto-merge. |
| `pr-checks` | workhorse | `/loop` CI lane | Keeps checks green and the merge queue healthy. Head-green is not queue-green. |
| `pr-cleanup` | workhorse | `/loop` cleanup lane | Post-merge janitor. Closes issues, releases locks, reclaims local disk. |
| `deploy-watcher` | workhorse | `/loop` deploy lane | Keeps the integration deploy green by fixing forward. Re-runs transients, opens fix PRs for real breaks, hands them to the PR lanes. |
| `ci-speed-hunter` | premium | `/loop` CI-speed lane | Mines CI timing and cuts wall-clock latency without losing coverage. |
| `ci-flake-hunter` | premium | `/loop` CI-flake lane | Root-causes flaky jobs and fixes them forward. Never masks. |
| `token-bleed-hunter` | premium | `/loop` token lane | Finds token bleed in agent sessions from OTel and transcripts, fixes it in harness config, and verifies the saving after merge. |
| `branch-ff` | cheap | `/loop` fast-forward lane | Keeps the primary checkout current with `pull --ff-only`. Alerts, never clobbers. |
| `diagnostician` | workhorse | `use-aws`, `use-chrome`, recon | Read-only AWS and browser repro that returns evidence. |
| `verifier` | workhorse | dispatch, recon, spelunking | Verify-then-trust gate. Trusts no claim unchecked. |
| `spelunker` | premium | `/spelunking-init-spec` | Maps one domain of a codebase into specs. |
| `design-mapper` | workhorse | `/figma-init-spec` | Maps one Figma domain into drift-resistant design specs. |

## MCPs and external tools

Most commands need nothing extra. These add capabilities for specific command families, so install only what you use.

| Tool / MCP | Powers | Required? | Install |
|---|---|---|---|
| GitHub `gh` CLI | the `gh-issue-*` commands, `/dispatch`, `/rescue` | yes, for the GitHub flow | install the GitHub CLI, then `gh auth login` |
| Atlassian (Jira) MCP | the `jira-issue-*` commands | yes, for the Jira flow | `claude mcp add --transport http atlassian https://mcp.atlassian.com/v2/mcp`, then authenticate with `/mcp` |
| AWS CLI | the `*-use-aws*` commands | optional (cloud-traced diagnosis) | install the AWS CLI and configure read-only credentials |
| A browser MCP (pick one) | the `*-use-browser`, `-chrome`, `-playwright`, and `-cypress` commands | optional (front-end diagnosis) | Playwright: `claude mcp add playwright npx @playwright/mcp@latest`. Cypress: build [yashpreetbathla/cypress-mcp](https://github.com/yashpreetbathla/cypress-mcp) and register it under server key `cypress` (steps in the `browser-diagnosis` skill; the npm package called `cypress-mcp` is a different tool). Chrome: the claude-in-chrome extension. Chrome DevTools: `chrome-devtools-mcp`. |
| Figma MCP | the `figma-*` commands | optional (design drift) | `/plugin install figma@claude-plugins-official`, or register Figma's MCP under server key `figma`, then authenticate. Both work as they are. |

Register each MCP under the server key shown: `playwright`, `cypress`, `chrome-devtools`, `figma`, `atlassian`. The bundled commands pre-approve `mcp__<key>__*` in `allowed-tools`, and the agents can use only what their `tools` line names. With a different key, commands ask for permission (allowlist your prefix in `.claude/settings.json`) and agents don't see the server at all (add your prefix to the agent's `tools`).

Which model each tool uses per platform is in [`model-defaults.md`](.claude/skills/dispatching-subagents/references/model-defaults.md). The helper skills (caveman, humanizer, docx, and the rest) install in the Quickstart above.

## Git hooks

[`hooks/`](hooks) holds portable git hooks and matching CI workflows you can drop into any repo. They are templates, not wired to this repo. Plain POSIX `sh`, no husky and no Node. Every external tool they call is optional and skips when it is absent.

| File | Kind | Does |
|---|---|---|
| `commit-msg` | local | Enforces Conventional Commits format on the message. |
| `pre-commit` | local | Scans staged changes for secrets with gitleaks. |
| `pre-push` | local | The lint gate: your project's own check, plus Claude artifact frontmatter, markdownlint, and actionlint. |
| `pr-title.yml` | CI | Server-side PR-title format check. Mirrors `commit-msg`. |
| `gitleaks.yml` | CI | Server-side secret scan on every push and PR. |
| `claude-code-pretooluse.sh` | harness | Optional Claude Code `PreToolUse` bridge. Runs the same checks before the model's `git commit` or `git push`, and cannot be skipped with `--no-verify`. |

To install, run `sh hooks/install.sh`, which points `core.hooksPath` at `hooks/`. Then copy the CI templates into `.github/workflows/`. For the optional Claude Code harness layer, merge `hooks/claude-settings.hooks.json` into `.claude/settings.json`. Details and customization live in [`hooks/README.md`](hooks/README.md).

## Going deeper

- [`GLOSSARY.md`](GLOSSARY.md) defines the words this repo uses in a specific way: slot, dispatcher, watcher, hunting, ci-speed, flake, token bleed, spec. Read it first if the lane names look interchangeable, because they are not.
- [`model-defaults.md`](.claude/skills/dispatching-subagents/references/model-defaults.md) covers which model each task uses, per platform, and how to save tokens.
- [`CLAUDE.md`](CLAUDE.md) and [`AGENTS.md`](AGENTS.md) cover the conventions, the model policy, and how the six tools stay in sync.
- [`.claude/skills/`](.claude/skills) holds every skill. The pointer skills list their own install steps.
- To edit a command or agent, change it in `.claude/commands/` or `.claude/agents/`, then run `make sync` to regenerate the Cursor, Copilot, Kiro, OpenCode, and Codex copies.
- [`CONTRIBUTING.md`](CONTRIBUTING.md) explains how to add skills, commands, and agents, and the sync rule that keeps the mirrors honest. [`SECURITY.md`](SECURITY.md) explains how to report a security issue.

## License

MIT. See [LICENSE](LICENSE). That covers the skills, commands, agents, and docs written here.

The pointer skills (caveman, humanizer, docx, pdf, pptx, xlsx, skill-creator, doc-coauthoring, mcp-builder, figma) only record a name and an upstream link. The upstream projects carry their own licenses, some permissive and some not, and those apply once you install them.
