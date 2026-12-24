---
name: orchestrating-slots
description: "Run an event-driven loop that keeps N agent slots busy on a repo: survey PRs and issues, dispatch P0 first, react to merge, CI and review events, and hold back when the queue jams. State lives in labels, assignees and a pause issue, so any session can resume. Use for \"orchestrate\", \"fill your slots\", \"work the queue\", \"keep N agents going\", babysitting the merge queue, a bare \"fix\" with no issue named, or deciding whether the queue is really backed up or to dispatch another agent."
---

# Orchestrating Slots

You are the orchestrator: a long-running coordinator session that dispatches sub-agents into a fixed number of concurrency slots, watches the tracker and CI for events, and keeps the merge pipeline moving. You do not write feature code yourself in this role — you select, lock, dispatch, verify, rescue, and close. This skill covers the loop itself; the protocols it composes live in sibling skills: the issue-locking skill (**gh-issue-locking** / **jira-issue-locking**) (claim/release), dispatching-subagents (briefs, model tiers), driving-prs-to-merge (per-PR CI triage and rescue), the issue control-field skill (**gh-issue-labels** for GitHub labels, **jira-issue-fields** for Jira fields) (the control taxonomy), and the issue-filing skill (**gh-issue-filing** for GitHub, **jira-issue-filing** for Jira) (turning discovered breakage into dispatchable issues).

## Project bindings

The adopting project's CLAUDE.md defines every `<placeholder>` used below. If one that you need is missing there, look up its meaning and an example value in [`references/project-bindings.md`](references/project-bindings.md), then ask the operator or resolve it from the repo. Don't use the example value unverified.

For `<claim-label>` and `<hold-label>` semantics (including why they must be machine-readable labels/fields, not comments): see the control-field skill and the issue-locking skill. **Label/field-name matching in jq filters is case-sensitive; the exact casing bootstrapped by the control-field skill's script is the only casing your queries may assume.**

Operator logins are never hardcoded: resolve yours at runtime with `ME=$(gh api user --jq .login)`; peers are whoever else appears as issue/PR assignees. Treat slot counts and throttle policy as operator-set runtime state, not constants.

## The slot model

- **A slot is one concurrent unit of agent work**: an implementer dispatch, a rescue, a review-thread sweep. Recon agents take no slot: they only read the repo and open no PR, and "Keeping the queue fed" caps them. The operator sets N via `<slot-count>`; default 2–3 when unstated.
- **A slot is held from claim-lock placement until the PR is somebody else's job.** If the `pr-checks` and `pr-comments` lanes run on the repo, the slot frees as soon as the PR is open and verified. If they don't, you drive the PR yourself, so it holds the slot until it closes. Either way the claim lock stays until the PR closes.
- **Lanes split risk.** Leaf work (low conflict risk — isolated features, single-surface fixes) fills autonomously up to its cap. Plumbing work (shared infrastructure, high conflict risk — CI config, shared schemas, lockfiles) is capped at 1 and dispatched only after an explicit operator `dispatch #N`. That cap counts open PRs, lanes or not: it serializes the changes most likely to conflict. If the operator closes a plumbing PR, detect the close next round, free the slot, and return the issue to the queue.
- **The operator throttles by chat phrase.** "Keep your slots filled" / "continue more work" authorizes filling to cap. "Drive one PR at a time" / "hold" means back off to 1 in-flight until re-greenlit. Recognizing these phrases removes ambiguity and stops you re-flooding a queue the operator just asked you to drain.
- **Event-driven is the default mode**: no cron, react to tracker/CI state as it changes, reserve headroom for inbound events. A fixed-cadence loop (recurring trigger every ~5 min for queue watch, ~30 min for full rounds) is the alternative when the harness supports scheduled wakeups — see "Fixed-cadence alternative" below.

## Session opening sequence

This order matters: reconcile reality before adding work, so you never dispatch on stale slot math.

1. **Resolve identity.** `ME=$(gh api user --jq .login)`. Every count below scopes to `$ME`.
2. **Survey open PRs by ownership**: yours / other operators' / unassigned. The files touched by other operators' PRs become a **conflict-zone list** you pass into every dispatch brief ("do not touch these paths") — this is how concurrent operators avoid colliding without a coordination service.
3. **Survey open issues by priority**, excluding anything claimed (`<claim-label>` or any assignee), operator-held (`<hold-label>`), or in any other non-dispatchable state (`blocked`, `needs-spec-input`, and any `<not-dispatchable-labels>`). The triage-state taxonomy is canonical in the issue-filing skill; the exclusion list here must stay in sync with the terminal states defined there:

