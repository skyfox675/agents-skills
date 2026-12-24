# Pause/resume: the sentinel issue

Part of the `orchestrating-slots` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

Chat memory doesn't survive restarts and is invisible to peers, so persistent loop state lives in one long-lived issue carrying the sentinel label/field. The presence of the `<paused-label>` on it means dispatch is paused for *everyone*; rounds still reconcile and report, but skip recon top-up and dispatch ("PAUSED — N in flight"). Check it at the start of every round:

```bash
gh issue list --repo <repo-slug> --state open --label "<sentinel-label>" --json number,labels \
  --jq '.[] | {number, paused: ([.labels[].name] | index("<paused-label>") != null)}'
```

Operator `pause` / `resume` commands add/remove the label/field:

```bash
gh issue edit <sentinel#> --repo <repo-slug> --add-label "<paused-label>"      # pause
gh issue edit <sentinel#> --repo <repo-slug> --remove-label "<paused-label>"   # resume
```

If the check prints nothing, no open issue carries the `<sentinel-label>`. Bootstrap it once. The labels must exist first, or `gh issue create` fails:

```bash
gh label create "<sentinel-label>" --repo <repo-slug> 2>/dev/null || true
gh label create "<paused-label>" --repo <repo-slug> 2>/dev/null || true
gh issue create --repo <repo-slug> \
  --title "[orch] Sentinel — DO NOT close" \
  --body "Orchestration sentinel. The presence of the <paused-label> on this issue pauses all dispatch." \
  --label "<sentinel-label>"
```

Report the creation to the operator in the end-of-round status block the first time it fires so they know the sentinel exists.
