export const meta = {
  name: 'build-issues',
  description: 'Build claimed issues side by side: one implementer each, every PR checked, one repair round',
  whenToUse: 'A director builds one wave of an approved project. The directing-projects skill says how to call it.',
  phases: [
    { title: 'Build', detail: 'one implementer per issue, up to an open PR' },
    { title: 'Check', detail: 'does each PR hold up against its issue?' },
    { title: 'Repair', detail: 'one more round for a PR that did not' },
  ],
}

// args: { slots: 3, agents: 'agents-skills:', issues: [{ issue: '#12', brief: '...', model: 'opus', effort: 'high' }] }
// agents is the plugin's prefix, or nothing. model and effort come from the issue's labels, else from the agent's file.
const { slots, issues, agents = '' } = (typeof args === 'string' ? JSON.parse(args) : args) || {}

if (!Number.isInteger(slots) || slots < 1) throw new Error('slots must be the number of free slots that slots.py reports')
if (!Array.isArray(issues) || !issues.length) throw new Error('issues must list at least one claimed issue')
if (issues.length > slots) throw new Error(`${issues.length} issues but ${slots} slots: send only as many issues as there are slots`)
const incomplete = issues.filter(one => !/^#?\d+$|^[A-Z][A-Z0-9_]*-\d+$/.test(one.issue || '') || !one.brief)
if (incomplete.length) throw new Error('every issue needs its number and a brief')
if (new Set(issues.map(one => one.issue.replace('#', ''))).size < issues.length) throw new Error('an issue is listed twice')

const text = { type: 'string' }
const BUILT = {
  type: 'object',
  properties: {
    state: { enum: ['opened', 'failed', 'question'] },
    pr: { ...text, description: 'number or link of the open PR' },
    branch: text,
    summary: { ...text, description: 'what shipped, or why there is no PR' },
    question: { ...text, description: 'what the user must decide, with the options and the one you recommend' },
    untested: { ...text, description: 'what you assumed or did not test' },
  },
  required: ['state', 'summary'],
}
const CHECKED = {
  type: 'object',
  properties: { holds: { type: 'boolean' }, problems: { type: 'array', items: text } },
  required: ['holds', 'problems'],
}

// An open PR has given its slot back, so a repair must not be one more implementer: a pr-rescuer does it.
const build = (one, phase, prompt) => agent(prompt, {
  agentType: phase === 'Build' ? agents + 'implementer' : agents + 'pr-rescuer', label: `${phase.toLowerCase()} ${one.issue}`, phase, schema: BUILT,
  ...(one.model && { model: one.model }), ...(one.effort && { effort: one.effort }),
})

const check = (one, built) => agent(
  `Check one finished build. Claimed: PR ${built.pr} on branch ${built.branch || '(not named)'} builds issue ${one.issue}. ` +
  'It holds if the PR is open, its branch on the remote has every commit, it closes that issue, and its diff with its tests ' +
  'meets each acceptance criterion of the issue without unrelated changes. Do not wait for CI: another agent watches it. ' +
  'List each problem in one sentence that says what to change.',
  { agentType: agents + 'verifier', label: `check ${one.issue}`, phase: 'Check', schema: CHECKED })

const ENDING = '\n\nStop at the open PR. You can\'t reach the user: if something they must decide is open, don\'t guess. ' +
  'Return state "question" with the options and the one you recommend.'

async function buildOne(one) {
  let built = await build(one, 'Build', one.brief + ENDING)
  if (!built) return { issue: one.issue, state: 'failed', summary: 'the implementer ended without an answer; look in its worktree' }
  if (built.state !== 'opened' || !built.pr) {
    return { issue: one.issue, ...built, state: built.state === 'question' ? 'question' : 'failed' }
  }
  let checked = await check(one, built)
  if (checked && !checked.holds) {
    const again = await build(one, 'Repair',
      `${one.brief}\n\nThis was built already: PR ${built.pr}, branch ${built.branch || '(see the PR)'}. Go on in its worktree and on its ` +
      `branch; open no second PR. A check found:\n- ${checked.problems.join('\n- ')}\nFix what is right about that, push, and say ` +
      `what you left as it was and why. Don't merge or arm the PR.${ENDING}`)
    if (again && again.state === 'question') return { issue: one.issue, ...built, ...again }
    if (again) built = { ...built, ...again, pr: again.pr || built.pr, branch: again.branch || built.branch }
    checked = await check(one, built)
  }
  return {
    issue: one.issue, ...built, state: checked && checked.holds ? 'opened' : 'opened, check it yourself',
    ...(checked && !checked.holds && { problems: checked.problems }),
    ...(!checked && { problems: ['the check gave no answer'] }),
  }
}

log(`${issues.length} issues, ${slots} slots`)
const results = await parallel(issues.map(one => () => buildOne(one)))
return issues.map((one, index) => results[index] || { issue: one.issue, state: 'failed', summary: 'the run broke off here; look in the worktree' })
