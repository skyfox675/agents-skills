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

## Tool names

These skills use the names from Atlassian's first MCP server. The current one
(`https://mcp.atlassian.com/v2/mcp`) renamed some:

| Name in these skills | On the current server |
| --- | --- |
| `addCommentToJiraIssue` | `addOrEditJiraIssueComment` |
| `getTransitionsForJiraIssue` | `listJiraIssueTransitions` |
| `getJiraProjectIssueTypesMetadata` | `listJiraProjectIssueTypesMetadata` |
| `getVisibleJiraProjects` | `listJiraProjects` |

It also lists only its most-used tools. Reach the others, such as
`listJiraIssueTransitions` and `lookupJiraAccountId`, through `discover` and then
`executeRead`, or connect to the same address with `?tools=all`. For your own
`accountId`, `atlassianUserInfo` is enough.

`transitionJiraIssue` takes a transition's ID, not a status name. List the issue's
transitions first and pick the one that leads to the status you want.

After setup, record the bindings table (top of SKILL.md) in the project's CLAUDE.md
so every orchestrator session resolves the same values.
