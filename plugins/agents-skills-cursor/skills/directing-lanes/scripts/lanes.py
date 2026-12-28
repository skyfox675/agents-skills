#!/usr/bin/env python3
"""Start, list and stop this repo's looping lanes, each as its own Claude Code background session.

  lanes.py status                         one line per lane that has a session
  lanes.py start <lane>[=<interval>] ...  start lanes, such as: start pr-checks branch-ff=30m
  lanes.py stop <lane> ...                stop lanes; each conversation is kept

A lane that is already running isn't started twice. Lanes start in the primary checkout, in your
own permission mode.
"""
import json
import os
import re
import subprocess
import sys

LANES = {  # lane: (title, interval)
    "pr-dispatcher": ("PR-Dispatcher", "5m"),
    "pr-checks": ("PR-Checks", "5m"),
    "pr-comments": ("PR-Comments", "5m"),
    "pr-cleanup": ("PR-Cleanup", "30m"),
    "branch-ff": ("Branch-FF", "15m"),
    "ci-flake-hunter": ("CI-Flake-Hunter", "30m"),
    "ci-speed-hunter": ("CI-Speed-Hunter", "30m"),
    "token-bleed-hunter": ("Token-Bleed-Hunter", "1d"),
    "deploy-watcher": ("Deploy-Watcher", "5m"),
    "spec-refresh": ("Spec-Refresh", "1d"),
    "spec-init": ("Spec-Init", None),  # runs once
}
SPEC_PROMPTS = {  # these two run a command, not an agent of their own
    "spec-refresh": "Run /%sspelunking-refresh-spec with no argument. If it changes a spec, open a draft PR, "
                    "or update the one this lane already has open.",
    "spec-init": "/%sspelunking-init-spec",
}


