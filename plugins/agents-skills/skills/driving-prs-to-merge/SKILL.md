---
name: driving-prs-to-merge
description: "Take an open PR to merge: auto-merge, mergeStateStatus, CI triage from per-job logs, transient or real failures, bot and human review threads, conflicts, merge queues, and fresh-context peer review. Use once a PR is open and must merge, when it is stuck (green but not merging, BLOCKED, DIRTY, ejected from the queue), when its CI is red or auto-merge dropped, or on \"why isn't my PR merging\", \"CI is red\", \"fix this PR\", \"the queue looks broken\"."
---

# Driving PRs to Merge

After opening any PR, the opener owns driving it to merge. No waiting for a human nudge. The loop exit condition: all required checks green AND every review thread resolved — auto-merge then fires on its own. Everything below exists to get to that state cheaply and honestly.

## Project bindings

The adopting project's CLAUDE.md defines every `<placeholder>` used below. If one that you need is missing there, look up its meaning and an example value in [`references/project-bindings.md`](references/project-bindings.md), then ask the operator or resolve it from the repo. Don't use the example value unverified.

## The PR-open ritual

Run all three immediately after opening, as one atomic ritual:

```bash
gh pr create --base <integration-branch> --title "<conventional title>" \
  --body "<... Closes #N ...>" \
  --assignee "$(gh api user --jq .login)"
gh pr view <PR#> --json assignees,labels   # verify assignee landed
gh pr merge <PR#> --auto <merge-strategy>   # merge queue active? OMIT the strategy flag — see below
```

If the assignee or required labels did not land, repair via the REST API:

```bash
gh api -X POST repos/<owner>/<repo>/issues/<PR#>/assignees -f "assignees[]=<login>"
gh api -X POST repos/<owner>/<repo>/issues/<PR#>/labels -f "labels[]=<label>"
```

Never use `gh pr edit` for repairs — it can exit 0, print a GraphQL deprecation warning, and persist *nothing*, which can leave a required title check red.

Why each step:

- **Self-assignment at creation** is the scoping mechanism when multiple operators/agents run concurrently: `gh pr list --assignee @me` is how each operator filters their in-flight work. Author is automatic; assignee is what the filter reads. (See the issue-locking skill (**gh-issue-locking** / **jira-issue-locking**) for the full multi-operator protocol.)
- **Scenario IDs in the body**: if the issue cites spec scenarios (such as `FEAT-LOAN-001.R1.S1`), list each one with the test that proves it, so a reviewer can check the PR against the spec.
- **Auto-merge at open** means the PR merges the moment gates clear, with no babysitting. If a review bot posts after the PR opens, leave it unarmed: the `pr-comments` lane arms it once the review is in.
- **Merge-queue caveat:** when a merge queue manages `<integration-branch>`, `gh pr merge --auto --squash` is *rejected by the queue and the auto-merge enrollment silently drops* — no error appears on the PR; it just never merges. Pass `--auto` with no strategy flag. This is the usual cause of auto-merge "mysteriously dropping".
- **Re-issue rule:** if auto-merge enrollment is rejected at open (e.g. a review requirement not yet satisfiable), it does NOT queue itself for later. Note it in the PR body and explicitly re-run `gh pr merge <PR#> --auto` once the blocker clears, or the green PR sits unmerged indefinitely. The command is idempotent — "already queued to merge" is confirmation, not an error.
- Never `--admin` past checks or required reviews — the sanctioned alternatives are `<breaking-change-labels>` or an honest stop-and-report (see "Meta-gates").

## Pre-flight: local gates before any push

Run `<local-gate>` before pushing — via git hooks or manually mid-development. If a hook blocks the push, fix the issue and push again; never bypass with `--no-verify`. Bypassing converts a 30-second local catch into lint/type errors landing in CI 10 minutes after the push — the prohibition exists exactly to prevent that loop. Scope the gate to changed packages and their dependents so it stays fast.

With heavy pre-push hooks, `git push` exit 0 is not proof the push landed (hook rejection can surface as exit 0 in background tasks). Verify `git ls-remote origin <branch>` matches local HEAD before claiming "pushed".

## Reading PR state: the mergeStateStatus table

`gh pr view <PR#> --json mergeStateStatus,autoMergeRequest,statusCheckRollup`

