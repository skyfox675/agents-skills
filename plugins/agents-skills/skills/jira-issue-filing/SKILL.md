---
name: jira-issue-filing
description: "Write and triage Jira issues that an agent can build without follow-up questions: the six-section format, issue type, Priority and labels, duplicate checks, follow-up issues, and sorting stubs into ready-to-dispatch, needs-spec-input or blocked. Use when filing, drafting, splitting, enriching or triaging Jira issues, when a bug report or pasted error needs a Jira ticket, or when you find adjacent work mid-task in a Jira project. For GitHub, use gh-issue-filing."
---

# Filing Jira Issues That Agents Can Ship

Issues filed here feed the multi-agent pipeline (claimed per jira-issue-locking,
dispatched per dispatching-subagents, scheduled per orchestrating-slots,
merged per driving-prs-to-merge; fields/labels per jira-issue-fields). This skill
covers both ends of intake: writing groomed issues, and recon-triaging stubs.

All Jira reads and writes go through the **Atlassian MCP server** (the official
Atlassian Remote MCP); operations are named by their canonical tool
(`createJiraIssue`, `getJiraIssue`, `editJiraIssue`, `searchJiraIssuesUsingJql`,
`transitionJiraIssue`, `addCommentToJiraIssue`) — exact tool names depend on the
connected server. Adopters without the Atlassian MCP can substitute the Jira
REST v3 API or a Jira CLI for the same operations; the protocol is identical,
only the call surface changes.

## Project bindings

Define these once in the adopting project's CLAUDE.md, alongside the sibling
skills' shared bindings (integration branch, worktree convention, toolchain
bootstrap, CI gate names, bot reviewers, operator accountIds). The body refers
to them by placeholder; example values are illustrations, not requirements.

| Binding | Meaning | Example |
|---|---|---|
| `<jira-project-key>` | project key targeted by `createJiraIssue` / JQL | `PROJ` |
| `<jira-site>` | site/cloudId the MCP operates against | `acme.atlassian.net` |
| `<issue-types>` | exactly-one issue type per ticket | `Bug`, `Story`, `Task` |
| `<priority-field>` | exactly-one native Priority value | `Highest`…`Lowest` |
| `<jira-ready-status>` | workflow status meaning ready-to-dispatch | `Ready` |
| `<jira-inprogress-status>` | workflow status meaning active work | `In Progress` |
| `<jira-blocked-status>` / `<jira-needs-input-status>` | terminal triage statuses (label fallback below) | `Blocked` / `Needs Input` |
| `<jira-done-status>` | terminal completed status | `Done` |
| `<security-label>` | flag for authn/authz/data-isolation/OWASP-class issues | `security` |
| `<lane-labels>` | shared-surface vs isolated work (hyphenated; no spaces) | `lane-plumbing`, `lane-leaf` |
| `<component-labels>` | component/subsystem label or Component | `subsystem-auth` |
| `<triage-labels>` | terminal triage states, label fallback when workflow is locked | `triage-ready-to-dispatch`, `triage-needs-spec-input`, `triage-blocked` |
| `<claim-label>` / `<hold-label>` | active-work lock (jira-issue-locking) / operator hold (jira-issue-fields); neither applied at filing | `agent-claimed` / `do-not-dispatch` |
| `<breaking-change-labels>` | CI breaking-change acknowledgment gates, if any | `db-breaking-change-acknowledged` / `api-breaking-change-acknowledged` |
| `<traceability-scheme>` | requirement-ID format + doc location, if formal traceability exists | writing-specs IDs: requirement `FEAT-LOAN-001.R1`, scenario `FEAT-LOAN-001.R1.S1`, in `specs/` |
| `<shared-surfaces>` | enumerated contention-prone files defining the plumbing lane | DB schema, new migrations, API schema, design tokens, shared-types package, root manifest/lockfile |
| `<crown-jewel-invariant>` | hardest invariant; mentioning it auto-escalates to Highest | "tenant isolation" |
| `<subsystem-tiers>` | security-critical (auto-Highest) / core (partial → High) / deferred (auto-stall without logged decisions) | auth/payments vs core feature modules vs deferred/experimental areas… |
| `<decision-records>` | where architectural decisions for deferred areas are logged | `docs/decisions/` |
| `<design-source>` | UI source of truth a UI spec must anchor to | `design-system/` folder |
| `<cheap-model>` / `<default-model>` | recon model tier / escalation tier | `haiku` / `sonnet` |

Projects whose workflow cannot be customized use the `<triage-labels>` fallback
instead of dedicated statuses — be explicit which you use. Projects without
formal traceability drop `<traceability-scheme>` but keep the explicit "no
requirement needed" escape described below.

PRs still live on GitHub (see driving-prs-to-merge); the Jira issue is
cross-referenced from the PR via its issue key `PROJ-123`, never the reverse
paraphrase.

