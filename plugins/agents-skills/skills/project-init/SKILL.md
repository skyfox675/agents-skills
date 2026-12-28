---
name: project-init
description: "Set up a project's tools for the agents: ask the user about code host, issue tracker, CI/CD, cloud, how the app runs, secrets, other logins and the browser agents should drive, then save the answers in .claude/project-tools.json and as defaults in CLAUDE.md or AGENTS.md. Run it again to change one. Use when a repo starts using these agents, when it switches a tool, when an agent guessed a tool or branch wrong, or on \"project init\". Not for checking this computer (pre-flight)."
---

# Project init

Ask once which tools this project uses, so that agents stop guessing. The answers feed two things: the `pre-flight` skill checks this computer against them, and every agent reads them as the project's defaults.

`<skill>` below is the folder that holds this file. `<pre-flight>` is the folder of the `pre-flight` skill, next to it.

## 1. Look first

```bash
python3 <skill>/scripts/project.py show                # what is saved already
python3 <pre-flight>/scripts/preflight.py --found      # what the repo's files show
```

- **Nothing saved:** ask about every topic.
- **Something saved:** show it in a few lines and ask which topics to change. Ask only about those, and about topics that have no answer yet.
- **The user named a topic or gave the answer** (`/project-init browser`, "we moved to CircleCI"): go straight to it.

## 2. Ask

Use `AskUserQuestion`, four questions in one dialog. Without that tool, ask the same as a numbered list and wait.

Give every question four options. Put what is saved or found first, marked `(found)`, then the most common others from the table, and "None" where that is likely. The dialog has its own field for anything else. Never save a guess that the user didn't confirm.

| Topic | Ask | Names to save | Pick |
|---|---|---|---|
| `code_host` | Where does the code live? | `github`, `gitlab`, `bitbucket`, `azure-devops` | one |
| `issues` | Where do you track issues? | `github`, `jira`, `linear` | one |
| `ci` | Where does CI/CD run? | `github-actions`, `gitlab-ci`, `circleci`, `jenkins`, `buildkite`, `azure-pipelines`, `bitbucket-pipelines` | several |
| `cloud` | Which cloud does it run in? | `aws`, `google-cloud`, `azure`, `cloudflare`, `vercel`, `netlify`, `fly`, `firebase` | several |
| `runs_on` | How does the app run? | `docker`, `kubernetes`, `serverless`, `servers`, `static-site` | several |
| `secrets` | Where do secrets live? | `1password`, `aws-secrets`, `vault`, `doppler`, `sops`, `env-files` | several |
| `logins` | Which other services do agents need a login for? | `auth0`, `npm`, or any other name | several |
| `browser` | Which browser should agents drive? | `claude-in-chrome`, `chrome-devtools`, `playwright`, `cypress` | several, then ask which comes first |

"None" is an answer too: save `[]`. If a name isn't in the table, save it in the same style. The pre-flight then says that it has no check for it, and you can add one (step 3).

If the code host isn't GitHub, tell the user now: the PR lanes (`pr-dispatcher`, `pr-checks`, `pr-comments`, `pr-cleanup`) work on GitHub only. The other skills still help.

## 3. Fill in the details

Look these up yourself, then show them together in one question: right, or what to change? Leave out what doesn't apply or what you can't find.

| Default | Where to look |
|---|---|
| `integration-branch` | the branch PRs merge into, which isn't always the default branch |
| `merge-strategy` | the repo's settings and its last merged PRs, such as `squash` or `merge queue` |
| `ci-workflow`, `deploy-workflow` | the workflow files, or the CI tool's own file |
| `required-checks` | the branch rules |
| `local-gate` | the one command that runs lint, types and tests, from `package.json`, the `Makefile` or the contributor guide |
| `slot-count` | ask: how many agents may build at the same time? Suggest 3 for a laptop |
| `jira-project-key`, `jira-site` | only with Jira: keys in recent branches and commits, else ask |
| `specs-dir` | the folder with requirement specs, if there is one |

Any other placeholder that a skill lists under "Project bindings" can go here too, under its own name.

If the user picked AWS, ask for the profile names that agents should use, and save them as `aws_profiles`. For a login that the pre-flight can't check, offer to add a command that only looks, such as `stripe whoami`, under `checks` (format in the `pre-flight` skill).

## 4. Save

Send only what is new or changed, as JSON on standard input. Everything else stays.

```bash
python3 <skill>/scripts/project.py save <<'JSON'
{
  "code_host": "github",
  "issues": "jira",
  "ci": ["github-actions"],
  "cloud": ["aws"],
  "runs_on": ["docker", "serverless"],
  "secrets": ["1password"],
  "logins": ["auth0"],
  "browser": ["claude-in-chrome", "playwright"],
  "aws_profiles": ["library-dev"],
  "defaults": {"integration-branch": "main", "local-gate": "make test", "jira-project-key": "LIB"}
}
JSON
```

`null` removes an answer. The script also writes a short block between two markers into `CLAUDE.md` and `AGENTS.md`, whichever the repo has. Never edit that block by hand.

**These files are committed.** Save where a secret is kept, never the secret itself, and no names that shouldn't be public. The script refuses values that look like a secret.

## 5. Finish

1. Tell the user what was saved, in a few lines, and that agents see it only once it is committed, because they work in their own worktrees. Offer to commit it on a branch and open a PR. Don't do that unasked.
2. Offer to run `/pre-flight`, which now checks this computer against the answers.
