# Jira setup

Part of the `jira-issue-fields` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

The labels need no setup: Jira creates a label the first time `editJiraIssue` applies
it. Issue type and Priority are native fields, so you choose among values the project
already has. Before the first dispatch round, confirm that those fields exist:

- **Priority field values** — ensure `Highest`/`High`/`Medium`/`Low`/`Lowest` exist
  and are on the issue edit screen, so the `P0→Highest … P3→Low` mapping resolves. If
  the Priority field is locked down or absent, fall back to a `priority-P0` style
  label and say so in CLAUDE.md.
- **Workflow statuses** — ensure `<jira-done-status>`, `<jira-inprogress-status>`, and
  `<jira-ready-status>` (if you use a status rather than the `ready-to-dispatch`
  label) exist as reachable transitions. Where the workflow can't be customized, use
  the label fallbacks and be explicit about it.
- **Issue types** — confirm `Bug` / `Story` / `Task` (or your project's equivalents)
  exist; discover the exact set via `getJiraProjectIssueTypesMetadata`.

After setup, record the bindings table (top of SKILL.md) in the project's CLAUDE.md
so every orchestrator session resolves the same values.