## Core principle: the issue body IS the spec

Dispatch briefs point at the issue description; they never paraphrase it —
paraphrases go stale the moment the issue is edited, and the agent then builds the
old version. So the description must clear this bar: **a sub-agent can
pick the issue up and ship a PR without asking the operator anything**. Every
skipped section becomes a clarifying-question round-trip; every round-trip is a
lost dispatch cycle. Keep design debate OUT of the description — agents treat
description text as instructions, so embedded debate becomes accidental
requirements. Spec goes in the description; discussion in comments
(`addCommentToJiraIssue`).

## The six mandatory sections

These six sections go in the Jira issue **description** (ADF / wiki markup —
checklists render as a bullet or checkbox list; acceptance criteria as a
checklist of testable items). The Title section becomes the Jira **summary**.

### 1. Title (summary)

`[type] Subject — short qualifier`, under 100 characters — specific enough
that the dispatch queue is scannable without opening issues.

```
Example:
- [Security] No API introspection/debug endpoint control in production
- Settings > Billing > status pills: add on-hover check-icon affordance (route to existing modal)
```

### 2. Symptom / what's wrong (or what's missing)

Concrete, framed so an agent can locate the change point from the description
alone: quote offending copy verbatim, link screenshots, paste error text, link
the failing CI run or log. Label any suspected cause explicitly ("Hypothesis,
unverified: …"), never bare — agents implement an unlabelled hypothesis as if
it were a confirmed finding.

### 3. Affected code — verified file:line refs (required)

A fenced list, one `` - `path/to/file.ts:NN` — one-phrase description `` entry
per location (`:NN-MM` for ranges):

```
Example:
- `src/payments/lib/billing.ts:120` — invoice row click handler
- `src/payments/…/status-pills.tsx:83-129` — pill render
```

Grep to confirm every cited line number immediately before filing — stale line
refs are worse than no refs, because an agent trusting a wrong pointer wastes
more time than one searching fresh. Rough-but-verified beats precise-but-stale;
if you only know the file, cite the file and say so.

### 4. Desired behaviour / replacement copy

Spell out exactly what to produce:

- Copy fixes: the literal replacement text, not a description of its tone.
- UI work: interaction states (hover, focus, click, keyboard, disabled,
  read-only) and the anchor in `<design-source>`.
- Backend work: the contract — input → output plus every error case that
  matters.

### 5. Acceptance criteria (required)

A checklist where each item is **independently testable**. The implementing
agent self-verifies against this list before opening the PR, so an untestable
criterion ("works well") is a no-op.

```
Example:
- [ ] Click any non-current pill opens the existing confirmation dialog.
- [ ] Confirm fires `onStatusChange` exactly once; Cancel/Esc fires nothing.
- [ ] Read-only path renders no interactive button.
- [ ] Tests cover all 4 transition directions (forward + backward).
```

**When a spec covers the work** (writing-specs format), cite its scenarios
instead of restating their steps. The spec holds the behavior; the issue says
which part to build now. Add ordinary items only for what no scenario covers.

```
Example:
- [ ] FEAT-LOAN-001.R1.S1 passes: nobody is waiting, so the loan is renewed.
- [ ] FEAT-LOAN-001.R1.S3 passes: someone is waiting, so it is refused.
- [ ] Each test names the scenario it proves.
```

Check the state of every scenario you cite. `settled` is ready to build. An
`assumed` one needs an `**Operator: confirm <X>**` line. A `problem` one means
the issue is not dispatchable yet: file it as `<jira-needs-input-status>`. No spec for this work?
Write the checklist as above; don't invent an ID.

### 6. Traceability hint

Three-way, pick one:

- **Refines an existing requirement** — name its `<traceability-scheme>` ID.
- **Proposes a new requirement** — the spec it belongs in + suggested wording. The
  ID is final only when the spec change merges (writing-specs).
- **No requirement needed** — say so explicitly for pure chore/CI work.

The explicit "none needed" option exists so agents never stall hunting for
traceability on work that legitimately has none.

## Optional sections that pay for themselves

- **Open questions for operator** — `**Operator: confirm <X>**` lines for
  genuinely ambiguous decisions; converts silent wrong guesses into visible
  questions.
- **Out of scope / follow-ups** — adjacent work the agent must NOT do, noting
  follow-ups will be filed; the scope-creep fence that keeps PRs small.
- **Reference implementation** — "mirrors PR #1234's pattern" when a shipped PR
  established the approach; prevents pattern divergence across the codebase.
- **Dependency** — `Depends on PROJ-123` when another PR must land first;
  recon's BLOCK rule consumes this exact phrase mechanically.

## Issue type, Priority, and labels at filing time

- Exactly one `<issue-types>` value (Bug / Story / Task), exactly one
  `<priority-field>` value — the exactly-one constraints make
  `searchJiraIssuesUsingJql` filterable and the dispatch queue deterministic.
  Pick the issue type via `getJiraProjectIssueTypesMetadata`; set Priority on
  the native field. Map P0→Highest, P1→High, P2→Medium, P3→Low (Lowest for
  trivia). If the project's Priority field is locked down, fall back to a
  `priority-P0` label.
- `<security-label>` if the issue touches authn/authz, data isolation, or an
  OWASP-class concern.
- A plumbing `<lane-labels>` tag if the work is primarily on a shared surface
  (recon can also set this later). Jira labels cannot contain spaces — use
  hyphenated single tokens (`lane-plumbing`, `subsystem-auth`).
- `<breaking-change-labels>` pre-flagged if the spec itself calls for breaking
  schema/API/DB changes — discovering the CI acknowledgment gate mid-PR stalls
  the merge; the implementer can add it later, but filing-time is cheaper.

Do not apply `<claim-label>` or set the assignee at filing time — claiming
happens when work starts, per jira-issue-locking; premature claims hide
filed-but-unworked issues from the dispatch filter and show phantom ownership to
concurrent operators. `<hold-label>` is operator-only (see jira-issue-fields) — never
apply it.

## One theme per issue; batch filings are independent

Split multi-theme reports into separate issues before filing, not after
dispatch — integration throughput is fastest with small focused PRs, and a
multi-theme issue forces one bloated PR or an agent guessing where to stop.
Batch-file distinct items as separate issues (parallel `createJiraIssue` is
fine), each with a fully independent description, key, and lock surface; shared
lock comments or cross-issue state break per-issue ownership for
independently-filed issues — the only sanctioned shared-lock shape is the
bundled-issue protocol in jira-issue-locking (one lead lock, sibling `bundled_with`
pointers).

## Cross-references, duplicates, and follow-ups

- **Issue spawned by another issue:** put `Refs PROJ-123` at the top of the new
  description AND post a forward-link comment on the source (`addCommentToJiraIssue`:
  "filed as PROJ-456") — bidirectional links survive either issue being closed.
  Where the project uses Jira issue links, an explicit "relates to" link is
  stronger than free text.
- **Refining an existing issue:** comment on it rather than filing a sibling,
  unless scope or owner is materially different — near-duplicate siblings split
  the discussion and the claim/lock surface across two keys.
- **Pre-filing search:** search open issues for the same symptom
  (`searchJiraIssuesUsingJql`), and check merged PRs on GitHub — when PRs land on
  a non-default integration branch the linked Jira issue is not auto-transitioned,
  so a non-Done status does not mean "unfixed" (see driving-prs-to-merge for the
  transition-on-merge sweep).
- **Two operators filed the same thing:** the later filer yields (comment
  "Duplicate of PROJ-123 — closing in favour of that.", then
  `transitionJiraIssue` your own to `<jira-done-status>`/a Won't-Do resolution),
  unless the original is low-quality — then enrich the original and close your
  own as the dupe. The deterministic rule avoids negotiation; the exception
  preserves the better content.
- **Work discovered mid-task:** file a follow-up (full six sections, `Refs`
  back to the current issue/PR) instead of expanding the current PR. Imperative
  operator phrasing ("update X") during a diagnostic session means "file an
  issue specifying X" unless implementation is explicitly delegated.

## Recon: triaging stub issues into dispatchable work

Not every issue arrives at the grooming bar. Recon is the cheap, sandboxed
classification pass that moves a stub to exactly one terminal triage state:
ready to dispatch, needs spec input, or blocked. Read
[`references/recon.md`](references/recon.md) before you triage a stub, dispatch
a recon agent, set or trust a triage state, or check a `RECON OK` line. It holds the
state machine, the sandbox, the five-rule decision tree, the question format,
the output contract and the budgets. Brief each recon agent with
[`references/recon-brief.md`](references/recon-brief.md), copied verbatim.

## Token discipline: caveman working, humanizer for the story

Your recon, triage, and coordination chatter runs in the same high-volume orchestration loop as the sibling skills — operate in **caveman mode** (load the `caveman` skill) for that working output to conserve tokens, keeping all machine-precise content byte-exact (labels/fields, JQL, `gh`/MCP commands, the `RECON OK` / `RECON-ERROR` contract, `file:line` refs, code blocks).

Write the final report to the operator in plain, short sentences.

The issue/ticket body IS the story — the durable artifact a human reads and an agent implements from. Don't write it in caveman. Draft it in full natural prose, then run it through the `humanizer` skill before filing so it reads human-written, not AI-generated (it strips inflated phrasing, rule-of-three, em-dash overuse, vague attributions, and filler). Humanize the Symptom and Desired-behaviour narrative; leave the verified `file:line` evidence, the acceptance-criteria checklist, and the labels/fields exactly as specified — precision there beats prose.
