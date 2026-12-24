# Recon: triaging stub issues into dispatchable work

Part of the `gh-issue-filing` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

Not every issue arrives at the grooming bar. Recon is the cheap, sandboxed
classification pass that moves a stub to exactly one terminal triage state.

## The label-encoded triage state machine

An issue is **untriaged** when it carries a `<component-labels>` label but
none of the `<triage-labels>`. One recon pass moves it to exactly one terminal
state:

| Terminal state | Mandatory companions | Must NOT have |
|---|---|---|
| `ready-to-dispatch` | lane label + priority label | — |
| `needs-spec-input` | a multiple-choice question comment | lane or priority labels |
| `blocked` | a comment naming the dependency | `ready-to-dispatch` |

Encoding state in labels makes the queue queryable with one `gh issue list`
call and readable by multiple operators without shared memory. The companion
requirements make partial classification *detectable*: a terminal label
missing its companions is corrupted state, and a `needs-spec-input` issue
carrying lane/priority labels gets picked up by careless filters as if ready.
The dispatch filter selects only `ready-to-dispatch` — but labels go stale
(one persists after another operator claims), so verify the assignee field is
empty immediately before locking; see gh-issue-locking. The
`ready-to-dispatch` bar is the filing grooming bar: the body alone lets an
agent ship with zero round-trips.

## Why recon runs on `<cheap-model>` — and when it must not

Cheap models ship subtle errors on open-ended work; they are safe only when
the blast radius is capped and the task is mechanical. Recon qualifies only
while all three properties hold:

1. Tool access hard-restricted: read-only repo access plus label/comment
   mutations on a single issue.
2. Decision tree concrete and short (five rules, stop at first match).
3. Output is a single contract line validatable at a glance.

If a recon brief violates any property — e.g. it also asks the agent to
rewrite the issue body — escalate that dispatch to `<workhorse-model>`.

## Sandbox: allowed and forbidden operations

Allowed:

```bash
gh issue view <N> --repo <repo-slug> --json title,body,labels,comments
gh pr list --repo <repo-slug> --state open --search "Closes #<N>"
gh pr list --repo <repo-slug> --state open --label lane:plumbing
git grep …   # plus git log, gh issue list — read-only queries
gh issue edit <N> --repo <repo-slug> --add-label <label> / --remove-label <label>
gh issue comment <N> --repo <repo-slug> --body "…"
```

Forbidden — on attempting any of these, stop and emit `RECON-ERROR: <what was
attempted>`; silent recovery hides sandbox escapes from the orchestrator:

- Edit or Write any repo file.
- Create issues or PRs; close this or any other issue.
- Mutate any other issue or any PR.
- Add or remove assignees — assignment is the lock-time ownership signal owned
  exclusively by the orchestrator (see gh-issue-locking); a recon agent setting
  one forges a claim that other operators will honor.

## The decision tree — apply in order, stop at first match

Ordering encodes precedence: an ambiguous spec stalls *before* lane/priority
effort is spent; lane must be known *before* the lane-contention check; and
priority is computed only for issues that will actually dispatch.
Stop-at-first-match keeps the task inside a cheap model's reliability envelope.

1. **SPEC-CLARITY → `needs-spec-input`** if: hedge words ("appropriate",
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
3. **BLOCK → `blocked`** if: the body says `Depends on #N` and #N is open; OR
   the spec references another requirement mapping to an open issue (chase ONE
   transitive hop only — deeper chains blow the token budget and rarely change
   the verdict); OR it is plumbing-lane while another plumbing PR in flight
   touches the same file — parallel shared-surface PRs (schema, migrations,
   tokens) reliably collide on merge.
4. **PRIORITY** (only if reached): P0 if the subsystem is security-critical
   per `<subsystem-tiers>` OR the text mentions `<crown-jewel-invariant>` OR
   it is a bug with severity high/critical. P1 if partially implemented AND in
   a core-tier subsystem. P2 otherwise.
5. **CLEAR** → add `ready-to-dispatch`. Done.

## Spec-stall comments are multiple-choice, never open-ended

Open-ended questions push spec-writing back onto the operator and stall the
queue indefinitely; multiple-choice with a write-in turns the reply into a
one-token unblock that recon mechanically consumes on re-run. One comment:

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

Then add `needs-spec-input` and STOP — no lane or priority labels.

## Output contract and orchestrator validation

The recon agent ends with exactly one line:

```
RECON OK #<N>: ready-to-dispatch lane:<L> priority:<P>
RECON OK #<N>: needs-spec-input
RECON OK #<N>: blocked (#<dep>)
RECON-ERROR: <message>
```

Validate this line against the labels actually set (`gh issue view <N> --json
labels`) — agents can report `RECON OK` without performing the mutations.

## Budgets and fan-out

- **Token budget: 5K output per issue — hard.** If exceeding, emit
  `RECON-ERROR: token budget exceeded`; never silently truncate — a truncated
  classification looks like a verdict but is not one.
- **Wall clock: ≤ 60s per issue — soft.** Overrunning is not a failure, just a
  signal the brief needs tightening. Do not conflate the two.
- **Fan-out:** one issue per dispatch (mutation surface matches the sandbox);
  up to 5 in parallel per round, in one message per dispatching-subagents —
  the cap bounds label churn and the orchestrator's validation load.

## Recon brief template

Copy `references/recon-brief.md` verbatim at dispatch time, filling `<>`
placeholders — paraphrased briefs drift; an identical template makes
cheap-model fan-out safe and results comparable.

Of the labels used above, the gh-issue-labels skill's
`scripts/bootstrap-labels.sh` creates only `ready-to-dispatch`. Create the others
(`needs-spec-input`, `blocked`, `<lane-labels>`, `<priority-labels>`) once per repo
with `gh label create <name>`, before the first recon: `gh issue edit --add-label`
fails on a label that doesn't exist.
