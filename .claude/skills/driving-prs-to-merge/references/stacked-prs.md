# Stacked PRs

Part of the `driving-prs-to-merge` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

When a branch must be cut off another open PR's branch (file overlap): open the child as **draft** with `--base <parent-branch>` and do NOT enable auto-merge. If auto-merge is armed early, GitHub squash-merges the child into the parent *feature branch*; a later parent rebase+force-push can silently erase the child's commit from the merge chain — losing the work entirely. Draft state is the mechanical guard. After the parent merges (`gh pr view <parent#> --json mergedAt`):

```bash
git fetch origin <integration-branch> pull/<parent#>/head:refs/remotes/origin/pr-<parent#>
# replay only your own commits: a squash merge gave the parent's work a new commit, so a plain rebase conflicts
git rebase --onto origin/<integration-branch> "$(git merge-base origin/pr-<parent#> HEAD)"
git push --force-with-lease origin <branch>
gh api -X PATCH repos/<owner>/<repo>/pulls/<PR#> -f base=<integration-branch>  # GitHub may have retargeted automatically — check first
gh pr ready <PR#>
gh pr merge <PR#> --auto <merge-strategy>     # engage auto-merge NOW (queue → no strategy flag)
```
