# Agents and lanes

An agent is an AI worker with one job. A lane is the one area of work an agent owns, usually on a timer. [Words like slot, watcher and hunter](../GLOSSARY.md) have a fixed meaning here.

Jump to: [the director](#dev-director-one-contact-for-everything) · [large projects](#large-projects-many-builders-at-once) · [several repos](#fleet-operator-several-repos) · [run one lane](#run-one-lane) · [all agents](#all-agents) · [what lanes may do](#guard-hook)

## dev-director: one contact for everything

```text
claude --agent dev-director --effort medium
```

From the plugin, run `claude --agent agents-skills:dev-director --effort medium start`. Then tell it what you want, in your own words. It doesn't write code: sub-agents and lanes do the work, and it brings back their questions, answers and news.

| You bring | What happens |
|---|---|
| a question | a sub-agent reads the code and you get the answer, with where it is in the code |
| a bug | a sub-agent traces it and files an issue that is ready to build |
| a feature | you get the questions that matter, then ready issues; with a spec first if the repo has specs |
| a spec | a sub-agent turns it into the repo's format in a draft PR. Your yes in the chat releases it, and its issues follow |
| something large | you get a plan, and after your yes [many agents build it at once](#large-projects-many-builders-at-once) |
| an existing issue, a stuck PR, a broken environment | it goes to the agent or lane that handles it |

Once an issue is in the backlog, the lanes take over: `pr-dispatcher` has it built, and the PR lanes get it merged.

**The lanes.** The director asks which ones you want and starts each, with [these flags](#run-one-lane), as its own [background session](https://code.claude.com/docs/en/agent-view).

- **PR lanes, on by default:** `pr-dispatcher`, `pr-checks`, `pr-comments`, `pr-cleanup` and `branch-ff` (every 15 minutes).
- **Extra lanes, if you pick them:** `ci-flake-hunter`, `ci-speed-hunter`, `token-bleed-hunter` (once a day) and a daily `/spelunking-refresh-spec`. If the repo has no specs yet, it runs `/spelunking-init-spec` once instead. These run on Opus at `xhigh` and cost the most.
- **Watching, if you want it:** every 30 minutes it restarts a lane that died, tells you when one needs you, and reports news on your requests.

`claude agents` lists the lanes and `claude attach <id>` opens one. Ask the director for `status`, or tell it to `stop` a lane or all of them. The lanes keep running when you close the director, and stop when the computer shuts down. They start in your own permission mode, so a lane that needs an approval waits for you.

In a background session, Claude Code keeps file edits out of your main checkout. A lane may therefore be unable to save its memory notes there.

## Large projects: many builders at once

Ask `dev-director` for something that needs more than about five tickets, or say that you want many agents on it. It then works in this order:

1. A sub-agent reads the code and splits the work into tickets and [waves](../GLOSSARY.md#wave). The tickets of one wave don't touch the same files and don't wait for each other.
2. You see the plan and answer one card: build it all, only the first wave, or only file the tickets. You also choose how many builders run at once. Nothing starts before your yes.
3. The builders start, up to the free [slots](../GLOSSARY.md#slot). The PR lanes merge what is ready, and the next wave follows.

The director picks how each wave gets built:

| | For | How it works |
|---|---|---|
| `build-issues` workflow | many tickets that don't need each other | One `implementer` per ticket, side by side. A `verifier` checks each PR, and a `pr-rescuer` repairs one that doesn't hold, once. Follow it with `/workflows`. |
| `project-lead` | a few workstreams whose tickets build on each other | One lead per workstream. It settles the shared decisions, runs its own implementers and checks their PRs. Those implementers can start helpers too. |

**Slots are a hard limit.** The repo has one count of builders at once, shared by the project, `pr-dispatcher` and `/dispatch`. A ticket takes a slot when it is claimed, and gives it back when its PR opens. The count is 3 unless you change it: tell the director, or save it for the project with `/project-init`. A [hook](#guard-hook) blocks a builder without a claimed ticket or beyond the count, and the workflow refuses more tickets than slots. The hook works for tickets on GitHub. With Jira the agents count by hand.

**What it costs.** Each ticket is one implementer run and one check. A PR that needs repair takes two more runs. More builders at once finish sooner, and use up your plan's limit faster.

A workflow and the leads end when you close the director. The tickets, claims and PRs stay on GitHub, and the next director goes on from the parent ticket.

## fleet-operator: several repos

If you work in more than one repo, `fleet-operator` is the one place to ask. Start it in the folder above your repos:

```text
claude --agent agents-skills:fleet-operator --effort medium start
```

It asks which repos belong to the fleet and starts a director for each, as a [background session](https://code.claude.com/docs/en/agent-view) of its own. Then tell it what you want. It sends the request to the right director and brings back the answer. If something touches several repos, it splits the work, and the repo that owns the shared part goes first.

```text
fleet-operator            one session, above the repos
└─ dev-director           one session per repo
   ├─ pr-dispatcher …     its lanes, each a session of its own
   │  └─ implementer      builds one ticket
   │     └─ scout         helps the implementer
   └─ project-lead        one per workstream of a large project
      └─ implementer
         └─ scout
```

- **Your yes stays yours.** Claude Code never treats a message from another session as your approval. So a director asks for a plan or a merge in its own window. The operator tells you the question and gives you the command that opens it: `claude attach <id>`.
- **How deep it goes.** From the operator to the last helper that is five levels. Claude Code allows three levels of sub-agents below one session by default, and that is enough, because each director and lane is a session of its own. `/pre-flight` warns you if your limit is lower.
- **Your own directors.** A fleet can also have a director for infrastructure, security or a handbook. Ask the operator to add one. It works from [this template](../.claude/skills/directing-fleets/references/director-template.md).
- **The list** of directors is in `.claude/fleet.json`, in the folder where you started the operator. It holds folder names and what each director owns.
- **It keeps running.** The directors and their lanes go on when you close the operator, and stop when the computer shuts down.

The operator runs best from the plugin. Its folder is usually not a repo, so agents you copied into a project aren't found there.

## Run one lane

To ask for work in plain words, or to start several lanes at once, use [`dev-director`](#dev-director-one-contact-for-everything). To run one lane yourself, give it a session of its own:

```text
claude --agent pr-checks --effort high --autocompact 200k
```

Six lanes start their own loop, so there is nothing to type after that. The others wait for you to give an interval, such as `/loop 10m start`.

| Lane | Runs every | Flags |
|---|---|---|
| `pr-checks` | 5 min | `--effort high --autocompact 200k` |
| `pr-dispatcher`, `pr-comments` | 5 min | `--effort medium --autocompact 200k` |
| `pr-cleanup` | 30 min | `--effort medium` |
| `ci-flake-hunter`, `ci-speed-hunter` | 30 min | `--effort xhigh --autocompact 500k` |
| `deploy-watcher` | you choose | `--effort high --autocompact 200k` |
| `token-bleed-hunter` | you choose | `--effort xhigh` |
| `branch-ff` | you choose | `--effort medium --autocompact 100k` |

To change an interval, edit `initialPrompt` in the agent's file. Don't type a second `/loop`: both would run. The loop lasts as long as the session. A lane that another session starts as a sub-agent can't keep a schedule, so it runs one tick and reports.

### Why the flags matter

The agent files carry the same values as `effort` and `autoCompactWindow`, but Claude Code applies those only to a sub-agent. A session started with `--agent` takes its model from the file, and its effort from your saved settings unless you pass `--effort`.

`--autocompact` sets how full the context gets before Claude Code summarizes it. A lane that runs all day costs less with a small window, and the hunters need more history. For a sub-agent, `autoCompactWindow` can only lower the window.

### From the plugin

Use the full name and start the loop yourself, because Claude Code ignores `initialPrompt` in a plugin's agents: run `claude --agent agents-skills:pr-checks --effort high --autocompact 200k`, then type `/loop 5m start`.

### Session titles

`fleet-operator`, `dev-director`, the PR lanes, `ci-speed-hunter`, `ci-flake-hunter` and `branch-ff` title their session after the lane and the repo, such as `🔄 PR-Checks: library`. To use a name of your own, start the lane with `-n "my name"`.

### Memory

Every lane except `pr-cleanup` and `branch-ff`, plus `implementer`, `pr-rescuer` and `reviewer`, keeps notes between sessions in `.claude/agent-memory/<agent>/` of the repo they run in. Commit that folder to share the notes with your team, or add it to `.gitignore`. In a public repo, ignore it.

### Guard hook

[`.claude/hooks/agent-guard.py`](../.claude/hooks/agent-guard.py) checks each command of the agents below before it runs, and blocks the ones their instructions already forbid. It catches slips and is not a sandbox, so keep your branch protection and permission rules.

| Agents | Blocked |
|---|---|
| `implementer`, `pr-rescuer`, `pr-checks`, `pr-comments`, `pr-cleanup`, `deploy-watcher`, and the three hunters | `--no-verify`, a force-push without a lease, `gh pr merge --admin` |
| `implementer` | also `git reset --hard`, `git rebase -i`, and starting another `implementer` |
| `deploy-watcher` | also `git revert` |
| `branch-ff` | anything but a fast-forward |
| `fleet-operator`, `dev-director`, `project-lead` | commits, pushes, new issues and PRs, merging |
| `project-lead`, `pr-dispatcher` | starting an `implementer` without a claimed issue, or beyond the slots |
| `dev-director` | also starting an `implementer` itself, a `build-issues` run with an unclaimed issue or beyond the slots, and any other workflow that starts implementers |
| `reviewer` | approving a PR, commits, pushes, and writes outside its own notes |
| `diagnostician` | AWS calls that change something or read a secret, commits, pushes, new PRs |

The guard and the session titles are hooks and need `python3`. They come with the plugin, and with the `.claude/` folder if you copy that into a project, where they run once you have trusted the folder. If you copy agents to `~/.claude/agents/` instead, copy the scripts to `~/.claude/hooks/` and change the paths in each agent's `hooks` field.

## All agents

These are the workers the commands spawn, plus the single-lane watchers and CI hunters you run continuously with `/loop`. Each one runs on the cheapest model that fits, which is how heavy work stays cheap. The canonical agents live in `.claude/agents/`. Running `make sync-agents` generates the Cursor (`.cursor/agents/`), Copilot (`.github/agents/`), Kiro (`.kiro/agents/`), OpenCode (`.opencode/agents/`), and Codex (`.codex/agents/`) copies, so every supported tool gets them.

| Agent | Tier | Backs | What it does |
|---|---|---|---|
| `scout` | cheap | every command | Read-only `file:line` locator, the mechanical-offload worker. |
| `builder` | workhorse | small dispatches | Surgical one- or two-file edits. Refuses bigger scope. |
| `reviewer` | workhorse | `/dispatch`, pre-merge | Adversarial diff review, tagged by severity. |
| `implementer` | workhorse | `/dispatch` dev slots | Builds one issue, writes tests, opens a PR. |
| `pr-dispatcher` | workhorse | `/loop` dev lane | Keeps dev slots full. Claims groomed issues, spawns `implementer`, and refills the slot as soon as the PR opens. Run it with `pr-checks` and `pr-comments`, which take the PR from there. |
| `fleet-operator` | workhorse | you | Your one contact for several repos. Starts a director per repo, passes on requests, splits work that spans repos. Claude Code only. |
| `dev-director` | premium | you | Your one contact for a repo. Routes questions, bugs, features and specs to the right sub-agent, reports back, runs the lanes, and plans large projects. Never codes. Claude Code only. |
| `project-lead` | workhorse | `dev-director` | Runs one workstream of an approved project: claims its issues within the slots, briefs an `implementer` for each, checks the PRs. Never codes. |
| `pr-rescuer` | workhorse | `/rescue` | Unsticks stuck PRs and red CI. |
| `pr-comments` | workhorse | `/loop` review lane | Drives bot and human review threads to resolved, then arms auto-merge. |
| `pr-checks` | workhorse | `/loop` CI lane | Keeps checks green and the merge queue healthy. Head-green is not queue-green. |
| `pr-cleanup` | workhorse | `/loop` cleanup lane | Post-merge janitor. Closes issues, releases locks, reclaims local disk. |
| `deploy-watcher` | workhorse | `/loop` deploy lane | Keeps the integration deploy green by fixing forward. Re-runs transients, opens fix PRs for real breaks, hands them to the PR lanes. |
| `ci-speed-hunter` | premium | `/loop` CI-speed lane | Mines CI timing and cuts wall-clock latency without losing coverage. |
| `ci-flake-hunter` | premium | `/loop` CI-flake lane | Root-causes flaky jobs and fixes them forward. Never masks. |
| `token-bleed-hunter` | premium | `/loop` token lane | Finds token bleed in agent sessions from OTel and transcripts, fixes it in harness config, and verifies the saving after merge. |
| `branch-ff` | cheap | `/loop` fast-forward lane | Keeps the primary checkout current with `pull --ff-only`. Alerts, never clobbers. |
| `diagnostician` | workhorse | `use-aws`, `use-chrome`, recon | Read-only AWS and browser repro that returns evidence. |
| `verifier` | workhorse | dispatch, recon, spelunking | Verify-then-trust gate. Trusts no claim unchecked. |
| `spelunker` | premium | `/spelunking-init-spec` | Maps one domain of a codebase into specs. |
| `design-mapper` | workhorse | `/figma-init-spec` | Maps one Figma domain into drift-resistant design specs. |