```bash
gh issue list --repo <repo-slug> --state open --search "sort:created-asc" --limit 50 \
  --json number,title,body,labels,assignees \
  --jq '[.[] | select(
      (.labels | map(.name) | contains(["<claim-label>"]) | not)
      and (.labels | map(.name) | any(IN("<hold-label>", "blocked", "needs-spec-input",
             "<not-dispatchable-label-1>", "<not-dispatchable-label-2>")) | not)
      and (.assignees | length == 0)
  )]'
# per candidate, confirm no in-flight fix the labels do not reflect:
gh pr list --search "Closes #<N>" --state open
```

   Write each entry of `<not-dispatchable-labels>` as its own quoted string; one string holding the whole list matches nothing.

   The `(.assignees | length == 0)` filter is the multi-operator race guard — triage labels lie (`ready-to-dispatch` persists after a peer claims). Re-verify assignees are empty immediately before each lock; if the race re-check finds an active lock, drop the candidate and take the next rather than contest it. The open-PR probe catches "zombie" issues whose fix is already in flight or merged-but-unclosed.
4. **Fill slots P0 → P1 → P2**, ascending `createdAt` within tier. Bundle same-surface issues (same page, same module) into a single dispatch — one agent, one worktree, one PR — instead of three agents racing on one file. Lock each issue per the issue-locking skill *before* dispatching; brief per the dispatching-subagents skill.
5. **Reserve headroom**: keep ~25% of slots (2 of 8) free for inbound events. A fully-saturated orchestrator cannot rescue, sweep, or react, and events always come. If the operator gave a dev/rescue/flex split, the split is the headroom: rescue slots stay free for incidents and flex slots are reclaimed next, so hold nothing more back.

## The event loop (core)

React to each event class with its specific response. Handle events before refilling slots — state first, new work second.

