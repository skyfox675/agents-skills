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
import signal
import sys

PUSHERS = {"implementer", "pr-rescuer", "pr-checks", "pr-comments", "pr-cleanup", "deploy-watcher",
           "ci-flake-hunter", "ci-speed-hunter", "token-bleed-hunter", "pr-team"}
READERS = {"reviewer", "diagnostician"}
GUARDED = PUSHERS | READERS | {"branch-ff"}

SHELLS = {"bash", "sh", "zsh", "dash"}
PRINTERS = {"echo", "printf", "grep", "rg"}  # their arguments are text, not a command

APPROVAL = re.compile(r"event\W{1,3}APPROVE\b")
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
GH_VALUE_OPTIONS = {"-R", "--repo"}
AWS_VALUE_OPTIONS = {"--region", "--profile", "--output", "--query", "--endpoint-url", "--color",
                     "--ca-bundle", "--cli-read-timeout", "--cli-connect-timeout",
                     "--cli-binary-format"}
COMMIT_VALUE_OPTIONS = {"-m", "--message", "-F", "--file", "-C", "-c", "-t", "--template",
                        "--author", "--date", "--trailer"}
AWS_READS = re.compile(r"(get|batch-get|describe|list|lookup|filter|search|head|simulate|validate)-"
                       r"|(get|list|ls|tail|start-query|stop-query|query|scan|select|wait|help)$")
AWS_SECRETS = re.compile(r"(batch-)?get-(.*-)?(secret-value|credentials|token|password|password-data)"
                         r"(-(with|for)-.*)?$")
FAST_FORWARD_ONLY = {"stash", "reset", "clean", "rebase", "merge", "push", "commit", "checkout",
                     "switch", "restore", "cherry-pick", "revert", "am", "worktree"}


def unescape(text):
    """Turn the escapes of a $'...' string, such as \\n and \\x2d, into characters."""
    try:
        return text.encode("latin-1", "backslashreplace").decode("unicode_escape")
    except ValueError:
        return text


class Reader:
    """Splits a shell script into its simple commands, each a list of words. Covers quotes,
    comments, redirects, heredocs, and the commands inside $(...) and backticks."""

    def __init__(self, text):
        self.text, self.at, self.commands, self.heredocs = text, 0, [], []
        self.unclosed = False  # a quote that never ends, so what follows it can't be trusted
        while self.at < len(text):
            self.script(None)

    def take(self, pattern):
        found = re.compile(pattern, re.S).match(self.text, self.at)
        if found:
            self.at = found.end()
        return found

    def script(self, closer):
        """Read commands up to the closer: a bracket, a backtick, or None for the end."""
        command, redirect = [], False
        self.commands.append(command)
        while self.at < len(self.text):
            if closer and self.text[self.at] == closer:
                self.at += 1
                return
            heredoc = self.take(r"<<-?[ \t]*(?!<)(['\"]?)\\?([\w.-]+)\1")
            if heredoc:
                self.heredocs.append((heredoc.group(2), command))
            elif self.take(r"\n"):
                self.read_heredocs()
                command, redirect = [], False
                self.commands.append(command)
            elif self.take(r"[<>]\("):
                self.script(")")
            elif self.take(r"&?[<>]+[&|]?"):
                redirect = True
            elif self.take(r"\("):
                self.script(")")
            elif self.take(r"[;&|)]"):
                command, redirect = [], False
                self.commands.append(command)
            elif not self.take(r"(?:[ \t\r]|\\\n)+|#[^\n]*"):
                word = self.word(closer)
                if not redirect:  # else it is the file the redirect points at
                    command.append(word)
                redirect = False

    def word(self, closer):
        word = ""
        while self.at < len(self.text) and self.text[self.at] != closer:
            escaped = self.take(r"\$'((?:[^'\\]|\\.)*)(')?")
            quoted = escaped or self.take(r"'([^']*)(')?")
            if quoted:
                word += unescape(quoted.group(1)) if escaped else quoted.group(1)
                self.unclosed |= not quoted.group(2)
            elif self.take(r'\$?"'):
                while not self.take(r'"'):
                    if self.at >= len(self.text):
                        self.unclosed = True
                        break
                    word += self.piece()
            elif re.match(r"[ \t\r\n;&|()<>]", self.text[self.at]):
                break
            else:
                word += self.piece()
        return word

    def piece(self):
        """Read one character of a word, or a whole command substitution."""
        if self.take(r"\$\("):  # $(( too: it can be a subshell, and reading sums as commands is harmless
            self.script(")")
            return "$()"
        if self.take(r"`"):
            self.script("`")
            return "$()"
        if self.take(r"\\\n"):
            return ""
        return self.take(r"\\?(.)|\\").group(1) or ""

    def read_heredocs(self):
        for end, command in self.heredocs:
            body = self.take(r"(.*?)(?:^|(?<=\n))[ \t]*%s[ \t]*(?=\n|\Z)" % re.escape(end))
            if body and any(os.path.basename(word) in SHELLS for word in command[:1]):
                self.commands += simple_commands(body.group(1))
        self.heredocs = []


