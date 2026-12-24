---
name: spelunking-specs
description: "Deep-dive an unknown or evolving codebase and distil it into living specs — spawn agents (one per discovered domain) to ingest the code, infer the rules, conventions, assumptions, and invariants, verify them against real file:line evidence, and write them as HTML specs in the writing-specs format (permanent IDs, plain-word requirements, Given/When/Then scenarios) that live in the repo beside the code and are refined forward as more code and issues appear. Behavior found in code is marked assumed until the owner confirms it, and code that drifts from its own pattern is marked a problem. For convention-, config-, or runtime-wired stacks where relationships are machine-names, hooks, events, and DI bindings rather than direct call sites, recon uses the framework's own introspection tooling and live runtime observation to recover the wiring that static reading misses — automating the manual 'spelunking' people otherwise do by hand. Use whenever you need to map, understand, or onboard to an application you don't fully know, establish or update the spec set for existing code, or asked to 'deep-dive', 'recon the codebase', 'figure out the conventions/standards', 'spec out the app', or map a framework-heavy or legacy app you can only understand by spelunking. Domains are auto-discovered (no seed list). To spec behavior that isn't built yet, or to edit one requirement by hand, use writing-specs."
---

# Spelunking: turn an unknown app into living specs

A codebase nobody has fully mapped is a liability — every new agent re-derives the same conventions, repeats the same wrong assumptions, and misses the invariants that aren't written down anywhere. Codebase recon is the deep-dive that fixes that: agents ingest the code, infer how it actually works and the standards it follows, verify each claim against real `file:line` evidence, and write it down as a set of **living specs** that live in the repo beside the code. Those specs are then refined forward — each pass and each new feature sharpens them, so the team's shared understanding compounds instead of evaporating.

These specs document **what the code does today, with evidence**, and they **flag drift** — where the code violates its own pattern — rather than silently normalising it. Domains are **auto-discovered** from the codebase, not seeded from a fixed list.

## What recon writes

Every spec is one HTML file in the **writing-specs** format. Load that skill and read its `references/format.md` first: it owns the IDs, the markup, the states, the versions, the template and the `render`/`check` script. This skill only adds how to get from code to that format.

### Domains become codes

Each discovered domain becomes an area code, and a subdomain becomes a subarea code: a `payments/` module gives `PAY`, its refunds give `PAY-REFUND`. They go in `<codes-file>` with the project's type codes. Codes end up in permanent IDs, so propose the list and get the operator's confirmation before the first spec is written.

One spec covers one slice of behavior a person would name, such as `FEAT-AUTH-SESSION-001`, "Staying signed in". A rule that spans domains gets its own spec in an area for the whole product, such as `CORE`.

### Code is evidence, not approval

Code shows what happens. It can't show that anyone wanted it. So recon never marks its own finding `settled`.

| What recon found | Where it goes |
|---|---|
| Behavior confirmed by re-reading the cited code | A scenario marked `assumed`. Reason: `Assumed: this is what the code does (src/auth/session.ts:88-140). Nobody has confirmed it is intended.` |
| Code that breaks its own pattern, contradicts another scenario, or looks like a regression | A scenario marked `problem`. Reason: what it contradicts, with both `file:line` refs |
| A claim recon couldn't confirm | Open questions, with the command or person that could settle it. Never a requirement |
| Behavior the owner confirmed, or an approved source states | `settled`, with that source named in the changelog |

A new map is mostly yellow. That is the honest result, and working through the yellow with the owner is the next step.

### Keep the code out of the requirements

A requirement says what must be true in words a non-programmer understands. Function names, files and services go in these extra sections, which come after Open questions and before the changelog:

- **Evidence**, `<section id="evidence">` — a table with one row per scenario: a link to its ID, the proof (`file:line`, an introspection command, or a runtime observation, all reproducible), and the commit it was checked against.
- **Conventions**, `<section id="conventions">` — the pattern a contributor should follow in this part of the code (naming, error handling, boundaries), each with a `file:line`.
- **Interfaces**, `<section id="interfaces">` — events, schemas and the public surface other domains depend on, linked to their spec IDs. List those specs in `related` too.

What the code relies on being true, and what must never break, are requirements like any other.

## How a deep-dive runs (spawn agents when possible)

Recon parallelises — spawn agents if the runtime allows it; otherwise do the phases inline.

1. **Map & propose the taxonomy.** One or more survey agents walk the repo (entry points, package/module boundaries, routes, schemas, build config) and propose the domain list with evidence — purely auto-discovered, no seed list. Discovery names the domains from the code's own vocabulary, not from a generic checklist. Turn the accepted domains into codes and confirm them with the operator.
2. **Author per domain, in parallel.** The dispatcher alone writes `<codes-file>` and assigns every spec ID up front, so parallel agents never take the same number. Then dispatch one agent per domain (per the dispatching-subagents skill), each with its IDs and the full list so cross-domain references resolve. Every scenario is `assumed` or `problem`, with its row in Evidence.
3. **Verify, don't trust.** Specs are agent-inferred and can hallucinate a convention that isn't there. Run a verification pass (a fresh agent, or an adversarial reviewer per finding) that re-reads the cited `file:line`. A confirmed claim gets the commit in its Evidence row and stays `assumed`. An unconfirmed one moves to Open questions.
4. **Check and report.** Run `render` on each spec and `check` on `<specs-dir>`. Then report the domain map, how many scenarios are in each state, the top problems, and the questions for the owner.

## When the wiring isn't in the call graph (the "spelunk" problem)