| State | Means | Your action |
|---|---|---|
| `BLOCKED` | Waiting on a required check (most commonly CI in progress). Normal. | Wait. If green-but-BLOCKED for 30+ min with zero queue activity, check **review threads first** — it is almost always unresolved threads, not a broken queue. |
| `CLEAN` | All required checks green; eligible to merge or actively in the queue. Often shows `autoMerge=false` because the queue consumed the flag. | **"CLEAN auto=false" after queue pickup means QUEUED, not broken.** `gh pr merge --auto` replying "already queued" is confirmation. Do not panic-toggle. |
| `UNKNOWN` | Being processed by the merge queue; a merge_group run is in flight. Normal. | Wait. |
| `DIRTY` | Branch conflicts with `<integration-branch>`. | Run the cheap-first rescue ladder (below). |
| `BEHIND` | Behind base but not conflicting. | Auto-rebase (if configured) or `gh pr update-branch` handles it. |
| `UNSTABLE` | A non-required check failed. | A non-required check failed; doesn't block merge by itself. Check whether it's a known advisory (no action) or a real regression (fix it — prioritize if it gates other work). |

`autoMergeRequest: null` is ambiguous (never armed OR consumed by the queue), and `mergeStateStatus` can read CLEAN/UNSTABLE while enqueued. Only GraphQL `mergeQueueEntry` is definitive:

```bash
gh api graphql -f query='query($o:String!,$r:String!,$n:Int!){
  repository(owner:$o,name:$r){ pullRequest(number:$n){
    mergeQueueEntry{ state position } autoMergeRequest{ enabledAt } } } }' \
  -f o=<owner> -f r=<repo> -F n=<PR#>
```

## CI failure triage — in this order

### 1. Read the failing job's actual log

`gh run view --log-failed` (and check-summary UIs) usually show only the aggregate/gate job that failed *because* an upstream job failed — you diagnose the cascade, not the cause. A checkout transient can look like a coverage failure this way. Fetch the specific failed job's raw log:

```bash
gh run list --branch <branch> --limit 3 --json databaseId,workflowName,conclusion
gh run view <run-id> --json jobs --jq '.jobs[] | "\(.name) → \(.conclusion // "running")"'
JOB_ID=$(gh run view <run-id> --json jobs --jq '.jobs[] | select(.name == "<JobName>") | .databaseId')
gh api "repos/<owner>/<repo>/actions/jobs/$JOB_ID/logs" | grep -E "FAIL|Error|::error" | head -20
```

Walk the pipeline chain in dependency order (e.g. deploy → DB bootstrap → smoke → E2E) so you find the FIRST real failure, not a downstream symptom.

### 2. Classify transient vs real before touching code

Rebasing or "fixing" a flake wastes rebase debt and can introduce conflicts that wouldn't otherwise exist. In order:

1. **Does the same test pass on sibling PRs / `<integration-branch>` right now?** If yes, lean transient.
2. **Is the job on `<flake-ledger>`?** Mechanical classification rule: a job is flaky iff the *same head SHA* produced both a failure and a success conclusion. On the list → retry, don't rebase.
3. **Rerun the failed job once.** Only investigate code after a second identical failure on the same SHA.
4. **Known infra transients** (e.g. checkout exit-128 "Bad credentials", registry WAF pull blocks misreported as "pull access denied" — not a rate limit, no 429) always clear on rerun; never dispatch a rescue for them. Note: `gh run rerun --failed` is rejected on superseded or in-progress runs with a misleading "workflow file may be broken" error — use a full rerun.
5. **Stale-failure shadow:** a displayed failure can be from a cancelled/superseded run. If a recent SUCCESS run exists for the same SHA, the failure is stale — nothing to fix.

### 3. Your own behavior change can break specs legitimately

