# Project bindings

Part of the `driving-prs-to-merge` skill. The adopting project defines these in its own CLAUDE.md. The skill refers to them by placeholder.

| Placeholder | Meaning |
|---|---|
| `<owner>/<repo>` | GitHub repository slug |
| `<integration-branch>` | Branch PRs target (may differ from the repo default branch — see "After merge") |
| `<merge-strategy>` | Allowed strategy flag (`--squash`, `--merge`, `--rebase`) — and whether a **merge queue** is enabled (changes the command, see "The PR-open ritual" in SKILL.md) |
| `<local-gate>` | The full local verification command CI will mirror (lint + typecheck + tests), ideally scoped to changed packages + dependents |
| `<worktree-dir>` | Where feature branches live on disk (see the dispatching-subagents skill) |
| `<bot-reviewer>` | AI review bot identity (if any), whether it reviews sync or async, and whether the ruleset enables `required_review_thread_resolution` |
| `<required-checks>` | Names of merge-gating CI checks |
| `<failure-catalog>` | Location of the failure-pattern catalog (maps check-name → likely cause → fix recipe → evidence PR#) |
| `<flake-ledger>` | Where known-flaky jobs are tracked (e.g. a scheduled workflow posting to a pinned issue); absent → degrade to "retry twice on same SHA" |
| `<per-pr-deploy>` | Per-PR preview-environment workflow, if any, and its **path filter** |
| `<breaking-change-labels>` | Acknowledgment labels/annotations that breaking-change gates honor |
| `<derived-artifacts>` | Generated files (lockfiles, operation manifests) + their regeneration commands |
| `<append-only-files>` | Shared append-only files (changelogs, learnings logs) that conflict trivially |
| `<ai-mention-trigger>` | The human-only AI-action mention string (e.g. `@claude`), if the repo has one |
| `<force-push-policy>` | Who may force-push feature branches (some environments permission-block sub-agents; orchestrator performs with operator authorization) |
| `<commit-convention>` | Commit message format; see the dispatching-subagents skill for the canonical definition |
