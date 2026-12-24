# Fresh-context peer review

Part of the `driving-prs-to-merge` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

For orchestrator-dispatched work, peer review is **selective, cold, and never approves**:

- **Selective:** skip for trivial changes (typo, lint, single-line tweak, copy, dead-code delete, fixture-only) — CI plus implementer verification is the bar there. Review what carries risk.
- **Cold:** brief the reviewer with *no implementer context* — "Review PR #N with no prior context; read the diff and linked issue independently; verify the change resolves the **issue's reported behavior**, not merely that the diff looks correct; check `<the project's hard rules>`." Prefixing "the implementer says this works" anchors the reviewer and defeats the point.
- **Never `--approve`:** reviewers use `gh pr review --comment` or `--request-changes` only. Approval-by-proxy satisfies human-review branch protection without any human in the loop; express positive verdicts as comments.
- **Hands-off:** reviewers never modify the PR assignee (it is the multi-operator ownership signal) and never post `<ai-mention-trigger>`.
- Route reviewer specialization by change shape (app code → general reviewer; tests → QA profile; auth/secrets/isolation → security profile; infra/pipelines → ops profile; DDL/migrations → data profile); a PR spanning shapes gets parallel reviewers. Dispatch mechanics and model policy: see the dispatching-subagents skill.
