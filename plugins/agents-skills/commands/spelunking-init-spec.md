---
description: Deep-dive the codebase and distil it into living HTML specs — spawn survey agents to auto-discover the domains, confirm the type and area codes with you, fan out one agent per domain to infer rules/conventions/invariants with verified file:line evidence, verify the claims, and write the specs (specs/<ID>.html + specs/codes.json) beside the code in the writing-specs format. For onboarding to or mapping an unknown/evolving app. Optional path/domain args scope the dive. Example — /spelunking-init-spec, or /spelunking-init-spec src/payments
argument-hint: "[path | domain ...] [model:sonnet|opus|fable] [effort:low|medium|high|max]"
allowed-tools: Glob, Grep, Read, Write, Edit, Bash(git rev-parse:*), Bash(git log:*)
---

# /spelunking-init-spec — map the codebase into living specs

> Operate in caveman mode (load the `caveman` skill) — a deep-dive spawns many agents over a large repo. Keep IDs, `file:line`, markup, and front matter byte-exact; the spec prose is the exception (humanizer — see the spelunking-specs skill). Write the final report to the operator in plain, short sentences.

Arguments: `$ARGUMENTS`

Parse them as:

- Optional **paths or domain names** scoping the dive (no args = the whole repo). Use a path/domain to deep-dive just that area.
- Optional `model:<tier>` / `effort:<level>`, anywhere — these pin the **recon agents'** tier (default `sonnet`; `opus` for large or tangled codebases).

Example: `/spelunking-init-spec` (whole app) · `/spelunking-init-spec src/payments billing` (scoped)

The **spelunking-specs** skill is the protocol — the auto-discovered taxonomy, how findings map to states, the extra Evidence, Conventions and Interfaces sections, and the verification bar. The **writing-specs** skill is the format — IDs, markup, versions, the template and the `render`/`check` script. Consult both before starting.

## Steps

1. **Locate the spec set.** Find `<specs-dir>` (default `specs/`). If it holds specs and a `codes.json`, read them first — a deep-dive resumes and extends the existing set rather than overwriting it (IDs are never reassigned). If it holds an older `*.spec.md` set, tell the operator and leave those files alone.

2. **Map & propose the taxonomy.** Spawn survey agent(s) to walk entry points, module/package boundaries, routes, schemas, and build config and propose the domain list **auto-discovered from the code's own vocabulary** — no seed list. Turn the domains into area and subarea codes, each with a one-line meaning, and **ask the operator to confirm the codes before writing any spec**: they become part of permanent IDs. **Detect the stack while mapping:** if behaviour is convention-, config-, or runtime-wired, the survey and authoring agents run the spelunking-specs skill's **spelunk loop** — enumerate machine-names via the framework's introspection CLI, follow them by string across source, config, and templates, and observe the live page (browser MCP + the framework's debug output) — instead of static call-graph reading. Allowlist whatever introspection CLI the stack ships in `.claude/settings.json` (a routes/container/config-debug command, a module/package list) plus the browser MCP; with no running instance or CLI access, recon degrades to static + committed config and lists runtime-only claims as open questions.

3. **Author per domain, in parallel.** Write `codes.json`, assign every spec its ID, then dispatch one `spelunker` agent per domain (per the dispatching-subagents skill, single message), each given its own IDs and the full list so cross-references resolve. Each writes `specs/<ID>.html` from the template. Every scenario is `assumed` or `problem`, never `settled`, and has a row in Evidence with a verified `file:line`.

4. **Verify, don't trust.** Run a verification pass (fresh agent / adversarial per claim) that re-reads the cited `file:line`. Confirmed claims get the current commit (`git rev-parse HEAD`) in their Evidence row; unconfirmed claims move to the spec's Open questions.

5. **Check and report.** Run the writing-specs script: `render` on each new spec, then `check` on `<specs-dir>`, until it is clean. Report the domain map (codes and spec IDs), how many scenarios are in each state, the top `problem` scenarios, and the questions for the owner. The problems are candidates the operator may file as issues (via the issue-filing skill); recon recommends, it does not auto-file or modify application code.

Run each spec's prose through the `humanizer` skill before writing (the specs are durable team docs); keep evidence, IDs, and front matter exact.
