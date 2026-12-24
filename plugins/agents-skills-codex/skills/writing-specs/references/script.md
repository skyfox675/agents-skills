# The script

`scripts/spec.py` needs Python 3.9 or newer and nothing else.

```bash
python3 <skill>/scripts/spec.py render FILE [FILE ...]
python3 <skill>/scripts/spec.py check [FILE_OR_DIR ...] [--base GIT_REF]
```

## render

Rebuilds the scenario map and the contents from the front matter and the requirements. Everything outside the marker comments stays byte for byte the same, and running it twice changes nothing. It refuses a file it can't read and leaves that file alone.

## check

Prints each problem as `file: ID: what is wrong and how to fix it`. It never edits a file. With no paths it checks `specs/`.

| Exit code | Meaning |
|---|---|
| 0 | No problems |
| 1 | Problems found |
| 2 | The command could not run, for example because the base branch is unknown |

From the files alone it finds:

- Front matter that is missing, broken or lacks a field
- An ID with the wrong shape, an unknown code, a file name that doesn't match, or an ID used twice
- A requirement or scenario that doesn't belong to its parent, or that the script can't see
- A requirement with no rule or no scenario
- Unknown Gherkin keywords, steps out of order, or no `When` or `Then`
- A missing or unknown state, or no reason for an `assumed` or `problem` scenario
- A link that goes nowhere
- A map or contents that `render` would change
- A version that isn't valid, or that differs from the top changelog row
- A page header that differs from the front matter
- A retired ID that is in use again
- A script, an event handler, an outside request, or any element or attribute outside the short list specs use
- A head that doesn't start with `<meta charset="utf-8">` and then the exact content security policy
- HTML that a browser might read differently: tags left open or closed in the wrong order, unquoted values, a bare `<`, control characters

With `--base` it also compares each spec with the commit where this branch left that ref, and finds:

- A changed file whose version didn't go up by exactly one step
- A new version with an empty or unchanged `change`
- An ID that disappeared without going into `retired_ids`, or that was taken out of it
- A spec file that was deleted or renamed

## What it can't judge

A reviewer has to look for these:

- Whether a change deserved a patch, a minor or a major version
- Whether a requirement kept its meaning under the same ID
- Whether the owner really settled what is marked `settled`

## In CI

Copy `spec.py` into the project and run it on pull requests. `--base` needs history, so fetch the full depth.

```bash
python3 tools/spec.py check specs --base "origin/$BASE_BRANCH"
```