def git(folder, *arguments):
    done = subprocess.run(["git", "-C", folder, "rev-parse", "--path-format=absolute", *arguments],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
    return done.stdout.strip()


def primary_checkout(folder):
    """The main checkout's folder, also from one of its worktrees. Empty outside a repo."""
    shared = git(folder, "--git-common-dir")
    return os.path.dirname(shared) if os.path.basename(shared) == ".git" else git(folder, "--show-toplevel")


def plugin():
    """The name and folder of the plugin this skill was installed with, if any."""
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
    manifest = os.path.join(folder, ".claude-plugin", "plugin.json")
    if not os.path.exists(manifest):
        return None, None
    with open(manifest) as file:
        return json.load(file)["name"], folder


def claude(*arguments, **options):
    return subprocess.run(["claude", *arguments], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, universal_newlines=True, **options)


def title(lane, repo):
    """The session's title. A director isn't in LANES, so its agent name is spelled out."""
    name = LANES[lane][0] if lane in LANES else "-".join(word.capitalize() for word in lane.split("-"))
    return "🔄 %s: %s" % (name, os.path.basename(repo))


def describe(session):
    if session["kind"] == "interactive":
        return "running in a terminal"
    if session.get("state") == "blocked":
        return "needs you (%s)" % session.get("waitingFor", "open it to see why")
    if session.get("state") == "working":
        return "running" if session.get("pid") else "no process"
    return {"done": "ended"}.get(session.get("state"), session.get("state"))


def is_live(session):
    return describe(session).startswith(("running", "needs you"))


def runs(session, lane, repo):
    """Whether a session is this lane: by its title, or by how it was started in a terminal."""
    if session.get("name") != title(lane, repo):
        if session["kind"] != "interactive" or not session.get("pid"):
            return False
        started = subprocess.run(["ps", "-o", "command=", "-p", str(session["pid"])], stdout=subprocess.PIPE,
                                 universal_newlines=True).stdout
        if not re.search(r"--agent[ =]([\w-]+:)?%s(\s|$)" % lane, started):
            return False
    return (session["cwd"] + "/").startswith(repo + "/") or primary_checkout(session["cwd"]) == repo


def everything():
    """Every session on this computer, also those that are over."""
    listed = claude("agents", "--json", "--all")
    try:
        return json.loads(listed.stdout)
    except ValueError:
        sys.exit("can't list the sessions: " + listed.stdout.strip())


def sessions(repo, listed=None):
    """The session of each lane in this repo: the live one, else the newest."""
    listed, found = everything() if listed is None else listed, {}
    for lane in LANES:
        own = [session for session in listed if runs(session, lane, repo)]
        if own:
            found[lane] = max(own, key=lambda s: (is_live(s), s["startedAt"]))
    return found


def agent_file(agent, homes):
    """The first of these folders that has the agent, and the fields of its file that Claude Code doesn't apply to a session by itself."""
    for home in homes:
        path = os.path.join(home, "agents", agent + ".md")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as file:
                return home, dict(re.findall(r'^(effort|autoCompactWindow|initialPrompt): "?(.*?)"?$', file.read(), re.M))
    return None, None


def own_homes(repo):
    return [os.path.join(home, ".claude") for home in (repo, os.path.expanduser("~"))]


def settings(lane, repo, plugin_folder):
    fields = agent_file(lane, [plugin_folder] if plugin_folder else own_homes(repo))[1]
    if fields is None:
        raise ValueError("no agent file in %s/.claude/agents or ~/.claude/agents; that checkout may be behind its remote" % repo)
    return fields


def flags(fields):
    """Claude Code ignores these two fields for a session started with --agent, so they go on the command line."""
    return [part for field, flag in (("effort", "--effort"), ("autoCompactWindow", "--autocompact")) if field in fields
            for part in (flag, fields[field])]


def launch_command(lane, interval, repo):
    name, folder = plugin()
    prefix = name + ":" if name else ""
    command, default = ["--bg", "--name", title(lane, repo)], LANES[lane][1]
    if lane in SPEC_PROMPTS:
        loop = "/loop %s " % (interval or default) if default else ""
        return command + ["--model", "sonnet", "--effort", "medium", loop + SPEC_PROMPTS[lane] % prefix]
    fields = settings(lane, repo, folder)
    command += ["--agent", prefix + lane] + flags(fields)
    own = re.match(r"/loop (\w+) start", fields.get("initialPrompt", ""))
    if own and not name:  # Claude Code ignores initialPrompt in a plugin's agent
        if interval not in (None, own.group(1)):
            raise ValueError("it starts its own loop every %s; change initialPrompt in its agent file" % own.group(1))
        return command
    return command + ["/loop %s start" % (interval or default)]


def launch(command, folder):
    """Start a background session: its id, or None and what claude said instead."""
    output = claude(*command, cwd=folder).stdout.strip()
    started = re.search(r"backgrounded · (\w+)", output)
    return started and started.group(1), output


def start(wanted, repo):
    running, failed = sessions(repo), False
    for lane, interval in wanted.items():
        if lane in running and is_live(running[lane]):
            print("%s: already %s" % (lane, describe(running[lane])))
            continue
        try:
            started, output = launch(launch_command(lane, interval, repo), repo)
        except ValueError as reason:
            started, output = None, str(reason)
        failed |= not started
        print("%s: %s" % (lane, "started " + started if started else "NOT started: " + output))
    return failed


def stop(wanted, repo):
    running, failed = sessions(repo), False
    for lane in wanted:
        session = running.get(lane)
        if not session or not is_live(session):
            print("%s: not running" % lane)
        elif session["kind"] == "interactive":
            print("%s: running in a terminal; close it there" % lane)
        else:
            done = claude("stop", session["id"])
            failed |= done.returncode != 0
            print("%s: %s" % (lane, done.stdout.strip()))
    return failed


def main(arguments):
    action, wanted = (arguments or [""])[0], dict((a.split("=") + [None])[:2] for a in arguments[1:])
    if action not in ("status", "start", "stop") or bool(wanted) == (action == "status"):
        sys.exit(__doc__)
    unknown = [lane for lane in wanted if lane not in LANES]
    if unknown:
        sys.exit("no lane called %s; the lanes are %s" % (", ".join(unknown), ", ".join(LANES)))
    if any(interval is not None and not re.fullmatch(r"\d+[mhd]", interval) for interval in wanted.values()):
        sys.exit("an interval looks like 30m, 6h or 1d")
    repo = primary_checkout(os.getcwd())
    if not repo:
        sys.exit("not in a git repository")
    if action != "status":
        return (start if action == "start" else stop)(wanted, repo)
    found = sessions(repo)
    for lane, session in found.items():
        print("%s: %s  %s" % (lane, describe(session), session.get("id", "")))
    if not found:
        print("no lanes in " + repo)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
