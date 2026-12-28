#!/usr/bin/env python3
"""Claude Code SessionStart hook: title a lane's session, such as "🔄 PR-Checks: library".

It reads the hook's JSON on stdin and prints the title. It leaves a title alone that the
session already has, so a name given with `claude -n` or `/rename` stays.

  session-title.py            for agents in .claude/agents/, wired in each agent's frontmatter
  session-title.py <prefix>   for agents from a plugin, whose names start with "<plugin>:"
"""
import json
import os
import subprocess
import sys

TITLES = {
    "fleet-operator": "Fleet-Operator",
    "dev-director": "Dev-Director",
    "pr-dispatcher": "PR-Dispatcher",
    "pr-checks": "PR-Checks",
    "pr-comments": "PR-Comments",
    "pr-cleanup": "PR-Cleanup",
    "ci-speed-hunter": "CI-Speed-Hunter",
    "ci-flake-hunter": "CI-Flake-Hunter",
    "branch-ff": "Branch-FF",
}


def git_path(folder, option):
    done = subprocess.run(["git", "-C", folder, "rev-parse", "--path-format=absolute", option],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
    return done.stdout.strip()


def repo_name(folder):
    """Name the main checkout's folder, also from one of its worktrees or subfolders."""
    try:
        shared = git_path(folder, "--git-common-dir")
        top = os.path.dirname(shared) if os.path.basename(shared) == ".git" else git_path(folder, "--show-toplevel")
    except OSError:  # git isn't installed
        top = ""
    return os.path.basename(top or os.path.abspath(folder))


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else ""
    session = json.load(sys.stdin)
    agent = session.get("agent_type") or ""
    title = TITLES.get(agent[len(prefix):]) if agent.startswith(prefix) else None
    if title and not session.get("session_title"):
        title = "🔄 %s: %s" % (title, repo_name(session.get("cwd") or os.getcwd()))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "sessionTitle": title}}))


if __name__ == "__main__":
    main()
