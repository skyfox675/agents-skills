#!/usr/bin/env python3
"""Count this repo's implementer slots and claim an issue into one. For issues on GitHub.

  slots.py                                    the slots, the claims that hold one, and what is free
  slots.py check [<issue> ...]                are these issues claimed by you, within the count?
  slots.py claim <issue> --branch <branch> [--worktree <path>] [--unblock]
                                              claim an issue, but only into a free slot
  slots.py release <issue> --why <text>       give up a claim that has no open PR
  slots.py set <number>                       change the count on this computer; the operator decides that
  slots.py reset                              go back to the project's own count

Everyone who starts an implementer shares these slots: the pr-dispatcher lane, /dispatch, a director
and its project leads. A claim of yours holds a slot until its branch has a PR.

The count is `git config agents.slots` on this computer, else `slot-count` under `defaults` in
.claude/project-tools.json, else 3. Exit 1 is a no, with the reason. Exit 2 means that it can't tell.
"""
import argparse
import contextlib
import datetime
import json
import os
import re
import subprocess
import sys

DEFAULT = 3
RACE = datetime.timedelta(minutes=15)  # an older claim by someone else is a stale one, not a race
NAMES = {"claim-label": "agent-claimed", "lock-marker": "claude-lock:", "hold-label": "do-not-dispatch",
         "stale-window": "24h"}


class Unknown(Exception):
    """GitHub or git didn't answer."""


def run(*command):
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True)
    except OSError as error:
        raise Unknown(str(error))
    if done.returncode:
        raise Unknown((done.stderr or done.stdout).strip() or "%s failed" % " ".join(command[:3]))
    return done.stdout.strip()


def gh_json(*command):
    return json.loads(run("gh", *command) or "[]")


def git(*command):
    try:
        return run("git", *command)
    except Unknown:
        return ""


def project():
    """The project's own values for the placeholders, as /project-init saves them."""
    path = os.path.join(git("rev-parse", "--show-toplevel") or ".", ".claude", "project-tools.json")
    try:
        with open(path, encoding="utf-8") as file:
            found = json.load(file).get("defaults") or {}
    except (OSError, ValueError, AttributeError):
        found = {}
    return dict(NAMES, **{key: value for key, value in found.items() if value})


def limit(names):
    """The slot count, and where it comes from."""
    for value, source in ((git("config", "--get", "agents.slots"), "set on this computer"),
                          (str(names.get("slot-count", "")), "set by the project")):
        if re.fullmatch(r"[1-9]\d*", value):
            return int(value), source
    return DEFAULT, "the default"


def markers(names, comments):
    """Each operator's active lock: login -> its fields. A release ends that operator's lock.

    Anyone can comment on a public repo, so a lock counts only for the login that wrote the comment."""
    active = {}
    for comment in comments:
        body, author = comment["body"], (comment.get("author") or {}).get("login", "")
        found = re.search(r"<!-- %s (.*?) -->" % re.escape(names["lock-marker"]), body)
        if found:
            fields = dict(pair.split("=", 1) for pair in found.group(1).split() if "=" in pair)
            if fields.get("operator", author) == author:
                active[author] = fields
        elif body.startswith("Session lock released"):
            active.pop(author, None)
    return active


def claims(names, me):
    """Your claims on open issues: issue -> (branch, whether it holds a slot).

    One whose branch has a PR holds none, nor does one that is bundled with another issue."""
    issues = gh_json("issue", "list", "--assignee", me, "--label", names["claim-label"], "--state", "open",
                     "--limit", "200", "--json", "number,comments")
    if not issues:
        return {}
    pulls = gh_json("pr", "list", "--author", me, "--state", "all", "--limit", "200", "--json", "headRefName,state")
    opened = {pull["headRefName"] for pull in pulls if pull["state"] != "CLOSED"}
    found = {}
    for issue in issues:
        lock = markers(names, issue["comments"]).get(me, {})
        found[issue["number"]] = lock.get("branch", ""), "bundled_with" not in lock and lock.get("branch") not in opened
    return dict(sorted(found.items()))


def holding(found):
    return [issue for issue, (_, holds) in found.items() if holds]


def numbers(issues):
    return " ".join("#%d" % number for number in issues)


@contextlib.contextmanager
def one_at_a_time():
    """Two sessions on this computer must not take the last slot, or the same issue, at the same moment."""
    try:
        import fcntl
    except ImportError:  # Windows
        yield
        return
    folder = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    if not folder:
        raise Unknown("not in a git repository")
    with open(os.path.join(folder, "agents-slots.lock"), "w") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def when(text):
    try:
        return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return datetime.datetime.min


def lost_race(names, me, issue):
    """The other operator whose claim came first, if one claimed at the same time.

    A real claim also assigns the issue, which only a collaborator can do. A comment alone is no claim."""
    seen = gh_json("issue", "view", str(issue), "--json", "comments,assignees")
    assigned = {person["login"] for person in seen["assignees"]} | {me}
    claims = sorted((when(lock.get("at", "")), login) for login, lock in markers(names, seen["comments"]).items() if login in assigned)
    mine = next((at for at, login in claims if login == me), datetime.datetime.min)
    recent = [login for at, login in claims if at > datetime.datetime.min and mine - at < RACE]
    return recent[0] if recent and recent[0] != me else None


