# Commands and skills

You type a command. A skill loads by itself when your task matches it.

## Commands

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

If you installed the plugin, put `agents-skills:` after the slash, as in `/agents-skills:gh-issue`.

## project-init and pre-flight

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

## Skills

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
| `directing-projects` | How `dev-director` plans a large piece of work, gets one yes, and has many agents build it at once within the slots: with the `build-issues` workflow or a `project-lead` per workstream. Claude Code only. |
| `directing-fleets` | How `fleet-operator` runs one director per repo, passes requests to them and splits work that spans repos. Has a script that keeps the list and never starts a director twice, and a template for your own directors. Claude Code only. |
| `orchestrating-slots` | The N-slot loop that keeps a fixed number of agents working the queue. Its script `slots.py` counts the slots and claims issues, so that every agent in the repo keeps to one limit. |
| `gh-issue-filing` · `jira-issue-filing` | How to write a ticket an agent can build without asking a single follow-up question. |
| `gh-issue-locking` · `jira-issue-locking` | Claims and locks tickets so two people never double-work the same one. |
| `gh-issue-labels` · `jira-issue-fields` | The label and field control plane: priority, model tier, do-not-touch holds. |
| `grooming-issues` | Clarifies a vague ticket's intent to 90 percent before any work starts. |
| `technical-recon` | Sizes a groomed ticket: implementation approach, effort, risks. |
| `writing-specs` | How to write a spec: one HTML file in git with permanent IDs, plain-word requirements and Given/When/Then scenarios, each marked settled, assumed or problem. Comes with a template, an example, and a script that draws the scenario map and checks the file. |
| `spelunking-specs` | Digs a codebase into living specs in that format. What it finds in code stays assumed until the owner confirms it. |
| `browser-diagnosis` | Reproduces a front-end bug in whichever browser MCP is connected (Chrome, Playwright, or Cypress) and captures the evidence. |
| `figma-specs` | Tracks Figma design drift using stable IDs and a repo-owned design-to-code map, so a file reorganization does not trigger needless re-touches. |

The helper skills below come from projects maintained elsewhere. [Setup](setup.md#helper-skills) has the install prompt.

| Skill | What it does |
|---|---|
| `caveman` | Terse mode. Roughly 75 percent fewer tokens at the same accuracy. |
| `humanizer` | Strips the tell-tale signs of AI writing out of prose. |
| `skill-creator` | Builds, tests, and tunes your own skills. |
| `docx` · `pdf` · `pptx` · `xlsx` | Read and create Word, PDF, PowerPoint, and Excel files. |
| `doc-coauthoring` | Co-writes docs, specs, and proposals with a structured workflow. |
| `mcp-builder` | Builds MCP servers that connect AI tools to outside services. |
| `figma` | Points at Figma's official plugin and Dev Mode MCP for design context, tokens, and design-to-code. It powers the `figma-*` commands. |
