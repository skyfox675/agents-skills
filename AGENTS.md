# AGENTS.md

Shared instructions for AI coding tools (Cursor, GitHub Copilot, OpenAI Codex, and any tool honoring `AGENTS.md`). Claude Code uses `CLAUDE.md`, which carries the same guidance — keep the two in sync; this file is the tool-neutral mirror.

## What this repository is

A **public, shareable collection of AI toolchains** — Skills and Agents — meant to be consumed by others across multiple AI coding tools (Claude Code, GitHub Copilot, Cursor). It is a content/config repo: no application code, no build step; the only tests cover the format of the skills and agents, and the scripts that ship inside skills (`make test`). "Correctness" means each artifact is valid for its target tool and works when dropped into a consumer's environment.

Because it is public and reusable, every artifact must be **clean of personal and prior-project data**: no employer names, internal URLs, ticket IDs, secrets, private file paths, or learnings that only make sense inside one codebase. Keep learnings *isolated* — phrased generically so they apply anywhere.

**Primary goal: extreme token savings at the highest practical accuracy.** Every authored skill operates in **caveman** mode for working output (reports to a person are plain, short sentences), and model spend is **tiered** (cheapest capable model per task, bulky mechanical work offloaded to a cheap-tier subagent, premium reserved for operator-gated hard reasoning) — see [`model-defaults.md`](.claude/skills/dispatching-subagents/references/model-defaults.md).

## Repository layout

