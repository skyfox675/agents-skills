#!/usr/bin/env python3
"""Claude Code PreToolUse hook: stop an agent from breaking a hard rule of its own.

Every rule here is already in the agent's instructions; the hook catches a slip before the
command runs. It reads the hook's JSON on stdin and looks the agent up by name. Exit 2 blocks
the call and shows the agent the reason. Exit 0 lets it through.

  agent-guard.py            for agents in .claude/agents/, wired in each agent's frontmatter
  agent-guard.py <prefix>   for agents from a plugin, whose names start with "<plugin>:"

This guards against slips and is not a sandbox: a command it can't read goes through. Use
permission rules for anything that must never happen.
"""
import json
import os
import re
import shlex
import sys

PUSHERS = {"implementer", "pr-rescuer", "pr-checks", "pr-comments", "pr-cleanup", "deploy-watcher",
           "ci-flake-hunter", "ci-speed-hunter", "token-bleed-hunter"}
READERS = {"reviewer", "diagnostician"}
GUARDED = PUSHERS | READERS | {"branch-ff"}

OPERATORS = "();<>|&\n"
SHELLS = {"bash", "sh", "zsh", "dash"}
PRINTERS = {"echo", "printf", "grep", "rg"}  # their arguments are text, not a command
HEREDOC = re.compile(r"(<<-?[ \t]*(['\"]?)(\w+)\2[^\n]*\n).*?^[ \t]*\3[ \t]*$", re.S | re.M)

GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
GH_VALUE_OPTIONS = {"-R", "--repo"}
AWS_VALUE_OPTIONS = {"--region", "--profile", "--output", "--query", "--endpoint-url", "--color",
                     "--ca-bundle", "--cli-read-timeout", "--cli-connect-timeout",
                     "--cli-binary-format"}
COMMIT_VALUE_OPTIONS = {"-m", "--message", "-F", "--file", "-C", "-c", "-t", "--template",
                        "--author", "--date", "--trailer"}
AWS_READS = re.compile(r"(get|batch-get|describe|list|lookup|filter|search|head|simulate|validate)-"
                       r"|(get|list|ls|tail|start-query|stop-query|query|scan|select|wait|help)$")
FAST_FORWARD_ONLY = {"stash", "reset", "clean", "rebase", "merge", "push", "commit", "checkout",
                     "switch", "restore", "cherry-pick", "revert", "am", "worktree"}


def words_of(text):
    lexer = shlex.shlex(text, posix=True, punctuation_chars=OPERATORS)
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    return list(lexer)


def simple_commands(text):
    """Split a shell script into its simple commands, each a list of words."""
    text = HEREDOC.sub(r"\1", text).replace("\\\n", " ")
    try:
        words = words_of(text)
    except ValueError:  # an unmatched quote, often in a comment: read the lines that do parse
        words = []
        for line in text.split("\n"):
            try:
                words += words_of(line) + ["\n"]
            except ValueError:
                pass
    command, redirect = [], False
    for word in words + ["\n"]:
        if word and set(word) <= set(OPERATORS):
            redirect = bool(set(word) & set("<>"))
            if not redirect and command:
                yield command
                command = []
        elif redirect:  # the file a redirect points at
            redirect = False
        else:
            command.append(word)
            if "$(" in word:
                yield from simple_commands(word.split("$(", 1)[1])


def programs(text):
    """Yield (program, arguments) for each git, gh and aws call, wrapped ones included."""
    for command in simple_commands(text):
        while command and re.match(r"\w+=", command[0]):
            command = command[1:]
        if not command or os.path.basename(command[0]) in PRINTERS:
            continue
        for i, word in enumerate(command):
            name = os.path.basename(word)
            if name in ("git", "gh", "aws"):
                yield name, command[i + 1:]
                break
            if name in SHELLS or name == "eval":
                script = command[i + 1:]
                if name in SHELLS:
                    flag = next((n for n, w in enumerate(script) if re.match(r"-[a-z]*c$", w)), None)
                    script = script[flag + 1:flag + 2] if flag is not None else []
                yield from programs(" ".join(script))
                break


def after_options(args, value_options):
    """Drop the options that come before a subcommand."""
    while args and args[0].startswith("-"):
        args = args[2:] if args[0] in value_options else args[1:]
    return args


