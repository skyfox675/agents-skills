# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

A **public, shareable collection of AI toolchains** — Skills and Agents — meant to be consumed by others across multiple AI coding tools (Claude Code, GitHub Copilot, Cursor). It is a content/config repo: there is no application code and no build step. The only tests cover the format of the skills and agents, and the scripts that ship inside skills (`make test`). "Correctness" here means each artifact is valid for its target tool and works when dropped into a consumer's environment.

Because it is public and reusable, every artifact must be **clean of personal and prior-project data**. No employer names, internal URLs, ticket IDs, secrets, file paths from private repos, or learnings that only make sense inside one codebase. Keep learnings *isolated* — phrased generically so they apply anywhere.

**Primary goal: extreme token savings at the highest practical accuracy.** Every authored skill operates in **caveman** mode for terse working output (reports to a person are plain, short sentences), and model spend is **tiered** — the cheapest capable model per task, with bulky mechanical work offloaded to a cheap-tier subagent and premium reserved for operator-gated hard reasoning. See [`model-defaults.md`](.claude/skills/dispatching-subagents/references/model-defaults.md).

## Repository layout

Skills and Agents are the two primary artifact types. The canonical homes are the directories Claude Code auto-discovers:

- `.claude/skills/<skill-name>/SKILL.md` — one directory per skill; `SKILL.md` holds YAML frontmatter (`name`, `description`) + the skill body. Supporting files (`references/`, scripts) live alongside it.
- `.claude/agents/<agent-name>.md` — one file per agent; frontmatter (`name`, `description`, `tools`, `model`, `effort`, `skills`, and Claude Code-only extras such as `initialPrompt`, `memory`, `color` and `hooks`) + system prompt. Ships 21 tiered worker agents (`scout` and `branch-ff` on the cheap tier; `builder`, `reviewer`, `implementer`, `pr-rescuer`, `diagnostician`, `verifier`, `design-mapper` on workhorse, `spelunker` on premium — these the commands dispatch — plus the `pr-dispatcher`, `pr-comments`, `pr-checks`, `pr-cleanup` single-lane PR watchers, the `deploy-watcher` deploy-health lane, and the `ci-speed-hunter`, `ci-flake-hunter` continuous CI lanes, the `token-bleed-hunter` token-efficiency lane and the `branch-ff` fast-forward lane, all run via `/loop`, and `dev-director`, the user's single contact for a repo, which routes requests to sub-agents, runs the lanes as background sessions and plans large projects; `project-lead`, which runs one workstream of such a project; and `fleet-operator`, the single contact for several repos, which runs a director per repo). Canonical agents live here; `make sync-agents` generates the Cursor (`.cursor/agents/`, `model`/`readonly` schema), Copilot (`.github/agents/*.agent.md`), Kiro (`.kiro/agents/`, `tools` category allowlist), OpenCode (`.opencode/agents/`, `mode`/`permission`) and Codex (`.codex/agents/*.toml`, `developer_instructions`) copies — never hand-edit those. `.codex/config.toml` is hand-maintained. Keep agents thin and point at the relevant skill for the protocol.
- `.claude/hooks/` — `agent-guard.py`, a `PreToolUse` hook that blocks commands an agent's own instructions forbid (one rules table, looked up by agent name), `session-title.py`, a `SessionStart` hook that titles a lane's session, and `hooks.json`, which wires both for the plugin only, because Claude Code ignores `hooks` in a plugin agent. It also asks `slots.py` before a director, `project-lead` or `pr-dispatcher` starts an implementer. Add a guard rule only if the agent's body already states it, with cases in `tests/test_agent_guard.py`.
- `.claude/workflows/` — saved workflows for Claude Code's `Workflow` tool, one `.js` file each. `build-issues.js` builds claimed issues side by side for a director. Only the Claude plugin carries them. Tests: `tests/test_workflows.py`.
- `.claude-plugin/marketplace.json` + `plugins/agents-skills/` (Claude Code) and `.cursor-plugin/marketplace.json` + `plugins/agents-skills-cursor/` (Cursor) and `.agents/plugins/marketplace.json` + `plugins/agents-skills-codex/` (Codex/ChatGPT; `plugin.json` at the plugin root) — this repo doubles as its own plugin marketplace for **all three** ecosystems. Same skills in each (the Agent Skills format is identical); agents and commands come from that tool's generated mirror, since their frontmatter differs. Codex plugins carry no agents or commands, so the Codex payload is skills only. The plugin payload is **generated** from `.claude/{skills,agents,commands,hooks,workflows}` by `make build-plugin` (real copies, not symlinks — Claude Code installs the plugin dir standalone, so a link escaping it would dangle); `make check-plugin` fails on drift. Never hand-edit `plugins/`. Releases are cut by `.github/workflows/release-plugin.yml`: CalVer `YYYY.M.D.N` (patch counter so same-day releases never collide), tag `v<version>`, assets = one zip per plugin + one zip per skill (the latter for Claude Desktop and ChatGPT upload). The workflow stamps versions — never bump them by hand.
- `.claude/settings.json` — repo-level Claude Code config. Currently pins `model: opus` and `includeCoAuthoredBy: false` (commits authored without the Claude co-author trailer). The `opus` pin is the maintainer's choice for sessions in this repo; it doesn't change the tiers under "Model selection policy".

When adding the first artifacts, create these directories. Top-level `README.md` is the human entry point: keep it short, and readable for people who don't code. Details go in `docs/` (`setup.md`, `commands-and-skills.md`, `agents-and-lanes.md`); a new command, skill or agent gets its table row there, and `make test` compares the agent tables with the agent files.

[`GLOSSARY.md`](GLOSSARY.md) defines the vocabulary the artifacts assume: **slot**, **dispatcher**, **watcher**, **hunting**, **ci-speed**, **flake**, **token bleed**, **spec**, plus lane, tick, primary checkout, and singleton. The watcher/hunter and speed/flake distinctions are load-bearing: several skills refuse work on the strength of them, so keep new artifacts consistent with these definitions.

## Two kinds of skill

1. **Self-contained skills** — the full instructions live here.
2. **Pointer skills** — a thin `SKILL.md` that points to an upstream project's skill (e.g. a plugin or another repo) so the *latest* version is always used. For these, **the name defined here is the contract** — keep it stable even when the upstream target moves. Document the upstream source and what the local name maps to inside the body; don't inline the upstream content (that defeats the point of pointing).

When asked to add or rename a skill, treat the `name` as a public API: renaming breaks consumers who invoke it by name.

## Cross-tool consumability

The same artifact often needs to be reachable from six tools. Keep the content authored once (canonically under `.claude/`) and expose it to the others rather than forking copies:

- **Claude Code** — reads `CLAUDE.md`, `.claude/skills/`, `.claude/agents/` natively.
- **GitHub Copilot** — reads `.github/copilot-instructions.md` (and `AGENTS.md`); agents in `.github/agents/*.agent.md`.
- **Cursor** — reads `AGENTS.md` (and `.cursor/rules/*.mdc` if you add project rules); agents in `.cursor/agents/`.
- **Kiro** — reads agents from `.kiro/agents/<name>.md` and skills from `.kiro/skills/` (the Anthropic Agent Skills format, same as `.claude/skills/`).
- **OpenCode** — reads agents from `.opencode/agents/<name>.md` and skills from `.opencode/skills/` (same Agent Skills format).
- **OpenAI Codex** (CLI, IDE extension, ChatGPT desktop app) — reads `AGENTS.md`; skills from `.agents/skills/` (same Agent Skills format); custom agents from `.codex/agents/<name>.toml` (TOML: `name`, `description`, optional `model`, `developer_instructions`); custom prompts from `~/.codex/prompts/` only. The project `.codex/` layer (agents + `.codex/config.toml`) loads only once the project is trusted. **ChatGPT** web/mobile runs skills only, via the Codex plugin or per-skill upload — no custom agents or commands.

Because Kiro, OpenCode and Codex read the **identical** skill format, `.kiro/skills`, `.opencode/skills` and `.agents/skills` are symlinks to `.claude/skills` (one source of truth) — `make sync-skills` creates/repairs them. Agents, whose frontmatter differs per tool, are **generated** copies (see below). Prefer a shared `AGENTS.md` (Copilot + Cursor both honor it) over maintaining divergent copies. If a new artifact only makes sense for one tool, say so in its body.

**Slash commands don't share a home or format** — each tool needs its own copy, so the canonical `.claude/commands/*.md` are mirrored:

- **Claude Code** — `.claude/commands/<name>.md` (YAML frontmatter: `description`, `argument-hint`, `allowed-tools`; body uses `$ARGUMENTS`).
- **Cursor** — `.cursor/commands/<name>.md` (plain markdown, **no frontmatter**; filename is the command; args = text typed after the command).
- **GitHub Copilot (VS Code)** — `.github/prompts/<name>.prompt.md` (frontmatter `description`/`argument-hint`/`agent`; body uses `${input:args}`). Copilot **CLI** does not support custom commands yet.
- **Codex** — `.codex/prompts/<name>.md` (frontmatter `description`/`argument-hint`; `$ARGUMENTS` native; every other `$` token escaped as `$$`). Users copy them to `~/.codex/prompts/` and run `/prompts:<name>`. OpenAI has deprecated custom prompts in favour of skills.

The Cursor, Copilot and Codex copies are **generated** from the Claude source — after editing any `.claude/commands/*.md`, run `make sync-commands` (or `python3 scripts/sync-commands.py`) to regenerate them; `make check-commands` exits non-zero if they've drifted (wire it into CI / a pre-commit hook). Never hand-edit the mirrors. The script also prunes mirrors whose source command was renamed or deleted. A command may share its name with a skill (`pre-flight`, `project-init`): in Claude Code the skill answers to `/<name>`, and `make build-plugin` leaves the command out of the Claude plugin, where it would hide the skill.

**Project defaults have one home.** `/project-init` stores a project's tools and placeholder values in `.claude/project-tools.json` and mirrors them into a marked block in `CLAUDE.md`/`AGENTS.md`; `/pre-flight` checks a computer against them. A new skill that needs a project value lists it under "Project bindings" and relies on that block. A new tool goes into the `TOOLS` and `LOGINS` tables of `pre-flight/scripts/preflight.py` and the topic table in `project-init/SKILL.md`; `make test` checks that they agree.

## Model selection policy

Model spend is **tiered** and Anthropic-first for reasoning. Full task→tier matrix + per-platform model IDs: [`model-defaults.md`](.claude/skills/dispatching-subagents/references/model-defaults.md).

- **Cheap / mechanical** — log scans, repo-wide searches, long listings, parsing a large command output. Haiku 5.5, or each platform's cheapest native model (Copilot MAI Code 2 Flash, Cursor Composer 2.5). **Offloaded to a cheap-tier subagent** that returns a distilled, caveman-compressed answer. Run one-line commands with short output (`ls`, `git status`) directly; a subagent costs more than their output.
- **Workhorse (default)** — the orchestration loop, verification, dev work, filing/grooming/recon. Sonnet 5.6.
- **Premium (operator-gated)** — hard, cross-cutting reasoning only, never self-escalated. Opus 5.6. The maintainer put `dev-director`, `ci-flake-hunter`, `ci-speed-hunter`, `token-bleed-hunter` and `spelunker` here.

Substitutes from other providers are acceptable **only if they match on both axes**: comparable context window (≈200K+, or 1M-class where the artifact needs it) and comparable reasoning tier — except the mechanical tier, which deliberately uses each platform's cheapest native model. State the substitution and why in the artifact when you make one.

## Conventions

- Write artifact bodies in plain, tool-neutral language. Avoid assuming a specific local environment.
- Keep frontmatter `description` action-oriented and specific — it is what each tool uses to decide when to trigger the skill/agent. Keep it under 500 characters: every session loads all of them.
- **Skills follow the [Agent Skills specification](https://agentskills.io/specification).** `make test` checks each one: frontmatter fields, name, description length, links, and a `SKILL.md` under 500 lines and 5,000 tokens. Put detail that only some runs need in `references/`, and say in `SKILL.md` when to read it.
- Validate by structure (valid frontmatter, required keys present, name unique). A script that ships inside a skill gets tests in `tests/`; run them with `make test`.
- **Specs have one format.** Anything here that writes, cites or checks a requirement spec follows the `writing-specs` skill: one HTML file per spec, permanent IDs such as `FEAT-LOAN-001.R1.S1`, and a state on every scenario. Point at that skill; don't restate its rules or invent a second format. The `figma-specs` snapshots are data, not requirement specs, and keep their own layout.
- **Token discipline for the orchestration family** (`dispatch`, `rescue`, `gh-issue-*`/`jira-issue-*` commands and their skills): operate in **caveman** mode between agents and in loop ticks to conserve tokens, write the final report to the operator in plain, short sentences, and write the durable prose a human reads — issue/ticket bodies and PR descriptions — through **humanizer** so it doesn't read AI-generated. Under both, machine-precise content (labels/fields, JQL, `gh`/MCP commands, lock markers, the `RECON OK`/`RECON-ERROR` contract, `file:line` refs, code blocks, acceptance-criteria checklists) stays byte-exact.