Some stacks don't reveal themselves to static reading. Many frameworks and platforms wire behaviour by **naming convention, hook/event systems, dependency-injection containers, and configuration that lives in a database or config store** — not by call sites you can grep. The relationships are *string machine-names*, not function references: a handler fires because it is named to match a convention, a service binds by its id in a config file, a field or component attaches to an entity by a machine-name stored in the database. Grepping for callers finds almost nothing — so people map these apps by hand: hit a page, scatter logs, guess the custom (often non-conforming) machine-names, follow each relationship to the next, and repeat until they know enough. That is **spelunking**, and it is automatable — it's a recon loop that was missing the right tools.

Three moves, run as a loop, replace the manual spelunk:

1. **Enumerate the dynamic surface with the framework's own introspection.** Most frameworks ship a CLI/console that dumps the wiring the source hides — turning "guess the machine-name" into "list the machine-names": the route table, the service/DI container, registered hooks/events/listeners, entity and field/component definitions, and the exported configuration graph. Use whatever the stack provides — a routes dump, a container or event-dispatcher debug command, a config export, a module/plugin/package list, framework system checks, or an introspection/actuator endpoint. The move is the same everywhere: ask the framework what it wired instead of guessing.
2. **Follow relationships by machine-name, not call graph.** Once introspection hands you the names — hook/handler prefixes, service ids, route names, entity/field/config machine-names — grep those *strings* across the whole tree: source, config, templates, and exported configuration. The machine-name IS the edge; the Evidence section records that name-graph explicitly.
3. **Observe runtime for what only exists at render time.** Drive the page with the browser MCP and turn on the framework's debug/inspection output — template-suggestion comments, render-tree or component dumps, query logs, route/DI debug panels. These name the template or handler that produced a given piece of output, which resolves to its preprocessor/controller, which resolves to the module/package that defined it. Read the DOM/network, then map the rendered output back to the code that produced it. This automates the "go to the page and scatter console.logs" step.

**The loop (automated spelunk):** seed from a page/route/entity → introspect to enumerate its machine-names → resolve each name to its definition and its references → for every still-unknown name, introspect or observe again → stop when the domain's name-graph closes (a pass surfaces no new unknowns). Each spec records that name-graph in its Evidence section and cites **both** the `file:line` **and** the introspection command / runtime observation that proved it — so the next agent reproduces the finding instead of re-spelunking.

**No running instance or CLI/DB access?** Recon degrades gracefully: read the source plus any exported/committed configuration files statically, keep runtime-only claims out of the requirements, and list them under Open questions with the exact introspection commands a human (or a later run with access) should run. Say so — a static-only map of a dynamically-wired app is honestly low-confidence, and pretending otherwise is the worst outcome.

## Forward-refining: specs are living, never silently rewritten

Recon is meant to run again — on a schedule, after big merges, or targeted at a changed area. On a re-run (see the `/spelunking-refresh-spec` command), read the existing specs first, then compare them with the current code. A spec is stale when a file cited in its Evidence changed after the commit in that row. Leave a spec alone when nothing it cites changed.

| What the code shows now | What to do |
|---|---|
| Cited code changed, the claim still holds | Update the refs and the commit in Evidence. A patch |
| An `assumed` scenario no longer matches, and the change looks intended | Update the scenario and its evidence. A minor version |
| An `assumed` scenario no longer matches, and it looks like a regression | Set it to `problem` with the reason. Don't rewrite it to match possibly broken code |
| A `settled` scenario no longer matches | Leave the scenario alone. The owner decided it, so report the code as a candidate bug |
| New behavior, subdomain or domain | The next free number. A new code needs the operator's confirmation |
| The behavior is gone | Move its ID to `retired_ids`, or set the whole spec to `Retired`. Name the successor in the changelog |

Every edit follows writing-specs: one version step, a new `change`, a changelog row, then `render` and `check --base`.

**Older spec sets.** A repo may still hold specs in this skill's previous format: `<number>-<slug>.spec.md` files with an `_index.md`. Don't convert, renumber or delete them on your own. Tell the operator they are there, and offer to map those domains again in the current format.

## Scope boundary

Recon writes specs (under `<specs-dir>`) and reads code; it does **not** modify application code, file issues automatically (it *recommends* `problem` scenarios for the operator to file via the issue-filing skill), or assert issue-level LoE (that is the technical-recon skill). This skill maps the codebase; it is not the issue pipeline.

## Anti-patterns

- **Marking code as `settled`.** Working code can still be wrong. Only the owner or an approved source settles a scenario.
- **Claims with no evidence.** A rule asserted without a `file:line` is a guess; it belongs in Open questions.
- **Normalising drift.** Rewriting the spec to match code that broke its own pattern hides a bug; mark it a `problem`.
- **Requirements that read like code.** "`SessionStore.touch()` updates `expires_at`" is evidence. "A session lasts 30 minutes after the last click" is a requirement.
- **One giant spec.** Specs stay small and citable; split by behavior, not by file.
- **Renumbering or deleting IDs.** Breaks every citation; retire them instead.
- **Static-only recon of a convention/DB/runtime-wired app.** Grepping call sites in a framework that wires by convention produces near-empty specs — the wiring is in machine-names, hooks, the DI container, and config. Use the framework's introspection and runtime observation (the spelunk loop), or list the gaps as open questions and say what you couldn't reach.

## Token discipline: caveman working, humanizer for the specs

Recon spawns many agents over a large codebase — operate in **caveman mode** (load the `caveman` skill) for working output (survey notes, the batch coordination, status, the report), keeping machine-precise content byte-exact (IDs, `file:line`, front matter, markup, code blocks).

But the specs are durable documents the whole team and every future agent will read — their prose is the product. Draft it naturally and run each spec through the `humanizer` skill before writing, so the spec set reads human-authored, not machine-dumped. Leave evidence, IDs, Gherkin keywords and front matter exactly as captured.