def has(args, option, letter=None, stop="", value_options=()):
    """True if args hold the option, or its letter in a group such as -anm. `stop` lists the
    letters that take a value, because the rest of the group is then that value."""
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg == "--":
            return False
        elif arg == option:
            return True
        elif arg in value_options:
            skip = True
        elif letter and re.match(r"-[A-Za-z]", arg):
            if letter in re.split("[%s]" % stop, arg[1:])[0] if stop else letter in arg[1:]:
                return True
    return False


def git_problem(agent, args):
    args = after_options(args, GIT_VALUE_OPTIONS)
    if not args:
        return None
    sub, args = args[0], args[1:]
    if agent == "branch-ff":
        if sub in FAST_FORWARD_ONLY or (sub == "pull" and ("--ff-only" not in args or has(args, "--rebase", "r"))):
            return "this lane only fast-forwards, with `git pull --ff-only`. Report what blocks it and stop."
        return None
    if agent in READERS:
        if sub in ("commit", "push"):
            return "this agent is read-only. Report the change that is needed instead."
        return None
    values = COMMIT_VALUE_OPTIONS if sub == "commit" else ()
    if has(args, "--no-verify", value_options=values) or (
            sub == "commit" and has(args, "--no-verify", "n", "mFCctuS", values)):
        return "never skip the git hooks. Fix what the hook reports."
    if sub == "push" and (has(args, "--force", "f", "o") or any(a.startswith("+") for a in args)):
        return "never force-push without a lease. Use --force-with-lease, on your own branch only."
    if agent == "deploy-watcher" and sub == "revert":
        return "fix forward. This lane never reverts a merged change."
    if agent == "implementer" and (
            (sub == "reset" and "--hard" in args) or (sub == "rebase" and has(args, "--interactive", "i"))):
        return "this can destroy commits. If the git state looks wrong, stop and report it."
    return None


def gh_problem(agent, args):
    args = after_options(args, GH_VALUE_OPTIONS)
    call, args = args[:2], args[2:]
    if agent == "reviewer" and (
            (call == ["pr", "review"] and has(args, "--approve", "a", "bFR", {"-b", "--body"}))
            or (call[:1] == ["api"] and "event=APPROVE" in args)):
        return "never approve a PR. Return the findings, or post them with --comment."
    if agent in READERS and call in (["pr", "create"], ["pr", "merge"]):
        return "this agent is read-only. Report what is needed instead."
    if agent in PUSHERS and call == ["pr", "merge"] and "--admin" in args:
        return "never merge past required checks or reviews. Arm auto-merge, or stop and report."
    if agent == "deploy-watcher" and call == ["pr", "revert"]:
        return "fix forward. This lane never reverts a merged change."
    return None


def aws_problem(agent, args):
    if agent != "diagnostician":
        return None
    args = after_options(args, AWS_VALUE_OPTIONS)
    operation = (after_options(args[1:], AWS_VALUE_OPTIONS) or [""])[0]
    if operation in ("get-secret-value", "batch-get-secret-value") or "--with-decryption" in args:
        return "secrets stay sealed. If the diagnosis needs the value, make it an operator action."
    if operation and not AWS_READS.match(operation):
        return "`%s` is not on this agent's list of read-only AWS calls. Make it an operator action." % operation
    return None


CHECKS = {"git": git_problem, "gh": gh_problem, "aws": aws_problem}


def problem(agent, tool, tool_input):
    """Return why this call breaks one of the agent's rules, or None."""
    if agent not in GUARDED:
        return None
    if tool in ("Write", "Edit"):
        path = os.path.normpath(tool_input.get("file_path", ""))
        if agent in READERS and "/.claude/agent-memory/" not in path:
            return "this agent is read-only. The only files it may write are its own memory notes."
        return None
    if tool == "Bash":
        for program, args in programs(tool_input.get("command", "")):
            reason = CHECKS[program](agent, args)
            if reason:
                return reason
    return None


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        call = json.load(sys.stdin)
        agent, tool, tool_input = call.get("agent_type") or "", call["tool_name"], call["tool_input"]
    except (ValueError, KeyError, AttributeError):
        print("agent-guard: can't read the hook input, so nothing was checked", file=sys.stderr)
        return 1
    if not agent.startswith(prefix):
        return 0
    reason = problem(agent[len(prefix):], tool, tool_input)
    if reason:
        print("Blocked by agent-guard: " + reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
