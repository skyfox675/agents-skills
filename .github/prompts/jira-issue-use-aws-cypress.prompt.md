---
description: "Like /jira-issue-use-aws-browser (correlated browser + read-only AWS full-stack dive), but the browser phase is pinned to the Cypress MCP. Example — /jira-issue-use-aws-cypress \"file export > Download\" clicking Download 403s on staging effort:max"
argument-hint: <breadcrumb> <description of the issue> [model:tier] [effort:level]
agent: agent
---

# /jira-issue-use-aws-cypress — correlated full-stack dive, browser pinned to Cypress

Same as `/jira-issue-use-aws-browser` — the correlated full-stack diagnosis (reproduce in the browser, capture the failing request, chase it through the cloud with read-only AWS calls until the fault layer is found) — except the browser phase uses the **Cypress MCP specifically**, for projects standardized on Cypress. Run the **browser-diagnosis** skill on Cypress; if it is not connected, use `/jira-issue-use-aws-browser` to auto-pick another engine. The Cypress MCP tools are pre-approved above — add the server to your MCP config under the key `cypress` (setup steps are in the browser-diagnosis skill; the npm package called `cypress-mcp` is a different server); capture network with a `cypress_evaluate` fetch shim per the browser-diagnosis skill. The AWS ground rules, the correlation method, the trace table, and everything else follow `/jira-issue-use-aws-browser`.
