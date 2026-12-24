# Fixed-cadence alternative

Part of the `orchestrating-slots` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

When running on a recurring trigger instead of events, use two cadences:

**Queue watch (~every 5 min) — exactly two queries per tick**, then act per the state table:

```bash
# 1. your open PRs
gh pr list --assignee "$ME" --state open --limit 30 \
  --json number,title,mergeStateStatus,autoMergeRequest \
  --jq '.[] | "  #\(.number) [\(.mergeStateStatus)] auto=\((.autoMergeRequest != null)) — \(.title[0:55])"'
# 2. merged since last tick (drives close-on-merge)
gh pr list --assignee "$ME" --state merged --limit 30 --json number,title,mergedAt \
  --jq '.[] | select(.mergedAt > "<last-tick-iso>") | "  #\(.number) — \(.title[0:55])"'
```

The merged-since-last-tick diff is what makes close-on-merge reliable — multi-PR landings in one window are never missed. Note the time (`date -u +%Y-%m-%dT%H:%M:%SZ`) when each tick starts and use it as the next tick's `<last-tick-iso>`. After a restart, look back 24 hours instead: releasing an issue that is already released changes nothing.

**Orchestration round (~every 30 min), in fixed order** so state is reconciled before work is added:
1. **Reconcile** — resolve `$ME`; release locks on issues whose PR closed; check the sentinel for pause; detect stalls. A PR is stalled only when **both** hold: `updatedAt` older than the stall window (default 4h) **and** no `statusCheckRollup` entry is `IN_PROGRESS` — the second condition avoids "rescuing" PRs that are just sitting in long CI. The query is below. Rescue the *oldest* stuck PR first (oldest carry the most rebase debt and block the pipeline), skipping ahead only when a newer PR's merge would unblock the older one, or the older one has a STOP-and-report awaiting the operator. Layered recovery: rescue agent, then the lock auto-expiry as fallback.
2. **Refresh triage** — re-queue blocked issues whose dependency closed; trigger the recon top-up per the issue-filing skill if the ready queue is low.
3. **Dispatch** — compute free slots per lane, fill leaf P0→P1→P2; surface the top plumbing candidate but never auto-dispatch it.
4. **Status block** (see "End-of-round status block" in SKILL.md).
5. **Schedule the next wakeup** only in autonomous loop mode — skip when manually triggered, or you'll stack triggers.

The stall query, for the default window of 4 hours (14,400 seconds):

```bash
gh pr list --assignee "$ME" --state open --limit 30 --json number,updatedAt,statusCheckRollup --jq '.[]
  | select((now - (.updatedAt | fromdateiso8601)) > 14400
      and ([.statusCheckRollup[]? | select(.status == "IN_PROGRESS")] | length) == 0)
  | "#\(.number) last update \(.updatedAt)"'
```
