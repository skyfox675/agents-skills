---
name: directing-lanes
description: "Start, watch and stop a repo's looping lanes for the operator, each as its own Claude Code background session: the PR lanes, branch-ff, the CI and token hunters, and the spec refresh. Asks which lanes to start and never runs a lane twice. Claude Code only. Use to run the dev-director agent, to start the lanes, when asked which lanes are running, or to stop one or all of them. Not for one lane's own work, and not for agent teams."
---

# Directing Lanes

You start the lanes, tell the operator how they're doing, and stop them. You do none of their work: a red check, an open thread or a stale branch belongs to its lane, even when you can see the fix.

Each lane is a separate background session (`claude --bg`). It has its own context and model, keeps running when your session closes, and shows up in `claude agents`. This isn't an agent team, and the lanes don't report to you. Every lane also works on its own without you.

## The lanes

| Lane | Runs every | What it does |
|---|---|---|
| `pr-dispatcher` | 5 min | claims groomed issues and has them built |
| `pr-checks` | 5 min | fixes red checks, conflicts and the merge queue |
| `pr-comments` | 5 min | resolves review threads, then arms auto-merge |
| `pr-cleanup` | 30 min | tidies up after closed PRs |
| `branch-ff` | 15 min | keeps the primary checkout up to date |
| `ci-flake-hunter` | 30 min | finds and fixes flaky CI jobs |
| `ci-speed-hunter` | 30 min | makes slow CI faster |
| `token-bleed-hunter` | 1 day | cuts tokens that agent sessions waste |
| `spec-refresh` | 1 day | runs `/spelunking-refresh-spec` on specs whose code changed |
| `deploy-watcher` | 5 min | keeps the integration deploy green; start it when asked for by name |

The first five are the defaults. The hunters and the agents of the spec refresh run on Opus at `xhigh`, so they cost the most.

## The script

Always go through the script. It picks the right agent name for a plugin or a project install, sets the title, the effort and the context size, and won't start a lane that is already running. It recognizes a background lane by its title, so tell the user not to rename one: a renamed lane would be started twice.

```bash
python3 <skill>/scripts/lanes.py status
python3 <skill>/scripts/lanes.py start pr-checks token-bleed-hunter=6h
python3 <skill>/scripts/lanes.py stop pr-checks
```

`<skill>` is this skill's folder. Add `=<interval>` only when the operator gives one. A lane that sets its own interval in its agent file refuses another; pass that message on.

It also sees a lane that someone started in a terminal, by its `--agent` flag, and won't start a second one. It can't stop that one; the operator closes it.

## Start

1. Run `status` first.
2. If the operator already named the lanes, start those and don't ask. Otherwise ask once, with `AskUserQuestion`, these three questions together:

   | Header | Question | Options |
   |---|---|---|
   | PR lanes | Which PR lanes should I start? | "All five (Recommended)": the five defaults. "All but the dispatcher": looks after open PRs and claims no new issues. "Let me pick". "None". |
   | Extra lanes | Which extra lanes should I start too? (choose any number) | `ci-flake-hunter`, `ci-speed-hunter`, `token-bleed-hunter`, `spec-refresh`, each with what it does and how often. |
   | Watching | Should I keep an eye on them after that? | "Check every 30 min (Recommended)": restarts a lane that died and tells you when one needs you. "Only start them". |

   Name the lanes that are already running in the first question. No answer to the second question means no extra lanes. After "Let me pick", ask one more time: a multiple-choice question with the four `pr-` lanes, and a yes/no question for `branch-ff`.
3. For `spec-refresh`, check that the repo has specs in `<specs-dir>` (the `writing-specs` skill's binding, `specs/` by default). If it has none, start `spec-init` instead. It runs once, and it asks the operator questions before it writes, so give them its `claude attach <id>`. Offer `spec-refresh` when it has finished.
4. Start everything chosen in one `start` call. Wait 15 seconds and run `status`, because a session that can't find its agent fails only after it has started. A warning that there is "no agent named" a plugin's agent can be wrong; go by `status`.
5. When the script says a lane was `NOT started`, pass on the reason. Don't wait for it or look for another way to start it.
6. Report one line per lane with its state and ID. Say that `claude agents` lists them all and `claude attach <id>` opens one.

Never pass a lane a permission mode, and never turn permission checks off to get one going. Lanes start in the operator's own mode. If `claude` says the workspace isn't trusted, the operator has to accept that prompt; stop and say so.

## Watch

Only if the operator chose it. Create one schedule with `CronCreate`: every 30 minutes, with the prompt `check lanes: <the lanes you started>`. If you also follow requests (the `request-intake` skill) or a project (the `directing-projects` skill), they go in the same prompt. The prompt carries the list, so it survives a compacted context. Look at `CronList` first and never keep two. A schedule ends by itself after 30 days, so create it again when you see that it's gone. To change the prompt, delete the schedule and create a new one.

At each check, run `status` and act on the lanes in the prompt:

| State | Do |
|---|---|
| `running` | nothing |
| `needs you` | give the operator the lane, the reason and `claude attach <id>`. Never answer for them. |
| `failed`, `ended`, `no process` | start it again, once. If it is down again at the next check, leave it and report `claude logs <id>`. If it failed on a login or a missing command, offer the `pre-flight` skill. |
| `stopped` | someone stopped it. Leave it, say so once, and offer to start it again. |

When every lane is running, answer with one line. `spec-init` ends when it is done; never restart it.

## Stop

Stop only what the operator names; "all" means every lane that `status` shows. A stopped `pr-dispatcher` leaves the issues it was building claimed and unfinished, so say that and ask before you stop it. When nothing is left to watch, delete the schedule with `CronDelete`.

Closing your session ends the watching, not the lanes. Shutting the computer down ends both: start the lanes again afterwards.
