---
name: dispatching-subagents
description: "Turn a groomed tracker issue into a running implementation sub-agent and a merged PR: pick the issue, resolve model and effort, write the eight-section brief, launch in parallel, then verify or salvage the result. Use before you spawn a sub-agent to write code from an issue (\"work the next issues\", \"fix these bugs\", \"send an agent at #N\"), and when a dispatched agent stalls, is killed, returns failed, or reports completion."
---

# Dispatching Sub-Agents

This skill is the dispatch half of a multi-agent issue-orchestration system. It covers everything between "an issue is ready to work" and "a sub-agent has opened a PR": picking the issue, resolving model and effort, writing the brief, launching in parallel, recovering stalls, and verifying completions.

Companions in the same family: the issue-filing skill (**gh-issue-filing** for GitHub, **jira-issue-filing** for Jira) defines what a dispatchable issue looks like; the issue control-field skill (**gh-issue-labels** for GitHub labels, **jira-issue-fields** for Jira fields) defines the control taxonomy this skill reads; the issue-locking skill (**gh-issue-locking** / **jira-issue-locking**) defines the claim that must precede every dispatch; the **orchestrating-slots** skill runs the loop that calls this one; the **driving-prs-to-merge** skill defines what the agent owes after `gh pr create`.

## Project bindings

The adopting project's CLAUDE.md defines every `<placeholder>` used below. If one that you need is missing there, look up its meaning and an example value in [`references/project-bindings.md`](references/project-bindings.md), then ask the operator or resolve it from the repo. Don't use the example value unverified.

The operator login is never a binding: resolve it at session start with `gh api user --jq .login`. A hardcoded login goes stale in the template while a different operator runs the sessions.

## 1. Selecting the next issue

Apply these rules in order; each exists because its violation has a known cost:

1. **Operator-tagged priority first.** P0/P1 before P2/P3. The operator's triage outranks your assessment of interestingness.
2. **File-disjoint from in-flight PRs.** If an open PR in the merge pipeline touches file X, do not pick an issue that also touches X. Two branches editing the same file produce rebase loops and merge-queue thrash — the second PR rebuilds its base every time the first advances.
3. **File-disjoint from running agents.** If agent A is working file Y right now, agent B gets a non-Y issue. Same conflict mechanics, earlier in the pipeline. Build a quick conflict-zone map (issue → likely files, from the issue body and your repo knowledge) before each dispatch round.
4. **Bundle same-surface small fixes.** If N tiny issues all touch the same file or module (e.g. four copy-string fixes in one component), bundle them into ONE dispatch and ONE PR carrying multiple `Closes #N` lines. Review cost is per-PR, not per-line: a 4-string-edit PR costs the same review effort as a 1-string-edit PR, and one PR can't conflict with itself.
5. **Don't stack changes on a shared base file.** Avoid dispatching a second change to the same enforcement-layer or shared-base file (a common handler base, a shared config) until the first PR actually merges — the second is built on a base the first is about to invalidate.

Tie-break: when in doubt, prefer the smaller issue. A 2-line copy fix shipping beats a 200-file refactor stalled.

After picking, read the issue's control fields — they drive model and effort selection:

```bash
gh issue view <N> --json labels
```

Skip anything carrying the project's hold marker (e.g. a `do-not-dispatch` label, or the equivalent status/field in Jira) — see the control-field skill. Holds must be honored from the machine-readable field, not just remembered from comments, which a dispatch query never sees.

## 2. Resolving model and effort

Resolve both from three sources, highest precedence first: (1) an explicit operator chat instruction for this dispatch always wins, even over the issue's control fields; (2) the issue's control fields (a model field like `agent-model:*`, an effort field like `agent-effort:*`) are the persistent per-issue knob; (3) defaults — `<workhorse-model>` for anything that writes or modifies code, `<cheap-model>` only for narrow mechanical tasks where errors are immediately visible, `<premium-models>` never on your own initiative. A premium-model setting counts as the operator's explicit instruction. If still ambiguous, default to `<workhorse-model>` and proceed. Pass the model explicitly on every Agent call. Pass a set effort level as `effort` on the same call; with none set, leave `effort` out, so the level in the agent's own file applies. Where the tool has no effort setting, put the control-field skill's directive in the brief. Full taxonomy, tier rationale, and the deliberate absence of a cheap-tier setting: see the control-field skill.

