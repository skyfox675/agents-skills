# Recon: triaging stub issues into dispatchable work

Part of the `jira-issue-filing` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

Not every issue arrives at the grooming bar. Recon is the cheap, sandboxed
classification pass that moves a stub to exactly one terminal triage state.

## The status-encoded triage state machine

An issue is **untriaged** when it carries a `<component-labels>` label but sits
in none of the terminal triage states. One recon pass moves it to exactly one
terminal state — prefer the Jira **workflow status** (`<jira-ready-status>` /
`<jira-needs-input-status>` / `<jira-blocked-status>`); fall back to the
`<triage-labels>` labels for projects whose workflow can't be customized. Be
explicit which you use:

| Terminal state | Mandatory companions | Must NOT have |
|---|---|---|
| `<jira-ready-status>` / `ready-to-dispatch` | lane label + Priority value | — |
| `<jira-needs-input-status>` / `needs-spec-input` | a multiple-choice question comment | lane label or Priority |
| `<jira-blocked-status>` / `blocked` | a comment naming the dependency | the ready status/label |

Encoding state in status (or labels) makes the queue queryable with one
`searchJiraIssuesUsingJql` call and readable by multiple operators without
shared memory. The companion requirements make partial classification
*detectable*: a terminal state missing its companions is corrupted state, and a
needs-input issue carrying lane/Priority gets picked up by careless filters as
if ready. The dispatch filter selects only the ready state — but status and
labels go stale (the ready state persists after another operator claims), so
verify the assignee field is empty (`assignee is EMPTY`) immediately before
locking; see jira-issue-locking. The ready bar is the filing grooming bar: the
description alone lets an agent ship with zero round-trips.

## Why recon runs on `<cheap-model>` — and when it must not

Cheap models ship subtle errors on open-ended work; they are safe only when
the blast radius is capped and the task is mechanical. Recon qualifies only
while all three properties hold:

1. Tool access hard-restricted: read-only repo access plus label, Priority
   and comment mutations on a single issue.
2. Decision tree concrete and short (five rules, stop at first match).
3. Output is a single contract line validatable at a glance.

If a recon brief violates any property — e.g. it also asks the agent to
rewrite the issue description — escalate that dispatch to `<workhorse-model>`.

## Sandbox: allowed and forbidden operations

Allowed:

```text
getJiraIssue PROJ-123                         # title, description, labels, status, comments
searchJiraIssuesUsingJql "project = <jira-project-key> AND ..."   # open issues / dedupe
git grep …   # plus git log — read-only repo queries
gh pr list --state open --search "PROJ-123"   # GitHub PRs cross-referencing the key
editJiraIssue PROJ-123  (add/remove label, set Priority; no other field; this issue)
addCommentToJiraIssue PROJ-123 "…"
transitionJiraIssue PROJ-123 → terminal triage status  (this issue only)
```

Forbidden — on attempting any of these, stop and emit `RECON-ERROR: <what was
attempted>`; silent recovery hides sandbox escapes from the orchestrator:

- Edit or Write any repo file.
- Create issues or PRs; transition this issue to Done or any other issue at all.
- Mutate any other issue or any PR.
- Add or remove the assignee — assignment is the lock-time ownership signal
  owned exclusively by the orchestrator (set by accountId via
  `lookupJiraAccountId`; see jira-issue-locking); a recon agent setting one forges a
  claim that other operators will honor.

## The decision tree — apply in order, stop at first match

Ordering encodes precedence: an ambiguous spec stalls *before* lane/Priority
effort is spent; lane must be known *before* the lane-contention check; and
Priority is computed only for issues that will actually dispatch.
Stop-at-first-match keeps the task inside a cheap model's reliability envelope.

1. **SPEC-CLARITY → needs-spec-input** if: hedge words ("appropriate",
   "reasonable", "intuitive", "complex", "robust") without measurable detail —
   these read as requirements but are undecided design, and dispatching them
   produces guess-driven implementations; OR an undecided reference (e.g.
   "configure webhook" without destination/format/auth); OR a deferred-tier
   subsystem with no decision logged in `<decision-records>`; OR a recorded
   code/spec deviation with no resolution; OR a UI requirement with no anchor
   in `<design-source>`; OR a cited spec scenario marked `problem`, or one marked
   `assumed` that the issue doesn't ask the operator to confirm.
2. **LANE** → plumbing if likely-touched files include any `<shared-surfaces>`
   (purely additive changes, e.g. a new enum value, count as leaf). Use two
   evidence sources: the issue's Affected-code/Files metadata AND `git grep`
   for the requirement ID and adjacent identifiers — listed metadata goes
   stale, and grep alone misses planned-but-unwritten files. Else leaf.
3. **BLOCK → blocked** if: the description says `Depends on PROJ-123` and
   PROJ-123 is not Done; OR the spec references another requirement mapping to
   an open issue (chase ONE transitive hop only — deeper chains blow the token
   budget and rarely change the verdict); OR it is plumbing-lane while another
   plumbing PR in flight touches the same file — parallel shared-surface PRs
   (schema, migrations, tokens) reliably collide on merge.
4. **PRIORITY** (only if reached): Highest if the subsystem is security-critical
   per `<subsystem-tiers>` OR the text mentions `<crown-jewel-invariant>` OR
   it is a bug with severity high/critical. High if partially implemented AND in
   a core-tier subsystem. Medium otherwise.
5. **CLEAR** → move to `<jira-ready-status>` (or add `ready-to-dispatch`).
   Done.

## Spec-stall comments are multiple-choice, never open-ended

Open-ended questions push spec-writing back onto the operator and stall the
queue indefinitely; multiple-choice with a write-in turns the reply into a
one-token unblock that recon mechanically consumes on re-run. One comment
(`addCommentToJiraIssue`):

```markdown
**Recon stalled — 1 question for you:**

The spec says: > <quoted line, verbatim>

The agent would need to choose between:
- (a) <option a — concrete description>
- (b) <option b — concrete description>
- (c) <neither — describe what you want>

Reply with `(a)` / `(b)` / `(c) <your answer>`. The orchestrator will re-run
recon and dispatch.
```

Then move to `<jira-needs-input-status>` (or add `needs-spec-input`) and
STOP — no lane label or Priority.

## Output contract and orchestrator validation

The recon agent ends with exactly one line:

```
RECON OK PROJ-123: ready-to-dispatch lane:<L> priority:<P>
RECON OK PROJ-123: needs-spec-input
RECON OK PROJ-123: blocked (PROJ-<dep>)
RECON-ERROR: <message>
```

Validate this line against the state actually set (`getJiraIssue PROJ-123` —
status + labels) — agents can report `RECON OK` without performing the
mutations.

## Budgets and fan-out

- **Token budget: 5K output per issue — hard.** If exceeding, emit
  `RECON-ERROR: token budget exceeded`; never silently truncate — a truncated
  classification looks like a verdict but is not one.
- **Wall clock: ≤ 60s per issue — soft.** Overrunning is not a failure, just a
  signal the brief needs tightening. Do not conflate the two.
- **Fan-out:** one issue per dispatch (mutation surface matches the sandbox);
  up to 5 in parallel per round, in one message per dispatching-subagents —
  the cap bounds status/label churn and the orchestrator's validation load.

## Recon brief template

Copy `references/recon-brief.md` verbatim at dispatch time, filling `<>`
placeholders — paraphrased briefs drift; an identical template makes
cheap-model fan-out safe and results comparable.