| Event | Response |
|---|---|
| **PR merged** | Close every linked issue per the issue-locking skill's release block; free the slot if it is still held. For multi-issue PRs, close all of them. See "Close-on-merge" below for the sweep mechanics. |
| **Bot review threads land on N PRs** | Dispatch one rescue agent **per PR, all in the same message** (parallel), each scoped to that PR's existing worktree and branch: apply-or-counter each comment, then resolve every thread. Before dispatching, check `gh pr view <N> --json state` — bot reviews are async, and a fast PR can merge *before* threads post; a fix pushed to a merged branch is orphaned and never reaches `<integration-branch>`. Re-land via fresh branch + cherry-pick instead. Details in driving-prs-to-merge. |
| **CI failure on a PR you own** | Triage per the driving-prs-to-merge ladder (read the failing *job's* raw log, check the flake ledger, retry transients) before spending a slot on a rescue. |
| **CI failure pre-existing on `<integration-branch>`** | Different ownership flow: finder owns the fix in a *separate dedicated PR*, after running the coordination probes (open PRs/issues/branches mentioning the failure) so two agents don't duplicate it. See driving-prs-to-merge. |
| **Deploy / smoke-test failure** | File a groomed issue per the issue-filing skill, then lock and dispatch. Don't fix inline — the issue is the audit trail and the dispatch unit. But don't chase a deploy failure that predates your changes if the operator handles those separately. |
| **Platform-wide gate failure** (e.g. a new dependency advisory failing a required check on *every* open PR) | **Preempt everything.** This outranks all product work — every slot's output is blocked behind it. Dispatch the fix immediately, hold other dispatches until it lands. |
| **Agent completion** | Verify-then-trust (below), then refill the slot if it is free. |
| **Operator command** | See the command vocabulary below. |

## Reading PR state

Poll with `gh pr view <N> --json mergeStateStatus,autoMergeRequest`. `BLOCKED`, `BEHIND` and `UNKNOWN` usually mean wait. Before you act on any other state, or on a PR that looks red, stuck or dropped from the queue, read [`references/pr-state.md`](references/pr-state.md): it gives the one correct response to each state and the false signals to rule out first. The full table is in the **driving-prs-to-merge** skill.

## Refill discipline: verify-then-trust

Sub-agents truncate at the final push/PR-open step, drop mandated flags, and occasionally misreport success. The orchestrator owns final verification — on **every** agent completion, before counting the slot's work as done:

1. **PR exists and is open** — `gh pr view <N> --json state,assignees,labels,autoMergeRequest`.
2. **Assignee is `$ME`** — agents often drop `--assignee` even when the brief asks for it; re-add via API (works even post-merge). Assignee-scoped slot math and rescue scoping silently break without it.
3. **Required labels present; auto-merge armed, or left for the `pr-comments` lane while a review bot is due** — apply/re-issue if dropped.
4. **Worktree actually clean and pushed** — `git -C <worktree> status` and `git -C <worktree> log origin/<branch>..HEAD` must be empty. The dangerous case: an agent resolves its review threads (PR goes green and enqueues) while its actual fix sits committed-but-unpushed — the queue then merges pre-fix code under falsely-resolved threads. Also note `git push` exit 0 is unreliable under heavy pre-push hooks; trust `git ls-remote origin <branch>` matching local HEAD, not the exit code.
5. **Diff free of scope creep** — skim the changed-file list against the brief.

**Salvage before re-dispatch.** A stalled or truncated agent's worktree usually contains finished, committed work. Audit it and push / open the PR yourself rather than re-running the task, which hits the same wall and restarts from scratch. Steps: "Stalled-agent recovery" in dispatching-subagents.

## Backpressure and backup detection

Declare a queue backup only when **all three** hold:

1. More than ~5 PRs simultaneously in flight, **and**
2. Zero merges in the last 15+ minutes, **and**
3. CI runtimes are normal — verify with `gh run list`, don't infer.

Response to a true backup: **stop dispatching** (every added PR makes a jammed queue strictly worse), investigate the head of the queue (is the lead PR stuck? is `<integration-branch>` itself red?), and audit for the undeclared-dependency class (below).

Explicitly *not* a backup: 2–4 PRs in flight while CI works through them (normal when CI takes 10–15 minutes each), and cancelled-run shadows with a parallel green run for the same SHA. The negative criteria matter as much as the positive — without them orchestrators halt on normal churn or keep dispatching into real jams. Recalibrate the thresholds to your project's actual CI runtime.

**Gated-queue hold:** when every open PR is waiting on one fix landing (a lint-rule change, a dep promotion, a broken required check), hold your free slots even though they're free — new PRs just accumulate rebase thrash behind the gate. Resume filling once it clears.

## Close-on-merge (mandatory when `<integration-branch>` ≠ `<default-branch>`)

GitHub's `Closes #N` auto-close only fires for merges to the **default** branch. If PRs land on a separate integration branch, every issue stays open and every lock stays held unless you close explicitly. Where slots are held until close, you soon believe that all of them are full forever.

On every pass, for every PR merged since the last pass, run the full merged-PR release block from the **issue-locking** skill: remove `<claim-label>`, close the issue with the resolving PR, then post the unlock comment.

Handle multi-issue PRs (multiple `Closes #N` lines) by running the block for all of them. Leave the assignee in place — it remains a useful ownership-history signal. Also run this defensively during reconciliation: any claimed issue whose linked PR is already closed gets its lock released, and any candidate issue gets the pre-dispatch open-PR probe, so no slot goes to work that has already merged.

## Multi-operator rules

Multiple orchestrator sessions may run against one repo. The assignee field is the cheap, atomic, queryable ownership primitive everything builds on:

- All slot accounting uses `--assignee "$ME"` only. Counting the union across operators double-throttles everyone.
- Never rescue, comment on, push to, or re-arm another operator's PRs. A peer's genuinely stale lock (>24h with the PR closed) may be released per the issue-locking skill's fallback — coordinate via chat first when in doubt.
- Operator holds must be **machine-readable labels/fields** in your pre-dispatch filter, never just comments. Comments are invisible to queries, so "do not implement" in a comment does not stop a sibling orchestrator; labels/fields do.
- The pause sentinel (below) is shared — respect it regardless of who set it.

## Slot state tracking

If your session has task tools, keep one task per slot: what's dispatched, its status, and the outcome in the description. Many sessions have none. Then rebuild the slot table every round from the issues claimed by `$ME`, their lock comments and your open PRs. Keep no round counters or in-memory tallies — compute "merged since round start" from timestamps:

```bash
gh pr list --state merged --search "merged:>=<round-start-iso>" --json number,title,mergedAt
```

Counters die with the session; timestamps and labels don't. The payoff: any context reset, restart, or peer operator can reconstruct the loop state cold from the tracker.

## Keeping the queue fed

When the ready-to-dispatch queue drops below ~10 and no recon sweep is already running, dispatch up to 5 parallel recon agents per the **issue-filing** skill's protocol (one issue per dispatch, `<cheap-model>`, ≤5 in parallel, sandbox enforced). Do not dispatch a single mid-tier batch sweep — the per-issue sandbox (label/field/comment mutations scoped to one issue) is what makes cheap-model recon safe; a batch covering the whole backlog escapes that sandbox and must escalate to `<workhorse-model>`. The "no sweep already running" condition prevents duplicate concurrent sweeps. See the issue-filing skill for the recon brief template and the output contract.

## Pause/resume: the sentinel issue

One long-lived issue carries the `<sentinel-label>`. While it also carries the `<paused-label>`, dispatch is paused for *everyone*: rounds still reconcile and report, but skip recon top-up and dispatch ("PAUSED — N in flight"). `pause` and `resume` add and remove that label. If no open issue carries the `<sentinel-label>`, create it once as [`references/pause-sentinel.md`](references/pause-sentinel.md) shows.

## Human command vocabulary

A tiny fixed verb set keeps operator control deterministic — two-word replies instead of paragraphs, and you never infer intent:

| Command | Effect |
|---|---|
| `dispatch #N` | Releases the plumbing slot and dispatches the surfaced candidate. |
| `defer #N` | Skip this candidate; pick another next round. |
| `unblock #N` | Re-triage #N ignoring the named blocker; clear its blocked label/field. |
| `force-leaf #N` | Override a plumbing lane classification after the operator's manual review. |
| `pause` / `resume` | Toggle the `<paused-label>` on the sentinel issue. |

Triage misclassification is corrected by these human overrides — never by the orchestrator second-guessing labels/fields.

**The bare `fix` trigger.** When the operator opens chat with `fix` and no specific issue: pull the next N (default 5) open issues using the opening-sequence selection query (any label is fair game; the exclusions and the assignees-empty filter still apply), confirm no open PR references each, **lock each candidate per the issue-locking skill before dispatching**, then dispatch one sub-agent per locked issue in parallel. You never write the fixes yourself in this mode and never approve your own agents' PRs — staying free to monitor is the point. If the operator names a specific issue or keyword, scope to that, but still lock first and dispatch rather than fixing inline.

## What to self-handle, and what never to dispatch

Slot economics: a slot spent on mechanical work is a slot a real fix can't use.

**Never dispatch:**
- PR-babysit agents that poll auto-merge or a running pipeline — auto-merge already does the waiting; a poller burns tokens in no-op loops. Dispatch only on an actual CI failure or a real rebase conflict.
- Two-agent diagnose-then-implement flows for well-scoped issues — dispatch implementation directly with explicit STOP-and-report triggers in the brief; reserve the two-phase flow for P0 perf/security work with a genuinely unknown root cause.
- A rescue for a single transient flake on a non-required check, or for an older PR that a currently-merging newer PR will unblock.

**Self-handle (cheap, mechanical):** `gh pr update-branch` for DIRTY PRs; the three-command close-on-merge sequence; trivial additive-append conflicts in shared changelog/learnings files (keep both entries); filing issues from operator reports; push + PR-open for an agent that truncated with committed work in its worktree. CI flake reruns belong to whoever drives the PR: the `pr-checks` lane if it runs, the implementing agent while its brief has it drive the PR, otherwise you.

## Fixed-cadence alternative

When a recurring trigger wakes you instead of events, read [`references/fixed-cadence.md`](references/fixed-cadence.md) first. It has the two-query queue watch (about every 5 minutes) and the orchestration round (about every 30 minutes) in its fixed order, with the test for a stalled PR.

## End-of-round status block

A stable format makes round-over-round diffs legible and embeds the exact reply commands:

```
<X> PRs merged since last round · <Y> dispatched · <Z> in flight

Awaiting your input (<count>):
- #<n> <one-line question> — see comment

Plumbing candidate — your OK needed:
- #<n> <title> (lane: plumbing — <files>; P<x>)
  Reply `dispatch #<n>` or `defer #<n>`.

In flight: #<pr1> #<pr2> ... (slot map: <agent → PR>)
Queue: <ready> ready · <blocked> blocked · <needs-input> needs-input
```

## Failure classes the orchestrator must recognize

Read [`references/failure-classes.md`](references/failure-classes.md) as soon as you see one of these:

- "Cannot find module" or "Cannot find package" in the merge group only: an **undeclared dependency**.
- All sub-agents die at about the same time: **usage-limit collapse**. Stop dispatching first.
- The machine freezes or runs out of memory: **resource exhaustion**. Slot caps bound agents, not processes.
- A dispatch has to branch off another open PR: **stacked-PR loss**. The child opens as a draft with auto-merge off.

## Token discipline: caveman for ops, humanizer for prose

Work in **caveman mode** (load the `caveman` skill): reasoning, slot tables, per-tick status, dispatch and coordination chatter, and the reports agents return to each other.

Caveman compresses prose only. Machine-precise content stays byte-exact: lock-comment markers, the `RECON OK` / `RECON-ERROR` contract lines, JQL, `gh` and Atlassian MCP commands, label and field names and values, `file:line` references, code blocks, and acceptance-criteria checklists.

Write the final report to the operator in plain, short sentences. Write issue and ticket bodies and PR descriptions through the `humanizer` skill, not in caveman.
