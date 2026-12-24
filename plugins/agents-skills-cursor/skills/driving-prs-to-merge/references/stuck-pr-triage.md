# Several stuck PRs

Part of the `driving-prs-to-merge` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

## Stuck-PR triage query

When scanning for stuck PRs, use `--assignee @me` (the ownership signal) as the primary filter. If the agent may have dropped the assignee flag, add a secondary `--author` sweep to catch assignee-dropped PRs:

```bash
gh pr list --repo <owner>/<repo> --assignee @me --state open \
  --json number,createdAt,mergeStateStatus,statusCheckRollup \
  --jq '[.[] | select(.mergeStateStatus == "DIRTY" or
        ([.statusCheckRollup[]? | select(.conclusion=="FAILURE")] | length > 0))]
        | sort_by(.createdAt) | .[] | {n: .number, age: .createdAt}'
```

## Stuck-PR triage order

When multiple PRs are stuck, work the **oldest first** — older PRs accumulate the most rebase debt and re-fail on every new integration-branch merge; newest-first compounds that cost.

Exactly two skip-ahead exceptions: (a) a newer PR *unblocks* the older one (lint-rule or CI-infra fix the older is downstream of) — merge the unblocker first; (b) the older PR has a stop-and-report awaiting operator decision.

**What NOT to rescue** (each one spends an agent slot for nothing): auto-merge engaged and CI merely running — auto-merge handles the wait, a "babysit" agent burns tokens in no-op polling; a single flake on a non-required check — retry catches it; an older PR about to be unblocked by a newer PR currently merging — let it land.
