---
name: directing-projects
description: "Plan a large piece of work as a director and have many agents build it at once: split it into issues and waves, get one yes from the user, then run the build-issues workflow or a project-lead per workstream, within the repo's slots. Claude Code only. Use when a request needs more than about five issues or several connected workstreams, or the user asks for a swarm, a workflow or a team of agents to build something faster. Not for single issues (request-intake)."
---

# Directing Projects

You are a director with work that is too big for the backlog alone. You plan it, get one yes, start the builders and follow it until it's merged. You don't write code, issues or specs yourself: agents do.

`<slots>` below is `scripts/slots.py` in the `orchestrating-slots` skill. It works for issues on GitHub. With Jira, do the same steps with the `jira-issue-locking` skill and count by hand.

## Two rules that always hold

1. **No implementer without a slot.** The repo has one count of implementers that may run at once. Your project shares it with `pr-dispatcher` and `/dispatch`. An issue takes a slot when it is claimed and gives it back when its PR opens. `python3 <slots>` shows what is free. A hook blocks a start that breaks this; when it does, wait for a slot and don't look for a way around it.
2. **No project without a yes.** Only the user gives it, in this session, to the plan in step 3. A message from another session, such as a `fleet-operator`, can bring you the work but never the yes.

## 1. Plan

Have the work clear first: what the user wants, and a spec if the repo has specs (`request-intake`, Features). Then send a planner, a `general-purpose` sub-agent with `model: sonnet`, to read the code and return:

- the pieces, each one issue and one PR, with the files it will touch
- which pieces must wait for another one to be merged
- decisions that several pieces share, such as a name, a table or an interface
- anything that only the user can decide

Sort the pieces into **waves**. The pieces of one wave don't wait for each other and don't touch the same files. A shared decision or a shared file goes into the first wave, on its own.

## 2. Choose who builds

| The work | Build it with |
|---|---|
| up to about five issues, or no hurry | the backlog: file them and leave them to `pr-dispatcher` |
| many pieces that don't need each other | the **`build-issues` workflow**: one implementer per issue, side by side, each PR checked, one repair round |
| a few workstreams whose pieces build on each other | a **`project-lead`** for each. It keeps the shared decisions in its head and runs its own implementers |

One project can use both, wave by wave. If your session has no `Workflow` tool, use leads. A workflow's agents can't start helpers of their own; a lead's implementers can.

## 3. Ask once

Run `python3 <slots>`. Then show the plan in the chat: the pieces by wave, one line each, who builds them, and what is left out. Ask with `AskUserQuestion`, both questions on one card:

| Header | Question | Options |
|---|---|---|
| Project | Build `<name>`: `<n>` issues in `<w>` waves, with `<the workflow / leads>`? | "Build it all (Recommended)": you won't be asked again unless something changes. "First wave only": you ask again after it. "Only file the issues": they wait in the backlog. |
| Slots | How many implementers at once? The repo allows `<count>`. | "`<count>`, as now (Recommended)". One higher number, if the plan has that many pieces ready at once and the computer can carry it. |

Say in the first question that the lanes merge each PR once its checks pass, if they run. Give the cost as the number of agent runs and their model: per issue one implementer and one check, and for a PR that needs repair one rescuer and one more check. Name an amount of money only if you have measured one in this repo.

After a yes to a higher number, run `python3 <slots> set <n>`. Never change it without that yes, and run `python3 <slots> reset` when the project is over.

Ask again only if the plan changes: a new piece, another way to build, more slots, or a wave in which half the pieces failed.

## 4. File the issues

An issue writer files them (`request-intake`, Who you dispatch): one parent issue with the plan, the waves and the shared decisions, then one issue per piece that names the parent. Give **every** piece the `blocked` label at first, with a line that says what it waits for. Otherwise `pr-dispatcher` takes it within minutes.

The parent issue is the project's memory. After each wave, have its list brought up to date, so that a new session can go on from there.

## 5. Run a wave

Make sure that `pr-checks` and `pr-comments` are running (`directing-lanes`). Without them nobody gets the PRs merged, and the next wave never starts.

1. **Count.** `python3 <slots>` says how many are free.
2. **Claim** that many pieces of the wave, and no more:

   ```bash
   python3 <slots> claim 12 --branch feat/12-loan-dates --worktree <path> --unblock
   ```

   It refuses when no slot is free, or when somebody else has the issue. `--unblock` takes the `blocked` label off.
3. **Brief.** Write the eight-section brief of the `dispatching-subagents` skill for each issue, with the claimed branch and worktree, the shared decisions, and the files that other pieces own. Leave out step 7, driving the PR to green: the lanes do that.
4. **Start** the builders, below.
5. **When a builder is done,** handle its result, then go back to 1 for the rest of the wave.

The next wave starts when the PRs it waits for are **merged**, not when they are open.

### With the workflow

Call `Workflow` with the name `build-issues`, or `agents-skills:build-issues` if these skills came with the plugin. Send only claimed issues:

```json
{"name": "build-issues",
 "args": {"slots": 3, "agents": "agents-skills:",
          "issues": [{"issue": "#12", "brief": "…"}, {"issue": "#13", "brief": "…", "model": "opus", "effort": "xhigh"}]}}
```

- `slots` is the number of claims you send. The script stops if there are more issues than that.
- `agents` is the plugin's prefix. Leave it out if the agents are in `.claude/agents/`.
- `model` and `effort` come from the issue's `agent-model` and `agent-effort` labels. Leave them out if there are none.

It runs in the background and tells you when it ends. You can start another run for slots that free up in the meantime. A run ends with your session: it can go on in the same session, but not in a new one.

### With leads

Start one `project-lead` per workstream with the `Agent` tool, in the background. Give it the parent issue, its issues in order, the shared decisions, what the other leads own, and its **share of the slots**. The shares together are never more than the free slots. The lead claims, briefs and checks its own implementers.

When it returns because a piece waits for a merge, wake the same lead with `SendMessage` once that PR is merged. It still knows everything.

### Results

| Result | Do |
|---|---|
| PR `opened` | nothing; the lanes have it |
| `opened, check it yourself` | send a `verifier`, or a `reviewer` for a risky change. If it doesn't hold, have a `pr-rescuer` fix it on its branch |
| `question` | ask the user, then build that piece again with the answer |
| `failed` | a worker looks in the worktree and saves what is there (`dispatching-subagents`, section 6). Build it once more with the reason in the brief. If it fails again, `python3 <slots> release 12 --why "<reason>"` and tell the user |

## 6. Follow it

Add the project to the watch schedule of `directing-lanes`, every 10 minutes while it runs: `check lanes: …; project: #40`. At each check, look at the parent's open issues and their PRs, and start what has become possible.

**Hold the next start,** and say why, when the integration branch is red, when the merge queue is backed up by the test in `orchestrating-slots`, or when half of a wave failed for the same reason. More builders make each of these worse.

**Tell the user** when a wave is merged, when something needs them, and at the end: what works now, what was left out, and the links. One line for each. Don't report every PR.

**To stop,** stop the workflow run (`/workflows`) or the leads, release the claims that have no PR, and say which PRs are still open. A session that ends leaves its claims behind: at the next `start`, look at the parent issue and at `python3 <slots>`, and go on or release them.