def simple_commands(text):
    reader = Reader(text)
    yield from reader.commands
    if reader.unclosed:
        for line in text.split("\n"):
            yield from Reader(line).commands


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
        elif arg == option or arg.startswith(option + "="):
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
    rest = after_options(args[1:], GH_VALUE_OPTIONS)
    call, args = args[:1] + rest[:1], args[1:]
    if agent == "reviewer" and (
            (call == ["pr", "review"] and has(args, "--approve", "a", "bFR", {"-b", "--body"}))
            or (call[:1] == ["api"] and any(APPROVAL.search(a) for a in args))):
        return "never approve a PR. Return the findings, or post them with --comment."
    if agent in READERS and call in (["pr", "create"], ["pr", "merge"]):
        return "this agent is read-only. Report what is needed instead."
    if agent in PUSHERS and call == ["pr", "merge"] and has(args, "--admin"):
        return "never merge past required checks or reviews. Arm auto-merge, or stop and report."
    if agent == "deploy-watcher" and call == ["pr", "revert"]:
        return "fix forward. This lane never reverts a merged change."
    return None


def aws_problem(agent, args):
    if agent != "diagnostician":
        return None
    rest = after_options(after_options(args, AWS_VALUE_OPTIONS)[1:], AWS_VALUE_OPTIONS) or [""]
    operation = rest[0]
    if (AWS_SECRETS.match(operation) or has(args, "--with-decryption")
            or (operation.startswith("get-parameter") and any(a.startswith("--cli-input") for a in args))
            or (operation == "get" and any(re.search("secret|token", a) for a in args))):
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


def agent_of(call):
    """Name the agent that makes this call. For a teammate, `agent_type` is the name its lead gave
    it, so look up its agent in the file that Claude Code keeps for the team."""
    name = call.get("agent_type") or ""
    if call.get("agent_id"):
        home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
        team = "session-" + (call.get("session_id") or "")[:8]
        try:
            with open(os.path.join(home, "teams", team, "config.json"), encoding="utf-8") as file:
                for member in json.load(file)["members"]:
                    if member["name"] == name:
                        return member.get("agentType") or name
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass  # no team, or a file we can't read: go by the name
    return name


def give_up(*_):
    raise TimeoutError


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        call = json.load(sys.stdin)
        agent, tool, tool_input = agent_of(call), call["tool_name"], call["tool_input"]
    except (ValueError, KeyError, AttributeError):
        print("agent-guard: can't read the hook input, so nothing was checked", file=sys.stderr)
        return 1
    if not agent.startswith(prefix):
        return 0
    if hasattr(signal, "SIGALRM"):  # answer before the hook's own timeout, which would let the call through
        signal.signal(signal.SIGALRM, give_up)
        signal.alarm(5)
    try:
        reason = problem(agent[len(prefix):], tool, tool_input)
    except (RecursionError, TimeoutError):
        reason = "this command is too complex to check. Split it into simpler ones."
    if reason:
        print("Blocked by agent-guard: " + reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
