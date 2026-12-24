# Adapting beyond GitHub

Part of the `gh-issue-locking` skill.

On GitHub, everything in SKILL.md is verbatim `gh`. On another tracker, map the three primitives: an assignee-equivalent (per-person, list-filterable), a label-equivalent (cheap queue-scan flag), and a comment-equivalent that persists an arbitrary machine-parseable string. `--reason completed` becomes the tracker's resolution field. The portable invariants are unchanged: on success record which PR resolved it and keep the operator attributed; on abandonment strip attribution entirely; the parseable marker is the canonical record. The Jira realization of this protocol is the `jira-issue-locking` skill.