- `.claude/skills/<skill-name>/SKILL.md` — one directory per skill; YAML frontmatter (`name`, `description`) + body. Supporting files (`references/`, scripts) alongside.
- `.claude/agents/<agent-name>.md` — one file per agent; frontmatter (`name`, `description`, `tools`, `model`, `effort`, `skills`, and Claude Code-only extras such as `initialPrompt`, `memory`, `color` and `hooks`) + system prompt. Ships 21 tiered worker agents (`scout` and `branch-ff` cheap; `builder`/`reviewer`/`implementer`/`pr-rescuer`/`diagnostician`/`verifier`/`design-mapper` workhorse; `spelunker` premium — these the commands dispatch — plus the `pr-dispatcher`/`pr-comments`/`pr-checks`/`pr-cleanup` single-lane PR watchers, the `deploy-watcher` deploy-health lane, and the `ci-speed-hunter`/`ci-flake-hunter` continuous CI lanes, the `token-bleed-hunter` token-efficiency lane and the `branch-ff` fast-forward lane, all run via `/loop`, and `dev-director`, the user's single contact for a repo, which routes requests to sub-agents, runs the lanes as background sessions and plans large projects; `project-lead`, which runs one workstream of such a project; and `fleet-operator`, the single contact for several repos, which runs a director per repo). Mirrored to Cursor (`.cursor/agents/`), Copilot (`.github/agents/*.agent.md`), Kiro (`.kiro/agents/`), OpenCode (`.opencode/agents/`) and Codex (`.codex/agents/*.toml`) via `make sync-agents`; never hand-edit the mirrors (`.codex/config.toml` is hand-maintained). Skills are exposed to Kiro, OpenCode and Codex (same Agent Skills format) as symlinks `.kiro/skills` / `.opencode/skills` / `.agents/skills` → `.claude/skills` via `make sync-skills`.
- `.claude/hooks/` — `agent-guard.py`, a `PreToolUse` hook that blocks commands an agent's own instructions forbid (one rules table, looked up by agent name), `session-title.py`, a `SessionStart` hook that titles a lane's session, and `hooks.json`, which wires both for the plugin only, because Claude Code ignores `hooks` in a plugin agent. It also asks `slots.py` before a director, `project-lead` or `pr-dispatcher` starts an implementer. Add a guard rule only if the agent's body already states it, with cases in `tests/test_agent_guard.py`.
- `.claude/workflows/` — saved workflows for Claude Code's `Workflow` tool, one `.js` file each. `build-issues.js` builds claimed issues side by side for a director. Only the Claude plugin carries them. Tests: `tests/test_workflows.py`.
- `.claude-plugin/marketplace.json` + `plugins/agents-skills/` (Claude Code) and `.cursor-plugin/marketplace.json` + `plugins/agents-skills-cursor/` (Cursor) and `.agents/plugins/marketplace.json` + `plugins/agents-skills-codex/` (Codex/ChatGPT, skills only) — this repo is its own plugin marketplace for all three ecosystems. The plugin payload is **generated** from `.claude/{skills,agents,commands,hooks,workflows}` via `make build-plugin`; never hand-edit it. Released by `.github/workflows/release-plugin.yml` as CalVer `YYYY.M.D.N`, tagged `v<version>`, with one zip per plugin + per-skill zips.
- `.claude/settings.json` — Claude Code config (`model: opus`, `includeCoAuthoredBy: false`). The `opus` pin is the maintainer's choice for sessions in this repo, not the default the artifacts recommend.
- `CLAUDE.md` — Claude Code's copy of this guidance.
- `README.md` — human entry point: short, and readable for people who don't code. Details go in `docs/` (`setup.md`, `commands-and-skills.md`, `agents-and-lanes.md`); a new command, skill or agent gets its table row there.
- `GLOSSARY.md` — the repo's vocabulary (slot, dispatcher, watcher, hunting, ci-speed, flake, token bleed, spec). The distinctions are load-bearing.

## Two kinds of skill

1. **Self-contained skills** — full instructions live here.
2. **Pointer skills** — a thin `SKILL.md` pointing to an upstream project's skill so the *latest* version is always used. The **name defined here is the contract** — keep it stable even when the upstream target moves. Don't inline upstream content.

Treat a skill/agent `name` as a public API: renaming breaks consumers who invoke it by name.

## Cross-tool consumability

Author content once (canonically under `.claude/`) and expose it to the other tools rather than forking copies:

- **Claude Code** — reads `CLAUDE.md`, `.claude/skills/`, `.claude/agents/`.
- **GitHub Copilot** — reads `.github/copilot-instructions.md` (points here) and this `AGENTS.md`; agents in `.github/agents/`.
- **Cursor** — reads this `AGENTS.md` (and `.cursor/rules/*.mdc` if you add project rules); agents in `.cursor/agents/`.
- **Kiro** — agents in `.kiro/agents/`, skills in `.kiro/skills/` (Anthropic Agent Skills format).
- **OpenCode** — agents in `.opencode/agents/`, skills in `.opencode/skills/` (same Agent Skills format).
- **OpenAI Codex** (CLI, IDE extension, ChatGPT desktop app) — reads this `AGENTS.md`; skills in `.agents/skills/`; custom agents in `.codex/agents/*.toml`; custom prompts from `~/.codex/prompts/` only. The project `.codex/` layer loads only once the project is trusted. ChatGPT web/mobile runs skills only (Codex plugin or per-skill upload).

**Slash commands** don't share a home or format, so the canonical `.claude/commands/*.md` are mirrored per tool by `scripts/sync-commands.py` (`make sync-commands`; `make check-commands` for CI). Never hand-edit the mirrors — regenerate them. A command may share its name with a skill (`pre-flight`, `project-init`): in Claude Code the skill answers to `/<name>`, and `make build-plugin` leaves the command out of the Claude plugin, where it would hide the skill. Filename = command name across all four:

- **Claude Code** — `.claude/commands/<name>.md` (frontmatter `description`/`argument-hint`/`allowed-tools`; `$ARGUMENTS`).
- **Cursor** — `.cursor/commands/<name>.md` (plain markdown, no frontmatter; args = text after the command).
- **GitHub Copilot (VS Code)** — `.github/prompts/<name>.prompt.md` (frontmatter `description`/`argument-hint`/`agent`; `${input:args}`). Copilot CLI does not support custom commands yet.
- **Codex** — `.codex/prompts/<name>.md` (frontmatter `description`/`argument-hint`; `$ARGUMENTS`). Copied to `~/.codex/prompts/`, run as `/prompts:<name>`. Deprecated upstream in favour of skills.

**Project defaults have one home.** `/project-init` stores a project's tools and placeholder values in `.claude/project-tools.json` and mirrors them into a marked block in `CLAUDE.md`/`AGENTS.md`; `/pre-flight` checks a computer against them. A new skill that needs a project value lists it under "Project bindings" and relies on that block. A new tool goes into the `TOOLS` and `LOGINS` tables of `pre-flight/scripts/preflight.py` and the topic table in `project-init/SKILL.md`; `make test` checks that they agree.

## Model selection policy

Model spend is **tiered** and Anthropic-first for reasoning — full task→tier matrix + per-platform model IDs in [`model-defaults.md`](.claude/skills/dispatching-subagents/references/model-defaults.md):

- **Cheap / mechanical** (log scans, repo-wide searches, long listings, parsing a large command output) — Haiku 5.5 or each platform's cheapest native model (Copilot MAI Code 2 Flash, Cursor Composer 2.5), **offloaded to a cheap-tier subagent** returning a distilled caveman answer. Run one-line commands with short output (`ls`, `git status`) directly.
- **Workhorse (default)** — orchestration loop, verification, dev work, filing/grooming/recon: Sonnet 5.6.
- **Premium (operator-gated)** — hard cross-cutting reasoning only, never self-escalated: Opus 5.6. The maintainer put `dev-director`, `ci-flake-hunter`, `ci-speed-hunter`, `token-bleed-hunter` and `spelunker` here.

Substitutes are acceptable only if they match context window (≈200K+, or 1M-class where needed) and reasoning tier — except the mechanical tier, which uses each platform's cheapest native model. State the substitution and why in the artifact.

## Conventions

- Write artifact bodies in plain, tool-neutral language; don't assume a specific local environment.
- Keep frontmatter `description` action-oriented and specific — tools use it to decide when to trigger. Keep it under 500 characters: every session loads all of them.
- Skills follow the [Agent Skills specification](https://agentskills.io/specification); `make test` checks each one. Keep `SKILL.md` under 500 lines and 5,000 tokens: put detail that only some runs need in `references/`, and say in `SKILL.md` when to read it.
- Validate by structure (valid frontmatter, required keys, unique name). A script that ships inside a skill gets tests in `tests/` (`make test`).
- **Specs have one format:** anything that writes, cites or checks a requirement spec follows the `writing-specs` skill. Don't restate its rules or invent a second format. `figma-specs` snapshots are data and keep their own layout.
- **Token discipline for the orchestration family** (`dispatch`, `rescue`, `gh-issue-*`/`jira-issue-*` commands and their skills): operate in **caveman** mode between agents and in loop ticks to conserve tokens, write the final report to the operator in plain, short sentences, and write the durable prose a human reads — issue/ticket bodies and PR descriptions — through **humanizer** so it doesn't read AI-generated. Under both, machine-precise content (labels/fields, JQL, `gh`/MCP commands, lock markers, the `RECON OK`/`RECON-ERROR` contract, `file:line` refs, code blocks, acceptance-criteria checklists) stays byte-exact.
