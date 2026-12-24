---
description: Refresh the codebase specs after the code has moved. Takes a spec ID, an area or a path; with no argument, picks the specs whose cited code changed. Updates scenarios and evidence, marks regressions as problems, adds and retires as needed, and raises versions. Never rewrites a settled scenario to match the code or reuses an ID. Example — /spelunking-refresh-spec FEAT-AUTH-001, or /spelunking-refresh-spec src/auth
argument-hint: "[spec ID | area | path ...] [model:sonnet|opus|fable] [effort:low|medium|high|xhigh|max]"
allowed-tools: Glob, Grep, Read, Write, Edit, Bash(git rev-parse:*), Bash(git log:*), Bash(git diff:*)
---

# /spelunking-refresh-spec — forward-refine the spec set

> Operate in caveman mode (load the `caveman` skill). Keep IDs, `file:line`, markup, and front matter byte-exact; the spec prose is the exception (humanizer — see the spelunking-specs skill). Write the final report to the operator in plain, short sentences.

Arguments: `$ARGUMENTS`

Parse them as:

- Optional **scope**: a spec ID (`FEAT-AUTH-001`), an area or area and subarea (`AUTH`, `AUTH-SESSION`), or a path. No arg = every spec with a file in its Evidence section that changed since the commit in that row (`git diff`/`git log`).
- Optional `model:<tier>` / `effort:<level>`, anywhere — pin the recon agents' tier (default: Opus at `xhigh`, from the `spelunker` agent's file; pass a model or effort on the `Agent` call only when the operator names one).

Example: `/spelunking-refresh-spec AUTH` (every auth spec) · `/spelunking-refresh-spec src/payments` · `/spelunking-refresh-spec` (whatever changed)

The **spelunking-specs** skill is the protocol and the **writing-specs** skill is the format; this command is the forward-refining pass. Consult both before starting.

## Steps

1. **Resolve scope and read existing specs first.** Select the in-scope specs from their front matter and Evidence. A refresh is a *resume*: read each spec and its cited `file:line` before changing anything — never rewrite from scratch. Found an older `*.spec.md` set with an `_index.md` instead? Stop, tell the operator, and offer `/spelunking-init-spec` for those domains; don't convert or delete it.

2. **Compare with the current code** (fan out one agent per spec or per domain, per the dispatching-subagents skill). For each scenario:
   - **Nothing it cites changed** → leave it alone. A spec with no changes gets no new version.
   - **Cited code changed, claim still holds** → update the refs and commit in Evidence.
   - **`assumed`, and the code changed on purpose** → update the scenario, with fresh evidence.
   - **`assumed`, and it looks like a regression** → set it to `problem` with the reason; do NOT rewrite it to match broken code.
   - **`settled`, and the code disagrees** → leave it alone; the owner decided it. Report the code as a candidate bug.
   - **New behavior found** → the next free number. Confirm any new code with the operator.
   - **Gone/dead** → move the ID to `retired_ids`, or set the spec's status to `Retired`; name the successor in the changelog.

3. **Verify, don't trust.** Re-read the cited `file:line` for every claim you touched; can't re-confirm ⇒ move it to Open questions.

4. **Version, check and report.** Each changed spec goes up one version step with a new `change` and a changelog row. Run the writing-specs script (`render`, then `check --base <integration-branch>`) until it is clean. Report the IDs added and retired, the state changes, and the new problems and candidate bugs (which the operator may file as issues via the issue-filing skill). Recon writes only specs; it does not modify application code.

Run any rewritten prose through the `humanizer` skill; keep evidence, IDs, and front matter exact.