If your PR changes user-facing behavior (e.g. adds a confirm dialog before delete), an existing E2E spec failing on that flow is a *real contract change*, not a flake: update the spec to walk the new UX **in the same PR**. Related trap: whole-page scans (e.g. axe accessibility) inside unrelated specs can catch UI your PR added elsewhere on the page — scope the scan to the component that spec actually tests (matching the spec's stated intent); don't suppress the rule.

### 4. Match against the failure-pattern catalog

Look the check up in `<failure-catalog>`, which maps check-name → likely cause → fix recipe → evidence PR#, so a rescue starts at the fix, not the discovery. No catalog yet, or no match: read [`references/failure-patterns.md`](references/failure-patterns.md). It has the common shapes (new lint rule, mock drift, async timing, stale preview data, cold deploy) with the fix for each. Read it too before you push an empty commit to re-trigger `<per-pr-deploy>`: path filters often make that a dead end.

## Review threads: bot review = human review

Treat `<bot-reviewer>` comments identically to human review comments. For each: (1) read it — if a suggestion looks technically wrong, *verify before agreeing or refusing* (no performative agreement, no reflexive dismissal); (2) apply the change OR reply with a reasoned counter; (3) mark the thread resolved. When the ruleset enables `required_review_thread_resolution`, **auto-merge will not fire while any thread is unresolved** — the recurring symptom is a fully green PR stuck BLOCKED with zero queue runs, which looks exactly like a broken merge queue. Check threads first.

```bash
gh api repos/<owner>/<repo>/pulls/<PR#>/comments     # all line comments (bot + human)
gh pr view <PR#> --json reviews,comments             # review summaries + top-level comments

# gh pr view has no field for review threads (reviewThreads fails as an unknown field) — use GraphQL:
gh api graphql -f query='query($o:String!,$r:String!,$n:Int!){
  repository(owner:$o,name:$r){ pullRequest(number:$n){
    reviewThreads(first:50){ nodes{ id isResolved path
      comments(first:1){ nodes{ author{login} body } } } } } } }' \
  -f o=<owner> -f r=<repo> -F n=<PR#>

# After applying or countering, resolve:
gh api graphql -f query='mutation($t:ID!){
  resolveReviewThread(input:{threadId:$t}){ thread{ isResolved } } }' -f t=<thread-node-id>
```

Three traps:

- **The async-orphan trap.** Async bots post threads minutes after PR-open; implementer agents exit before the threads exist, so the orchestrator must sweep open PRs and apply-or-counter-then-resolve on their behalf (see the orchestrating-slots skill for cadence). Worse: a fast PR can auto-merge *before* the threads post — threads land on the CLOSED PR, and a fix pushed to the merged branch is **orphaned, never reaching `<integration-branch>`** (the bug stays live while its threads show "resolved"). Before dispatching any thread-fix work, check `gh pr view <PR#> --json state`; re-land orphaned fixes via a fresh branch off `<integration-branch>` + cherry-pick.
- **Threads are a subset of findings.** Some bots put their full priority list and security review only in the PR body summary, which doesn't gate merge — a real P1 can auto-merge unaddressed if you triage only threads. Read the body summary too.
- **Resolved threads, unpushed fix.** An agent can resolve its threads (PR goes green and auto-enqueues) while the actual fix sits committed-but-unpushed — the queue merges pre-fix code under falsely-resolved threads. Verify `git -C <worktree> log origin/<branch>..HEAD` is empty before trusting resolutions.

Never post `<ai-mention-trigger>` from any agent — it is a human-only trigger; one AI session invoking another creates unsupervised loops. Enforce mechanically with a permission deny rule matching the mention string in any CLI invocation.

## Meta-gates: titles, breaking changes, honest failure

- **Title-format checks** can gate merge, and with a merge queue **one bad title boots the entire merge group containing it** (innocent green PRs get ejected alongside). For example, a check may reject subjects that begin with two or more capitals. Fix via API title edit (`gh api -X PATCH repos/<owner>/<repo>/pulls/<PR#> -f title=...`); the check re-runs on edit.
- **Breaking-change gates** (API schema diffs, unsafe migrations) get the sanctioned hatch — `<breaking-change-labels>` or an annotated in-file comment with reason — never an admin merge. The hatch leaves an audit trail; the bypass leaves nothing, and without a sanctioned hatch agents under pressure invent unsanctioned ones.
- **Honest-failure escalation:** when you genuinely cannot fix a gate (missing secret, no infra access, ambiguous intent), say so explicitly and stop. Every paper-over (`--no-verify`, skip-checks, deleting tests) converts a visible, attributable failure into invisible debt discovered later without context.

## Conflicts and DIRTY rescue — cheap-first ladder

Burn the minimum resource at each rung: an API call before an orchestrator action before an agent slot.

1. **`gh pr update-branch <PR#> --repo <owner>/<repo>`** — for DIRTY/BEHIND with zero failing checks. Succeeds (done, no agent) or fails loudly with "Cannot update PR branch due to conflicts" (a real conflict — escalate). This CLI call is fine; the GitHub web "Update branch" button on a *conflicted* PR is not — it produces a merge nobody verified.
2. **Self-handled trivial conflicts** — `<append-only-files>` conflicts resolve mechanically by keeping both entries; `<derived-artifacts>` resolve by **taking the integration branch's version, then regenerating with the project's generator** — never hand-merge generated files; commit the regen.

   ```bash
   cd <worktree>
   git fetch origin <integration-branch>
   git rebase origin/<integration-branch>
   # append-only file → keep both entries; derived artifact → checkout theirs, re-run generator
   git add <file> && git rebase --continue
   git push --force-with-lease origin <branch>
   ```

3. **Dispatched rescue agent** — only for actual code conflicts, on the PR's existing worktree/branch. See the dispatching-subagents skill for the brief template; the brief must name the failing checks, cite the catalog pattern, and include stop-and-report triggers (a failure that looks like a real regression goes to the operator, not a blind "fix" that adjusts the test).

After resolving locally, always re-run `<local-gate>` against the merged result before pushing — conflicts resolved without re-running gates ship silent semantic breakage.

**Force-push discipline.** After rebasing any already-pushed branch, the push requires `--force-with-lease` — never bare `--force` (lease protects against clobbering a concurrent push from a CI auto-rebase bot or sibling operator; recovery from a bare force-push on a shared branch requires force-pushing every downstream branch, because history is rewritten). Plain pushes apply only to never-pushed branches. Never force-push protected/integration branches — it rewrites history every open PR and CI run is based on; recovery requires force-pushing every downstream branch. Per `<force-push-policy>`, sub-agents may be permission-blocked from force pushes — the orchestrator performs them, after explicit operator authorization where required.

**Auto-rebase starvation:** only relevant if the project runs an auto-rebase automation (most don't). Never apply `do-not-rebase` proactively or at PR-open — apply it only after you observe a CI run cancelled by a rebase, then remove it once the PR nears the front of the queue. See the issue control-field skill (**gh-issue-labels** for GitHub labels, **jira-issue-fields** for Jira fields) for the opt-in rule and counter-risk.

## Merge-queue operations

A green PR head proves nothing about the queue, which re-runs the full suite on its own merge-group branch: diagnose from those runs. A transient failure there **ejects the PR AND clears auto-merge**, so re-arm `gh pr merge --auto` once you know it was ejected. Read [`references/merge-queue.md`](references/merge-queue.md) when the queue ejects a PR, when a push to a queued branch is rejected (GH006), or when the queue has not moved for 30 minutes.

## Several stuck PRs: which first

Work the **oldest first**: it carries the most rebase debt. Don't rescue a PR that is only waiting for CI. When you scan for stuck PRs or have more than one, read [`references/stuck-pr-triage.md`](references/stuck-pr-triage.md) for the query, the two exceptions to oldest-first, and what not to rescue.

## Stacked PRs

When a branch must be cut off another open PR's branch (file overlap), open the child as **draft** with `--base <parent-branch>` and do NOT enable auto-merge: an armed child can merge into the parent's branch and be lost. Read [`references/stacked-prs.md`](references/stacked-prs.md) before you open it, and again when the parent merges, for the steps that retarget and arm the child.

## Pre-existing red CI: finder owns it

Any agent encountering a failing gating signal owns getting it fixed, even if the failure pre-dates their branch, in a **separate dedicated PR** and never bundled. Read [`references/pre-existing-red-ci.md`](references/pre-existing-red-ci.md) before you start: the four probes that stop two agents fixing the same failure, the order real fix → delete → skip with a tracking issue, and when to leave a deploy failure alone.

## Fresh-context peer review

For orchestrator-dispatched work, peer review is **selective, cold, and never approves**: a reviewer comments or requests changes, never `--approve`, and never touches the assignee. Read [`references/peer-review.md`](references/peer-review.md) before you dispatch a reviewer or review a PR: what to skip, how to brief without the implementer's view, and which reviewer fits which change.

## After merge

If `<integration-branch>` is not the repo's default branch, GitHub will **not** auto-close `Closes #N` issues — the orchestrator must close them explicitly and release the issue lock, or zombie issues get re-dispatched and claim labels go stale. Protocol: see the issue-locking skill. Run the close-on-merge sweep every monitoring tick (see the orchestrating-slots skill).

## Token discipline: caveman for ops, humanizer for prose

Work in **caveman mode** (load the `caveman` skill): reasoning, slot tables, per-tick status, dispatch and coordination chatter, and the reports agents return to each other.

Caveman compresses prose only. Machine-precise content stays byte-exact: lock-comment markers, the `RECON OK` / `RECON-ERROR` contract lines, JQL, `gh` and Atlassian MCP commands, label and field names and values, `file:line` references, code blocks, and acceptance-criteria checklists.

Write the final report to the operator in plain, short sentences. Write issue and ticket bodies and PR descriptions through the `humanizer` skill, not in caveman.
