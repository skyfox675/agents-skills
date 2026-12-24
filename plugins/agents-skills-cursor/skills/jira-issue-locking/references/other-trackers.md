# Adapting beyond Jira

Part of the `jira-issue-locking` skill.

On Jira via the Atlassian MCP, everything in SKILL.md is verbatim. On another tracker, map the three primitives: an assignee-equivalent (per-person, list-filterable), a label-equivalent (cheap queue-scan flag), and a comment-equivalent that persists an arbitrary machine-parseable string. `transitionJiraIssue` to `<jira-done-status>` becomes the tracker's resolution transition. The portable invariants are unchanged: on success record which PR resolved it and keep the operator attributed; on abandonment strip attribution entirely; the parseable marker is the canonical record.
