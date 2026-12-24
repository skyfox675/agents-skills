# Pause/resume: the sentinel issue

Part of the `orchestrating-slots` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

Chat memory doesn't survive restarts and is invisible to peers, so persistent loop state lives in one long-lived issue carrying the sentinel label/field. The presence of the `<paused-label>` on it means dispatch is paused for *everyone*; rounds still reconcile and report, but skip recon top-up and dispatch ("PAUSED — N in flight"). Operator `pause` / `resume` commands add/remove the label/field. Bootstrap once if no open issue carries the `<sentinel-label>`:

```bash
gh issue create --repo <repo-slug> \
  --title "[orch] Sentinel — DO NOT close" \
  --body "Orchestration sentinel. The presence of the <paused-label> on this issue pauses all dispatch." \
  --label "<sentinel-label>"
```

Report the creation to the operator in the end-of-round status block the first time it fires so they know the sentinel exists.