**Premium-access fallback.** If an issue carries a premium-model setting and your session cannot dispatch on that model, release the claim and leave the setting in place so an operator session with access picks it up. See the control-field skill for the full fallback steps.

## 3. Lock before dispatch

Claim the issue before spawning the agent, never after — the window between dispatch and lock is exactly when concurrent operators double-claim. The claim has **three signals**: the claim marker (`<claim-label>` or the tracker's claim field), the assignee set to your resolved operator login, and a machine-parseable lock comment. Re-verify the assignee list is empty immediately before locking; queue/status markers alone are not authoritative — `ready-to-dispatch` persists after another operator claims. Full protocol, lock-comment format, and stale-expiry: see the issue-locking skill.

## 4. The dispatch brief — eight required sections

This is the core of the skill. Include all eight sections. The toolchain and hygiene blocks go in verbatim (placeholders substituted), not summarized: leaving them out is the most common cause of failed pushes.

### (a) Issue reference — the body is the spec

Tell the agent to read the issue first and treat it as the spec:

```
Run `gh issue view <N> --comments` (or the tracker's equivalent fetch)
and read the full issue and comment thread before writing any code.
The issue body is the spec.
```

Do not paraphrase the full body into the brief — paraphrased specs drift from the source of truth, and the agent then implements your summary instead of the requirement. Restate only the acceptance criteria (in section e) as a scope check.

### (b) Working environment — fresh worktree off the freshly-fetched integration branch

Verbatim commands, placeholders substituted:

```bash
git -C <repo-root> fetch origin <integration-branch>
git -C <repo-root> worktree add \
  <worktree-dir>/<descriptive-name> \
  -b <branch-convention> origin/<integration-branch>
cd <worktree-dir>/<descriptive-name>
```

Never the primary checkout, never branched from whatever happens to be checked out. Agents that work in the primary checkout collide with the orchestrator and with each other; agents that branch from a stale or wrong base ship diffs full of unrelated changes. The branch name encodes the issue number so PRs, locks, and worktrees are mutually traceable.

### (c) Toolchain prefix — hooks need the right runtime

If `<toolchain-prefix>` is non-empty, include the exact shell prefix that makes the project's git hooks runnable in a fresh non-interactive shell, and the rule that goes with it:

```
Every shell that runs `git commit` or `git push` must be prefixed with:
<toolchain-prefix>
Never use --no-verify. If a hook blocks you, fix what it is flagging.
```

Sub-agent shells are non-interactive; without the prefix the hook's runtime is missing, the hook fails confusingly, and the agent reaches for `--no-verify` — which ships exactly what the hook would have caught.

If `<toolchain-prefix>` is empty, state explicitly in the brief that no prefix is needed, but retain the `--no-verify` prohibition unconditionally.

### (d) Pre-push hygiene — verbatim block

Include this block verbatim (substitute placeholders). Each rule prevents a failed push or a merge conflict:

```
PRE-PUSH HYGIENE (non-negotiable):
1. If the project runs pre-push verification hooks (<hook-cost>): run
   `git fetch origin <integration-branch> && git rebase
   origin/<integration-branch>` immediately before every push, including
   the first. Never push on a stale base to "see if CI passes": if a
   sibling PR merged shared files while you worked, the hook runs in full
   and then rejects the push for being behind.
2. After every rebase, run `<lockfile-install-cmd>` (if the ecosystem
   has one) so new transitive dependencies from sibling merges are present
   before any local verification runs. Missing-dependency failures (any
   "not found" / "cannot find module" error your toolchain emits for an
   undeclared dep) are the most common cause of post-rebase pre-push
   failures.
3. Never commit <derived-files> — they are regenerated by post-merge
   automation; committing them causes constant merge conflicts. Do not
   `git rm` them either (they regenerate); just never `git add` them.
   Stage only your code and intentional doc edits.
4. A branch whose commits have never been on origin takes plain
   `git push -u origin <branch>` — NOT force. Force-push is only
   legitimate after rebasing an existing remote branch, and then only
   `--force-with-lease` — unless <force-push-policy> reserves force
   pushes for the orchestrator, in which case STOP and report so the
   orchestrator performs the push (see driving-prs-to-merge).
```

### (e) Scope and constraints

- Restate the acceptance criteria in your own words (this is the only sanctioned paraphrase — it is a checklist, not the spec).
- Concrete file paths IN scope.
- File areas explicitly OUT of scope, including a do-not-edit list for files owned by other operators' or agents' in-flight work.
- Conflict-awareness notes naming which sibling in-flight PRs touch related files, so the agent steers around them.
- For UI work: name `<design-source>` artifacts the agent must read and match.
- Name the `<test-layers>` layer the behaviour should be covered at — the cheapest layer that actually exercises it — and, if the project uses `<traceability-scheme>`, the ID the test must carry. With writing-specs specs, that is the ID of each scenario the issue cites; give the agent the path of the spec file, and tell it to stop and report if a cited scenario is a `problem` or the spec looks wrong, not to edit the spec.
- Forbid writes to shared append-only files (team learnings logs, changelogs) unless the issue is about them — they are chronic rebase-conflict generators when every agent appends.

### (f) Git discipline — destructive ops banned, STOP-and-report on surprises

Include verbatim:

```
GIT DISCIPLINE:
- Commit after each logical step — do not save a single large commit
  for the end. Per-step commits mean a stalled agent's worktree can be
  salvaged and resumed from the last commit in minutes rather than
  replaying the whole task from scratch.
- Never run `git reset --hard`, `git rebase -i`, `git checkout <other-branch>`,
  or any history-destroying command.
- If git state ever looks unexpected (wrong branch, commits you don't
  recognize, dirty files you didn't touch): STOP and report. Do not
  "clean up".
- Stay inside your worktree for the entire task.
```

Why the reset ban: a confused agent that runs `git reset --hard` to "clean up" unexpected state can silently destroy prior commits; recovery then needs `git fsck --unreachable`. Cheaper to ban the command than to fish objects out of the GC.

### (g) Verification and PR procedure

```
1. Run the project's local verification (lint, typecheck, tests for the
   touched packages AND their dependents; include any coverage flags CI
   enforces) and confirm green BEFORE committing the final state.
2. Commit per <commit-convention>; body ends with `Closes #<N>` (one
   line per bundled issue). If the issue cites spec scenarios, the PR
   body lists each ID with the test that proves it.