def claim(names, me, issue, branch, worktree, unblock):
    count, source = limit(names)
    found = claims(names, me)
    taken = holding(found)
    if issue in found:
        return "#%d is already claimed by you, on branch %s" % (issue, found[issue][0] or "unknown")
    if len(taken) >= count:
        return "no free slot: %d of %d are held (%s). Wait until a PR opens" % (len(taken), count, numbers(taken))
    seen = gh_json("issue", "view", str(issue), "--json", "state,labels,assignees")
    labels = {label["name"] for label in seen["labels"]}
    if seen["state"] != "OPEN":
        return "#%d is closed" % issue
    if names["hold-label"] in labels:
        return "#%d carries %s, which is the operator's hold" % (issue, names["hold-label"])
    if seen["assignees"] or names["claim-label"] in labels:
        owners = ", ".join(person["login"] for person in seen["assignees"]) or "someone"
        return "#%d is claimed or assigned already (%s)" % (issue, owners)

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = "\n".join([
        "**Agent session lock** — claimed by an automated session; do not assign to another agent.", "",
        "- operator: `%s`" % me, "- worktree: `%s`" % worktree, "- branch: `%s`" % branch, "- claimed at: `%s`" % now, "",
        "<!-- %s operator=%s worktree=%s branch=%s at=%s -->" % (names["lock-marker"], me, worktree.replace(" ", "%20"), branch, now), "",
        "This lock auto-expires after %s of no PR activity. If you can confirm the session has ended, reclaim by "
        "removing the `%s` label AND the `%s` assignee, then start work." % (names["stale-window"], names["claim-label"], me)])
    edit = ["gh", "issue", "edit", str(issue), "--add-label", names["claim-label"], "--add-assignee", me]
    run(*edit, *(["--remove-label", "blocked"] if unblock and "blocked" in labels else []))
    run("gh", "issue", "comment", str(issue), "--body", body)
    winner = lost_race(names, me, issue)
    if winner:  # the label stays, because the winner's lock needs it
        run("gh", "issue", "edit", str(issue), "--remove-assignee", me)
        run("gh", "issue", "comment", str(issue), "--body", "Session lock released — lost the claim race to %s." % winner)
        return "#%d went to %s, who claimed it at the same time" % (issue, winner)
    print("claimed #%d on %s · slots %d (%s) · free %d" % (issue, branch, count, source, count - len(taken) - 1))
    return None


def release(names, me, issue, why):
    if issue not in holding(claims(names, me)):
        return "#%d isn't a claim of yours without a PR, so there is nothing to give up" % issue
    run("gh", "issue", "edit", str(issue), "--remove-label", names["claim-label"], "--remove-assignee", me)
    run("gh", "issue", "comment", str(issue), "--body", "Session lock released — %s; issue remains open." % why.rstrip("."))
    print("released #%d" % issue)
    return None


def check(names, me, issues):
    count, found = limit(names)[0], claims(names, me)
    taken = holding(found)
    missing = [issue for issue in issues if issue not in found]
    if missing:
        return "claim %s first, with `slots.py claim`" % numbers(missing)
    if not found:
        raise Unknown("Nothing is claimed on GitHub; the issues may be in another tracker")
    if len(taken) > count:
        return "%d slots are held and the repo allows %d (%s)" % (len(taken), count, numbers(taken))
    return None


def plain(text):
    if not re.fullmatch(r"[^\s`<>]+", text):
        raise argparse.ArgumentTypeError("no spaces, backticks or angle brackets")
    return text


def number(text):
    if not re.fullmatch(r"#?[1-9]\d*", text):
        raise argparse.ArgumentTypeError("a number such as 12")
    return int(text.lstrip("#"))


def main(arguments):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action")
    actions.add_parser("check").add_argument("issues", nargs="*", type=number)
    claiming = actions.add_parser("claim")
    claiming.add_argument("issue", type=number)
    claiming.add_argument("--branch", required=True, type=plain)
    claiming.add_argument("--worktree", default="unknown", type=lambda text: re.sub(r"[`<>\n]", "", text))
    claiming.add_argument("--unblock", action="store_true")
    releasing = actions.add_parser("release")
    releasing.add_argument("issue", type=number)
    releasing.add_argument("--why", required=True)
    actions.add_parser("set").add_argument("count", type=number)
    actions.add_parser("reset")
    wanted = parser.parse_args(arguments)
    try:
        names = project()
        if wanted.action in ("set", "reset"):
            if wanted.action == "set":
                run("git", "config", "--local", "agents.slots", str(wanted.count))
            elif git("config", "--local", "--get", "agents.slots"):
                run("git", "config", "--local", "--unset", "agents.slots")
            print("slots %d (%s)" % limit(names))
            return 0
        me = run("gh", "api", "user", "--jq", ".login")
        if wanted.action == "claim":
            with one_at_a_time():
                reason = claim(names, me, wanted.issue, wanted.branch, wanted.worktree, wanted.unblock)
        elif wanted.action == "release":
            reason = release(names, me, wanted.issue, wanted.why)
        elif wanted.action == "check":
            reason = check(names, me, wanted.issues)
        else:
            (count, source), taken, reason = limit(names), holding(claims(names, me)), None
            print("slots %d (%s) · held %d%s · free %d" % (count, source, len(taken), ": " + numbers(taken) if taken else "",
                                                           max(0, count - len(taken))))
    except (Unknown, ValueError) as error:
        print("slots.py: can't tell. %s" % error, file=sys.stderr)
        return 2
    if reason:
        print(reason, file=sys.stderr)
    return 1 if reason else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
