# Model defaults

This repo optimizes for **extreme token savings at the highest practical accuracy**. Two levers do the work: every authored skill operates in **caveman** mode between agents and in loop ticks (reports to a person are plain, short sentences — see each skill's *Token discipline* section), and model spend is **tiered** — the cheapest capable model for each task, premium reserved only for where a mistake cascades.

Models change often. Treat the **task → tier** mapping as stable; treat the **tier → model** table as defaults to update per project and platform.

## Task → tier

| Task | Tier | Why |
|---|---|---|
| Mechanical work with bulky output — log scans, repo-wide searches, long listings, fixed-command-and-parse | **cheap** (via subagent) | a wrong answer is obvious at a glance, and the raw output stays out of the main context |
| One-line commands with short output — `ls`, `git status`, one narrow `grep` | **the session you are in** | starting a subagent costs more than the output |
| Dev implementation, issue filing/grooming, technical recon, the orchestration loop, verification | **workhorse** | the bulk of real work; a Sonnet-class model handles it |
| Hard/cross-cutting reasoning the operator explicitly escalates (gnarly recon, a stuck verify, architecture calls) | **premium** (operator-gated) | only when accuracy genuinely needs it; never self-escalated (see the control-field skills) |

Default the loop **and** verification to **workhorse**; escalate to premium only on an explicit operator instruction or `agent-model:` label. Five agents always run on premium, by the maintainer's decision: `dev-director`, `ci-flake-hunter`, `ci-speed-hunter`, `token-bleed-hunter` and `spelunker`.

## Tier → model (defaults — update as availability shifts)

| Tier | Claude Code | GitHub Copilot | Cursor | Codex / ChatGPT |
|---|---|---|---|---|
| premium *(gated)* | Opus 5.6 · Fable 5.2 | Claude Opus 5.6 / GPT-6.3 Astra | Claude Opus 5.6 | `gpt-6.3-astra` |
| workhorse *(default)* | Sonnet 5.6 | Claude Sonnet 5.6 | Claude Sonnet 5.6 | `gpt-6.2-sol` |
| cheap / mechanical | Haiku 5.5 | MAI Code 2 Flash / Claude Haiku 5.5 | Composer 2.5 / Claude Haiku 5.5 | `gpt-6-luna` |

Checked against each platform's model page in December 2026. In Claude Code the agents name the tier (`sonnet`, `haiku`), not a version, so they move to the next release on their own. Through a cloud provider (Amazon Bedrock, Google Cloud, Microsoft Foundry, Claude Platform on AWS), `haiku` still means Haiku 4.5.

Reasoning tiers are **Anthropic-first** for consistent behaviour across tools. Codex serves only OpenAI models, so it substitutes the OpenAI model of matching tier (`gpt-6.2-sol` carries a 500K context in Codex, above the ≈200K floor); the **mechanical tier uses each platform's cheapest native model** — Copilot's MAI Code 2 Flash, Cursor's Composer 2.5, which its paid plans include — for maximum savings. There is deliberately **no cheap-tier label**: the cheap model is a tool-task choice the orchestrator makes for mechanical sub-steps, never a knob to force code-writing onto a model that ships subtle bugs (see `gh-issue-labels` / `jira-issue-fields`).

## Agent → effort

Each agent file sets its own `effort`. An operator's chat instruction or an `agent-effort` label overrides it for one dispatch.

| Effort | Agents | Why |
|---|---|---|
| **low** | `scout`, `builder` | a lookup or a small edit; there is little to work out |
| **medium** | `fleet-operator`, `dev-director`, `pr-dispatcher`, `pr-comments`, `pr-cleanup`, `branch-ff`, `verifier`, `design-mapper` | follows a written procedure, with some judgement on each item |
| **high** | `project-lead`, `implementer`, `reviewer`, `pr-rescuer`, `diagnostician`, `pr-checks`, `deploy-watcher` | writes code or finds a root cause, where a mistake is expensive |
| **xhigh** | `ci-flake-hunter`, `ci-speed-hunter`, `token-bleed-hunter`, `spelunker` | long investigations across many runs, sessions or files, on the premium tier |

Claude Code reads `effort` from the agent file when the agent runs as a sub-agent. A session started with `--agent` ignores it, so pass `--effort` there. `make sync-agents` writes it to Codex as `model_reasoning_effort`, except for `implementer`: in Codex the file beats the caller, and the issue's label must win. For the premium agents it also goes into Cursor's model line. Otherwise the tools document no effort field for agents, so theirs run at the tool's default. In Codex the premium agents keep the session's model, because its premium model isn't on every plan.

## Offload bulky mechanical work to a cheap-tier subagent

The orchestrator's context is the expensive one, but every subagent starts by loading a context of its own. Offload when the raw output is bulky and the answer is short: log triage, repo-wide searches, long listings, parsing a large command output. **Dispatch that to a cheap-tier subagent that returns only the distilled answer** (caveman-compressed). Run one-line commands with short output, such as `ls` or `git status`, directly. This repo's `scout` agent (read-only locator, terse output) is made for this; the caveman plugin's `caveman:cavecrew-investigator` does the same job. For anything else, dispatch a sub-agent pinned to the cheap tier per the `dispatching-subagents` skill. Reserve the workhorse/premium model for judgement, not plumbing.

## Pinning a model per tool

- **Claude Code** — `model:` on the Agent/Task dispatch (subagents), the `agent-model:*` issue label, or the `model:` command token. Default = workhorse; omit to inherit it.
- **GitHub Copilot** — `model:` in a prompt file's frontmatter. Set it only where a fixed model genuinely helps; otherwise leave it out and let the user's model picker (or the cheap tier for mechanical prompts) choose.
- **Codex** — `model` in a `.codex/agents/<name>.toml` agent file. `make sync-agents` pins only the cheap tier (`gpt-6-luna`); every other agent inherits the session model. `[agents] default_subagent_model` in `config.toml` sets a default for all spawned agents.
- **Cursor** — an agent file's `model` takes a model ID or `inherit`. `make sync-agents` pins only the cheap tier (`scout`, `branch-ff`), to `composer-2.5`; every other agent inherits the session model. Commands have no model field: state the intended tier in the command body so the user can match it.
