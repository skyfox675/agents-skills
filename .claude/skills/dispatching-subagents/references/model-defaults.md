# Model defaults

This repo optimizes for **extreme token savings at the highest practical accuracy**. Two levers do the work: every authored skill operates in **caveman** mode between agents and in loop ticks (reports to a person are plain, short sentences — see each skill's *Token discipline* section), and model spend is **tiered** — the cheapest capable model for each task, premium reserved only for where a mistake cascades.

Models change often. Treat the **task → tier** mapping as stable; treat the **tier → model** table as defaults to update per project and platform.

## Task → tier

| Task | Tier | Why |
|---|---|---|
| Mechanical work with bulky output — log scans, repo-wide searches, long listings, fixed-command-and-parse | **cheap** (via subagent) | a wrong answer is obvious at a glance, and the raw output stays out of the main context |
| One-line commands with short output — `ls`, `git status`, one narrow `grep` | **the session you are in** | starting a subagent costs more than the output |
| Dev implementation, issue filing/grooming, technical & spelunking recon, the orchestration loop, verification | **workhorse** | the bulk of real work; a Sonnet-class model handles it |
| Hard/cross-cutting reasoning the operator explicitly escalates (gnarly recon, a stuck verify, architecture calls) | **premium** (operator-gated) | only when accuracy genuinely needs it; never self-escalated (see the control-field skills) |

Default the loop **and** verification to **workhorse**; escalate to premium only on an explicit operator instruction or `agent-model:` label.

## Tier → model (defaults — update as availability shifts)

| Tier | Claude Code | GitHub Copilot | Cursor | Codex / ChatGPT |
|---|---|---|---|---|
| premium *(gated)* | Opus 4.8 · Fable 5 | Claude Opus 4.8 / GPT-5.5 | Premium mode (Opus 4.8) | `gpt-6-astra` |
| workhorse *(default)* | Sonnet 4.6 | Claude Sonnet 4.6 | Sonnet 4.6 / Composer 2.5 | `gpt-6.1-sol` |
| cheap / mechanical | Haiku 4.5 | Raptor Mini / GPT-5.4-mini / Haiku 4.5 | Auto *(free)* / Gemini 3.5 Flash / Grok Build 0.1 | `gpt-6-luna` |

Reasoning tiers are **Anthropic-first** for consistent behaviour across tools. Codex serves only OpenAI models, so it substitutes the OpenAI model of matching tier (`gpt-6.1-sol` carries a 500K context in Codex, above the ≈200K floor); the **mechanical tier uses each platform's cheapest native model** — Copilot's Raptor Mini, Cursor's free Auto — for maximum savings. There is deliberately **no cheap-tier label**: the cheap model is a tool-task choice the orchestrator makes for mechanical sub-steps, never a knob to force code-writing onto a model that ships subtle bugs (see `gh-issue-labels` / `jira-issue-fields`).

## Agent → effort

Each agent file sets its own `effort`. An operator's chat instruction or an `agent-effort` label overrides it for one dispatch.

| Effort | Agents | Why |
|---|---|---|
| **low** | `scout`, `builder`, `branch-ff` | a fixed command or a small edit; there is little to work out |
| **medium** | `pr-dispatcher`, `pr-comments`, `pr-cleanup`, `ci-speed-hunter`, `token-bleed-hunter`, `verifier`, `spelunker`, `design-mapper` | follows a written procedure, with some judgement on each item |
| **high** | `implementer`, `reviewer`, `pr-rescuer`, `diagnostician`, `pr-checks`, `ci-flake-hunter`, `deploy-watcher` | writes code or finds a root cause, where a mistake is expensive |

Claude Code reads `effort` from the agent file. `make sync-agents` writes it to Codex as `model_reasoning_effort`, except for `implementer`: in Codex the file beats the caller, and the issue's label must win. The other tools document no effort field for agents, so theirs run at the tool's default.

## Offload bulky mechanical work to a cheap-tier subagent

The orchestrator's context is the expensive one, but every subagent starts by loading a context of its own. Offload when the raw output is bulky and the answer is short: log triage, repo-wide searches, long listings, parsing a large command output. **Dispatch that to a cheap-tier subagent that returns only the distilled answer** (caveman-compressed). Run one-line commands with short output, such as `ls` or `git status`, directly. The caveman plugin's `caveman:cavecrew-investigator` agent (read-only locator, caveman output) is one ready implementation; otherwise dispatch a sub-agent pinned to the cheap tier per the `dispatching-subagents` skill. Reserve the workhorse/premium model for judgement, not plumbing.

## Pinning a model per tool

- **Claude Code** — `model:` on the Agent/Task dispatch (subagents), the `agent-model:*` issue label, or the `model:` command token. Default = workhorse; omit to inherit it.
- **GitHub Copilot** — `model:` in a prompt file's frontmatter. Set it only where a fixed model genuinely helps; otherwise leave it out and let the user's model picker (or the cheap tier for mechanical prompts) choose.
- **Codex** — `model` in a `.codex/agents/<name>.toml` agent file. `make sync-agents` pins only the cheap tier (`gpt-6-luna`); every other agent inherits the session model. `[agents] default_subagent_model` in `config.toml` sets a default for all spawned agents.
- **Cursor** — no per-command model field; the user's model selector (or **Auto**) governs. State the intended tier in the command body so the user can match it.
