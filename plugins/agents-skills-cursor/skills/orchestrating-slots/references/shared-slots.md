# One slot count for the whole repo

Part of the `orchestrating-slots` skill. Read it before you count or claim, when anyone else may start implementers in the same repo: the `pr-dispatcher` lane, `/dispatch`, or a project that a director runs.

All of them share one count of implementers that may run at once. A claim is what ties them together: it takes a slot, and its open PR gives the slot back. So there is one rule for everyone: **no claim, no implementer.**

On GitHub, `scripts/slots.py` in this skill counts and claims:

| Command | What it does |
|---|---|
| `slots.py` | prints the slots, the claims that hold one, and what is free |
| `slots.py claim <N> --branch <branch> --worktree <path>` | places the whole lock: label, assignee and lock comment. Refuses when no slot is free, when the issue is held, closed or taken, or when somebody else claimed it at the same moment. Two sessions on one computer can't take the same slot. `--unblock` also takes the `blocked` label off |
| `slots.py release <N> --why "<reason>"` | gives up a claim that will get no PR. For one whose PR has closed, use the release steps in `gh-issue-locking` |
| `slots.py check <N> …` | are these claimed by you, within the count? A hook asks this before `pr-dispatcher`, `dev-director` or a `project-lead` starts an implementer |
| `slots.py set <n>`, `slots.py reset` | changes the count on this computer, or goes back to the project's own |

**Whose number counts.** The one set on this computer (`git config agents.slots`), else the project's `slot-count`, else 3. A slot is what this computer can carry, so it belongs to the computer. Only the operator changes it: when they give a number in chat or in a command, record it with `set`, so that every session sees it.

**It counts as if the PR lanes run.** Without `pr-checks` and `pr-comments` you drive the PR yourself, so keep the slot until the PR closes.

**What it doesn't count:** work on a PR that is already open, such as a repair or a rescue, and reviews, checks and lookups. The lanes have their own small limits for fixes.

**Other names.** It uses `agent-claimed`, `claude-lock:` and `do-not-dispatch`, or the project's own values for `claim-label`, `lock-marker` and `hold-label` from `.claude/project-tools.json`. If the project's names are only in its CLAUDE.md, have `/project-init` save them first.

**Jira:** the script can't read it. Claim by the `jira-issue-locking` skill, and count your claimed issues without a PR by hand.
