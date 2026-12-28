# Project bindings

Part of the `orchestrating-slots` skill. The adopting project defines these in its own CLAUDE.md. The skill refers to them by placeholder.

| Binding | Meaning | Example |
|---|---|---|
| `<integration-branch>` | Branch all PRs target | `dev` |
| `<default-branch>` | Repo default branch | `main` |
| `<repo-slug>` | Repo slug for `gh --repo` | `org/repo` |
| `<worktree-dir>` | Where agent worktrees live, branched off fresh `origin/<integration-branch>` | `.worktrees/<branch>` — see the dispatching-subagents skill for the full definition |
| `<lockfile-install-cmd>` | Lockfile-frozen install | `<package-manager> install --frozen-lockfile` — see the dispatching-subagents skill |
| `<pr-ci-workflow>` | PR CI workflow filename (for stale-run checks) | `pr-checks.yml` |
| `<required-checks>` | Which check names gate merge (needed to read UNSTABLE) | `CI Summary` required — see the driving-prs-to-merge skill for the canonical definition |
| `<bot-reviewer>` | Review bot whose threads may gate merge via `required_review_thread_resolution` | a code-review bot |
| `<claim-label>` | Active-work lock label/field — see the issue-locking skill for semantics | `agent-claimed` |
| `<hold-label>` | Operator-hold label/field — see the control-field skill for semantics | `do-not-dispatch` |
| `<not-dispatchable-labels>` | Additional labels/fields that exclude an issue from dispatch (project extras beyond `blocked` and `needs-spec-input`); case must exactly match what the bootstrap script created | `needs-triage`, `wontfix` (examples — adapt to your label/field set) |
| `<sentinel-label>` | Label/field marking the pause-sentinel issue | `orch:sentinel` |
| `<paused-label>` | Label/field whose presence on the sentinel pauses all dispatch | `orch:paused` |
| `<slot-count>` and lane caps | Total concurrency N, on this computer in `git config agents.slots`, for the project under `slot-count`; leaf/plumbing split | 8 total; 4 leaf + 1 plumbing under cron mode |
| Cadence tunables | Stall window, backup threshold, lock expiry — calibrate to actual CI runtime | 4h stall, >5 PRs + 15 min no-merge backup, 24h lock expiry (assumes 10–15 min CI) |
