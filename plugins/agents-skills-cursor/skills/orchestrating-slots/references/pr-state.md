# Reading PR state

Part of the `orchestrating-slots` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

Poll with `gh pr view <N> --json mergeStateStatus,autoMergeRequest`. Each state has one correct response; misreading them causes pointless rescue dispatches. The canonical mergeStateStatus table with full semantics lives in the **driving-prs-to-merge** skill. Orchestration-specific notes:

| State | Orchestrator action |
|---|---|
| `BLOCKED` | Normal — wait. If green-but-BLOCKED 30+ min, check threads first (GraphQL; `gh pr view` has no field for them). |
| `CLEAN` | Often `autoMerge=false` because the queue took over. Re-run `gh pr merge <N> --auto` — "already queued" is confirmation. |
| `UNKNOWN` | Queue processing in flight — normal. |
| `DIRTY` | Try `gh pr update-branch <N>` yourself; dispatch rescue only if it returns "Cannot update PR branch due to conflicts". |
| `BEHIND` | None — auto-rebase handles it. |
| `UNSTABLE` | A non-required check failed; doesn't block merge by itself. Check whether it's a known advisory (no action) or a real regression (fix it — prioritize if it gates other work). |

**False signals to rule out before any intervention:**

- **Stale cancelled-run shadow.** GitHub aggregates check results per-*check*, not per-*run*: when run 1 for a SHA was cancelled and run 2 went green, the PR page still shows red. Verify with `gh run list --branch <branch> --workflow=<pr-ci-workflow> --limit 5` — a SUCCESS for the same SHA means the red is cosmetic.
- **Merge-queue strategy rejection.** With a merge queue enabled, arm auto-merge with **no strategy flag** (`gh pr merge <N> --auto`) — the queue rejects the flag and the enrollment *silently drops*. Diagnose queue boots from the `gh-readonly-queue/<integration-branch>/pr-<N>-<sha>` merge-group runs.
- **Silently-dropped auto-merge.** Admin-merging one PR can clear the flag on others; a transient hitting a merge_group run ejects the PR *and* clears auto-merge. Sweep for CLEAN + `autoMerge=false` each pass and re-arm. Under a merge queue, re-arm a few PRs at a time and let them merge before the next few: every PR that joins the queue rebuilds its groups and cancels the builds in flight. Skip two kinds: a PR still waiting for its review bot, which the `pr-comments` lane arms, and one that somebody took out of the queue on purpose (its newest queue event is a removal with reason `manual`; rule B in the `pr-checks` skill has the query).
- **`gh pr edit` silent no-op.** It can exit 0, print a deprecation warning, and persist nothing. Verify mutations with `gh pr view --json <field>` or use the REST API.
- **Green-but-stuck with zero queue activity** is almost always unresolved `<bot-reviewer>` threads — check threads first (GraphQL; `gh pr view` has no field for them), not the queue. See driving-prs-to-merge.
