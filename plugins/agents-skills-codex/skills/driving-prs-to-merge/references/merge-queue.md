# Merge-queue operations

Part of the `driving-prs-to-merge` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

- A PR's own head CI being green proves nothing about queue success: the queue re-runs the full suite on a synthetic `gh-readonly-queue/<integration-branch>/pr-<N>-<sha>` branch (base + the entries ahead of it + the PR). **Diagnose boots from those merge-group runs, not the PR's checks.** Find them by branch name (`/pr-<N>-`): each has its own commit, so the PR's head SHA matches none of them. Any flaky merge-gating test boots whatever shares the queue group.
- Pushing to a branch already in the queue is rejected (GH006 "Branches that are queued for merging cannot be updated"), and `gh pr merge --disable-auto` does NOT dequeue. Recovery: dequeue (below) → push → re-arm `gh pr merge --auto`. A wedged queue (queued 30–40 min, branch locked, no merge-group run ever starts) needs dequeue → `gh pr update-branch` → re-arm.
- A transient hitting a merge_group run **ejects the PR AND clears auto-merge** — the PR then sits CLEAN-looking but unqueued forever. Re-arm `gh pr merge --auto` after every ejection. First make sure that it was one: a PR nobody has armed yet, or one that somebody dequeued on purpose, looks the same. Rule B in the `pr-checks` skill has the query.

## Taking a PR out of the queue

```bash
gh pr merge <PR#> --repo <owner>/<repo> --disable-auto
ID=$(gh pr view <PR#> --repo <owner>/<repo> --json id --jq .id)
gh api graphql -f query='mutation($id:ID!){dequeuePullRequest(input:{id:$id}){clientMutationId}}' -f id="$ID"
```
