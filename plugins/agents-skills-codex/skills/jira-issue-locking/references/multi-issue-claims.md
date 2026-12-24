# Claiming more than one issue

Part of the `jira-issue-locking` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

## Bundled-issue locking

When one dispatch covers several issues (a lead issue plus tightly-coupled siblings fixed in the same PR), do not duplicate the full lock everywhere — duplicated worktree/branch records drift. Instead:

- **Lead issue**: full three-signal lock as in SKILL.md.
- **Each sibling**: label + assignee as normal, plus a short comment whose marker points at the lead:

```
addCommentToJiraIssue(PROJ-456, body):
  **Bundled with PROJ-123** — claimed as part of the same agent session; see the lock on PROJ-123.

  ```
  claude-lock: bundled_with=PROJ-123 operator=<accountId> at=<ISO-8601 UTC>
  ```
```

Anyone doing staleness arithmetic on a sibling follows `bundled_with` to the lead and evaluates that lock; release of the lead releases the bundle (run the release steps on every bundled issue).

## Batch claims: the race re-check

Jira has no compare-and-swap, so batch claiming is optimistic-lock-then-verify. When claiming several issues in one flow (e.g. a "claim the next 5 open issues" trigger), another operator can lock the same issue between your read and your edit. So, immediately after placing each lock, re-fetch and check for active markers:

```
# Collect all lock-marker comments on this issue
getJiraIssue(PROJ-123) → all comments whose body contains "claude-lock"

# For each operator, consider only their NEWEST marker (ignore markers older
# than the most recent "Session lock released" comment for that operator).
# If more than one operator has an active marker (placed within the current
# race window), earliest at= timestamp wins.
```

Earliest-`at=`-wins is a deterministic tiebreak both parties compute independently — no negotiation channel needed.

**If you lost, take back only what is yours.** Post a "Session lock released — lost the claim race" comment, so your marker stops counting. Leave `<claim-label>` on, because the winner's lock needs it. Jira has one assignee, so your edit may have replaced the winner: set the assignee to the `operator=` accountId in the winner's marker. Then drop the issue and take the next candidate.

Active-marker comparison: consider only the newest marker per operator and ignore any marker whose `at=` timestamp predates the most recent "Session lock released" comment from that operator (released locks leave their comment in place but are no longer active).

The re-check is required **only** in multi-claim flows; for a single-issue claim the read-then-edit window is short enough that the race is negligible, and adding the ceremony everywhere is waste. Skipping it in batch flows lets two operators silently double-claim.
