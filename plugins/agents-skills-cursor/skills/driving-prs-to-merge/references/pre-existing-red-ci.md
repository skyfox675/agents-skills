# Pre-existing red CI: finder owns it

Part of the `driving-prs-to-merge` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

Any agent encountering a failing gating signal owns getting it fixed, even if the failure pre-dates their branch. "I didn't break it" is not an exemption — one tolerated red check trains every agent to ignore red checks. But run the **four coordination probes first** (two agents independently "owning" the same broken test produce conflicting PRs); any hit → link to it and stand down:

```bash
gh pr list --state open --search "<test/file/path>"
gh pr list --state open --search "<failing test name or assertion>"
gh issue list --state open --label bug --search "<test name>"
git ls-remote --heads origin | grep -i "<test-keyword>"
```

Then: a **separate dedicated fix PR** off freshly-fetched `<integration-branch>`, cross-linked from your primary PR — never bundled (bundling muddies review, couples merge risk, and hides the fix from other agents' probes). Classify the dependency explicitly: the fix gates your primary PR only if it shares a package/test surface your CI exercises; otherwise both land in parallel. One known counter-case: never split an E2E-spec fix from the component change it depends on — circularly dependent, neither passes alone.

Resolution priority, documented in the fix-PR body:

1. **Real fix** (default) — fix the bug or repair the test logic.
2. **Delete** — only if the test exercises removed code or duplicates coverage; name the dead code or superseding test.
3. **Skip + tracking issue** (escape hatch only) — `.skip()` permitted only with a simultaneously-filed issue (see the issue-filing skill (**gh-issue-filing** for GitHub, **jira-issue-filing** for Jira)), referenced both inline at the skip site AND in the PR body. Untracked skips outlive their blocker and the coverage hole becomes permanent.

One scoping caveat: don't chase a deploy failure that predates your change (same step failed on a prior commit without your code) when the operator handles deploy health separately — your merged change rides the next green deploy; chasing it derails the task at hand. Confirm which regime the project runs.