3. Rebase + `<lockfile-install-cmd>` + push, per the pre-push hygiene block.
4. gh pr create --base <integration-branch> --head <branch> \
     --title "<conventional title>" --body "<structured body with Closes #<N>>" \
     --assignee "$(gh api user --jq .login)"
   Add any labels the project requires at creation time.
5. Verify the PR landed with the correct assignee and labels:
   gh pr view <PR#> --json assignees,labels
   Repair via the REST API if anything is missing — never via `gh pr edit`
   (can exit 0 yet persist nothing).
6. Enable auto-merge immediately: <auto-merge-cmd>
   Skip this step if <bot-reviewer> posts its review after the PR opens:
   the pr-comments lane arms the PR once the review is in.
7. Drive the PR to green per the driving-prs-to-merge skill: respond to
   every review thread including <bot-reviewer>'s, fix CI, stay rebased.
   (Dispatcher: leave this step out when the pr-checks and pr-comments
   lanes run on this repo. The agent then stops at the open PR.)
```

The assignee is what `--assignee @me` filters on when multiple operators run concurrently — author is automatic, assignee is the ownership signal. Auto-merge at open means the PR merges the moment gates clear with no babysitting; verify which invocation the project's branch protection accepts, because a merge queue can reject a strategy flag and silently drop enrollment (a project's two docs can disagree for exactly this reason).

### (h) Return contract

Require the agent to report back, explicitly:

- PR number and URL.
- Files modified.
- Tests added/changed (count and layer), and the `<traceability-scheme>` IDs they prove, if applicable. The PR body lists the same IDs.
- Confirmation that the assignee and required labels are set, and that auto-merge is enabled (state which command was used) or was left for the `pr-comments` lane.
- Final `git status --short` output from the worktree (proves nothing is left uncommitted).
- Anything that needs operator clarification.

The return contract gives the orchestrator a clean handle for completion verification (section 7) and for the close-on-merge tick. Without it, agents end with a confident prose summary and the orchestrator has to forensically reconstruct what actually happened.

## 5. Parallel dispatch

If two or more selected issues are file-disjoint AND logically independent, dispatch them in the same message with multiple Agent calls so they run concurrently — serial dispatch of independent work wastes wall-clock time.

The number of concurrent sub-agents is the operator's `<slot-count>`; the **orchestrating-slots** skill has the default, and `references/shared-slots.md` in it shows how everyone in the repo keeps to one count. With more agents than the repo can merge, the pipeline backs up and every merge invalidates the other branches' bases — rebase-thrash cost exceeds the parallelism win. The cap bounds agents, not processes: each agent multiplies build-tool and test-runner concurrency, so on constrained machines also cap tool-level workers, or the host OOMs. Slot accounting and event-driven refill belong to the **orchestrating-slots** skill.

## 6. Stalled-agent recovery

Runtime watchdogs kill sub-agents after a no-progress timeout (e.g. ~600s) and report `status: failed`. A failed status does not mean lost work: the agent's worktree retains all local changes. Always audit it before re-dispatching. Read [`references/stalled-agents.md`](references/stalled-agents.md) for the audit commands, what to do with each worktree state, and the `-v2` re-dispatch.

## 7. Verify, then trust — completion checks

Agent completion reports are optimistic. Common failure modes, each with its check:

- **Truncation at the final push/PR-open step** (heavy pre-push hooks, token exhaustion — agents end mid-"Now open the PR:"). Check `gh pr list --head <branch>`; if no PR, audit the worktree per section 6 and self-handle push + PR. Re-dispatching hits the same wall.
- **Push "success" that never landed.** With pre-push hooks, `git push` exit 0 is unreliable from background shells. Verify `git ls-remote origin <branch>` matches the worktree's HEAD.
- **Committed-but-unpushed fixes behind resolved review threads.** Verify `git -C <worktree> log origin/<branch>..HEAD` is empty before trusting a "resolved" state — the queue will otherwise merge pre-fix code.
- **Dropped assignee or labels.** Agents often drop the `--assignee` flag even when the brief asks for it. After every dispatch: `gh pr view <N> --json assignees,labels` and repair via the API if missing (the REST assignee endpoint works even on merged PRs). Note that `gh pr edit` can exit 0 yet persist nothing — verify with `gh pr view --json <field>` after any edit.
- **Summary that reads like a review, not an implementation.** An implementer describing its own work as a "security review" or "analysis" is a tell that real work is sitting uncommitted in the worktree. Check `git status` immediately.
- **Wrong branch / primary checkout drift.** Verify the commits are on the expected branch in the expected worktree, not on the integration branch or the primary checkout.

Only after these checks does the PR enter the merge-driving phase — see the **driving-prs-to-merge** skill — and the issue gets closed on merge per the issue-locking skill's release protocol.

## Token discipline: caveman for ops, humanizer for prose

Work in **caveman mode** (load the `caveman` skill): reasoning, slot tables, per-tick status, dispatch and coordination chatter, and the reports agents return to each other.

Caveman compresses prose only. Machine-precise content stays byte-exact: lock-comment markers, the `RECON OK` / `RECON-ERROR` contract lines, JQL, `gh` and Atlassian MCP commands, label and field names and values, `file:line` references, code blocks, and acceptance-criteria checklists.

Write the final report to the operator in plain, short sentences. Write issue and ticket bodies and PR descriptions through the `humanizer` skill, not in caveman.

### Offload bulky mechanical work to a cheap-tier subagent

Offload when the raw output is bulky and the answer is short: log triage, repo-wide searches, long issue or PR listings, parsing a large command output. A **cheap-tier subagent** does it and returns only the distilled, caveman-compressed answer. Run a one-line command with short output (`ls`, `git status`, one narrow `grep`) yourself; a sub-agent would cost more than the output. Never escalate an offloaded mechanical sub-step to workhorse/premium "just in case". The cheap model on each platform, and a ready-made agent for this: [`references/model-defaults.md`](references/model-defaults.md).
