#!/usr/bin/env python3
"""Keep a project's answers about its tools: .claude/project-tools.json, and a short block in CLAUDE.md / AGENTS.md.

Usage: project.py show                      print the saved answers
       project.py save < answers.json       add or change answers, then rewrite the block
       project.py check                     exit 1 if the block and the file differ

`save` changes only the keys it gets. null removes an answer, [] means "none".
"""
import json, os, re, subprocess, sys

FILE = os.path.join(".claude", "project-tools.json")
START, END = "<!-- project-tools:start -->", "<!-- project-tools:end -->"
TOPICS = {"code_host": "Code host", "issues": "Issues", "ci": "CI/CD", "cloud": "Cloud", "runs_on": "Runs on",
          "secrets": "Secrets", "logins": "Other logins", "browser": "Browser for agents, best first"}
LISTS = list(TOPICS) + ["need", "skip", "aws_profiles", "env"]
ORDER = LISTS + ["defaults", "checks"]
NAME = re.compile(r"\w[\w .@/-]*")
SECRET = re.compile(r"AKIA[0-9A-Z]{16}|-----BEGIN|gh[pousr]_\w{16}|github_pat_|xox[abprs]-|\bsk-[\w-]{16}|\beyJ[\w-]{16}|://[^/\s:]+:[^@\s]+@")


def fail(reason):
    sys.exit("project-init: %s. Nothing was saved." % reason)


def root():
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
    return done.stdout.strip() or fail("this is not a git repo")


def read(path):
    with open(path, encoding="utf-8") as file:
        return file.read()


def inside(folder, path):
    """The real path, or a stop if a link leads out of the repo."""
    real = os.path.realpath(path)
    return real if real.startswith(os.path.realpath(folder) + os.sep) else fail("%s is a link that leads out of this repo" % os.path.basename(path))


def write(path, text):
    with open(path, "w", encoding="utf-8") as file:
        file.write(text)


def saved(folder):
    path = inside(folder, os.path.join(folder, FILE))
    if not os.path.exists(path):
        return {}
    try:
        data = json.loads(read(path))
    except ValueError as error:
        fail("%s is not valid JSON (%s)" % (FILE, error))
    return data if isinstance(data, dict) else fail("%s must hold an object" % FILE)


def checked(key, value):
    """The value in the shape it is stored in, or a stop with the reason."""
    if SECRET.search(json.dumps(value)):
        fail("%s looks like it holds a secret. Name where the secret is kept, never the secret" % key)
    if key in LISTS:
        value = [value] if isinstance(value, str) else value
        if not isinstance(value, list) or not all(isinstance(n, str) and NAME.fullmatch(n) for n in value):
            fail("%s must be a list of plain names" % key)
        return list(dict.fromkeys(value))
    if key == "defaults":
        if not isinstance(value, dict) or not all(re.fullmatch(r"[a-z][a-z-]*", k) for k in value):
            fail("defaults must be an object with keys such as integration-branch")
        if not all(v is None or isinstance(v, str) and v.isprintable() and "`" not in v and "<!--" not in v for v in value.values()):
            fail("each default must be one line of text without backticks")
        return value
    if key == "checks":
        if not isinstance(value, list) or not all(isinstance(c, dict) and {"panel", "name", "run"} <= set(c) for c in value):
            fail("each check needs a panel, a name and a command to run")
        return value
    fail("unknown key %s. Use one of: %s" % (key, ", ".join(ORDER)))


def merge(old, new):
    result = dict(old)
    for key, value in new.items():
        if key not in ORDER:
            checked(key, value)
        if value is None:
            result.pop(key, None)
            continue
        value = checked(key, value)
        if key == "defaults":
            value = {k: v for k, v in dict(old.get(key, {}), **value).items() if v is not None}
        result[key] = value
    return {key: result[key] for key in sorted(result, key=lambda k: ORDER.index(k) if k in ORDER else len(ORDER))}


def block(answers):
    lines = [START, "## Project tools", "", "Agents use these as defaults. They are kept in `%s`; run `/project-init` to change them." % FILE.replace(os.sep, "/"), ""]
    lines += ["- %s: %s" % (label, ", ".join(answers[key]) or "none") for key, label in TOPICS.items() if key in answers]
    if answers.get("aws_profiles"):
        lines.append("- AWS profiles: " + ", ".join(answers["aws_profiles"]))
    if answers.get("defaults"):
        lines += ["", "Values for the placeholders in the skills:", ""] + ["- `<%s>`: `%s`" % pair for pair in answers["defaults"].items()]
    return "\n".join(lines + [END])


def instruction_files(folder):
    """CLAUDE.md and AGENTS.md, each real file once. A CLAUDE.md that only imports AGENTS.md is left alone."""
    found = {}
    for name in ("AGENTS.md", "CLAUDE.md"):
        path = os.path.join(folder, name)
        if os.path.exists(path):
            text = read(inside(folder, path))
            if not (name == "CLAUDE.md" and found and re.search(r"^@(\./)?AGENTS\.md\s*$", text, re.M)):
                found.setdefault(inside(folder, path), text)
    return found or {inside(folder, os.path.join(folder, "CLAUDE.md")): ""}


def with_block(text, new):
    if text.count(START) > 1 or text.count(START) != text.count(END) or text.find(END) < text.find(START):
        fail("the project-tools markers in CLAUDE.md or AGENTS.md are broken. Repair them first")
    if START in text:
        return text[:text.index(START)] + new + text[text.index(END) + len(END):]
    return (text.rstrip("\n") + "\n\n" if text.strip() else "") + new + "\n"


def save(folder, new):
    if not isinstance(new, dict) or not new:
        fail("give an object with at least one answer")
    answers = merge(saved(folder), new)
    texts = {path: with_block(text, block(answers)) for path, text in instruction_files(folder).items()}  # may stop, so before any write
    os.makedirs(os.path.join(folder, ".claude"), exist_ok=True)
    write(os.path.join(folder, FILE), json.dumps(answers, indent=2, ensure_ascii=False) + "\n")
    for path, text in texts.items():
        write(path, text)
    print("saved %s and the block in %s" % (FILE, ", ".join(os.path.basename(p) for p in texts)))


def main():
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command not in ("show", "save", "check"):
        sys.exit(__doc__)
    folder = root()
    if command == "show":
        print(json.dumps(saved(folder), indent=2, ensure_ascii=False))
    elif command == "check":
        new = block(saved(folder))
        old = [os.path.basename(path) for path, text in instruction_files(folder).items() if new not in text]
        sys.exit("out of date: " + ", ".join(old) if old else 0)
    else:
        try:
            new = json.load(sys.stdin)
        except ValueError as error:
            fail("the answers are not valid JSON (%s)" % error)
        save(folder, new)


if __name__ == "__main__":
    main()
