#!/usr/bin/env python3
"""Keep a fleet: one Claude Code background session per director, listed in .claude/fleet.json.

  fleet.py status                       each director, and the lanes of its repo
  fleet.py start <name> ... | all       start directors; one that is already up isn't started twice
  fleet.py stop <name> ... | all        stop directors; each conversation is kept, and so are the lanes
  fleet.py add <name> <folder> [--agent <agent>] [--owns <text>] [--say <text>]
  fleet.py remove <name>                take a director off the list; it isn't stopped

Run it in the fleet's folder, the one that holds .claude/fleet.json. A <folder> is relative to it.
--agent is the director's agent, dev-director if left out. --owns says what to send it. --say is
what it hears when it starts, such as "the PR lanes, and check them every 30 min".
Directors start in your own permission mode.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time

FILE = os.path.join(".claude", "fleet.json")
LANES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "directing-lanes", "scripts", "lanes.py")
OLD = 7  # days

if not os.path.exists(LANES):
    sys.exit("fleet.py needs the directing-lanes skill next to its own")
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("lanes", LANES)
lanes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lanes)


def load():
    if not os.path.exists(FILE):
        return {}
    with open(FILE, encoding="utf-8") as file:
        try:
            directors = json.load(file)["directors"]
        except (ValueError, KeyError, TypeError):
            directors = None
    if not isinstance(directors, dict) or not all(isinstance(d, dict) and d.get("folder") for d in directors.values()):
        sys.exit('%s must look like {"directors": {"library-app": {"folder": "library-app"}}}' % FILE)
    return directors


def save(directors):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as file:
        file.write(json.dumps({"directors": directors}, indent=2, ensure_ascii=False) + "\n")


def place(director):
    """The folder the director works in: its repo's main checkout, or the folder itself outside a repo."""
    folder = os.path.abspath(os.path.expanduser(director["folder"]))
    return (os.path.isdir(folder) and lanes.primary_checkout(folder)) or folder


def agent(director):
    return director.get("agent", "dev-director")


def session_of(director, listed):
    """The director's session: the one that is up, else the newest."""
    folder = place(director)
    own = [session for session in listed if lanes.runs(session, agent(director), folder)]
    return max(own, key=lambda s: (is_up(s), s["startedAt"])) if own else None


def is_up(session):
    """A director with nothing to do is listed as done. It still answers as long as its process runs."""
    return bool(session.get("pid"))


def describe(session):
    if session is None:
        return "not started"
    state = lanes.describe(session)
    if is_up(session) and state == "ended":
        state = "up, waiting for work"
    days = int((time.time() - session["startedAt"] / 1000) // 86400)
    return state + (", %d days old" % days if is_up(session) and days >= OLD else "")


def check(director):
    """Both fields end up on claude's command line, where a leading dash would make them an option."""
    name, say = agent(director), director.get("say", "")
    if not isinstance(name, str) or not re.fullmatch(r"\w[\w-]*", name):
        raise ValueError("agent must be the agent's own name, without a plugin in front")
    if not isinstance(say, str) or say.strip().startswith("-"):
        raise ValueError("say must be a text that doesn't start with a dash")


def command(director):
    """Find the agent the way Claude Code does: the repo's own, the user's own, then this plugin's."""
    check(director)
    folder, name = place(director), agent(director)
    if not os.path.isdir(folder):
        raise ValueError("there is no folder " + folder)
    plugin, plugin_folder = lanes.plugin()
    home, fields = lanes.agent_file(name, lanes.own_homes(folder) + ([plugin_folder] if plugin else []))
    if fields is None:
        raise ValueError("no agent called %s in %s/.claude/agents or ~/.claude/agents" % (name, folder))
    from_plugin = plugin and home == plugin_folder
    words = director.get("say", "").strip()
    if from_plugin or "initialPrompt" not in fields:  # else Claude Code puts the agent's own first words before ours
        words = ("start " + words).strip()
    return ["--bg", "--name", lanes.title(name, folder), "--agent", "%s:%s" % (plugin, name) if from_plugin else name,
            *lanes.flags(fields), *([words] if words else [])]


def start(names, directors):
    listed, failed = lanes.everything(), False
    for name in names:
        session = session_of(directors[name], listed)
        if session and is_up(session):
            print("%s: already up (%s)  %s" % (name, describe(session), session.get("id", "")))
            continue
        try:
            started, output = lanes.launch(command(directors[name]), place(directors[name]))
        except ValueError as reason:
            started, output = None, str(reason)
        failed |= not started
        print("%s: %s" % (name, "started " + started if started else "NOT started: " + output))
    return failed


def stop(names, directors):
    listed, failed = lanes.everything(), False
    for name in names:
        session = session_of(directors[name], listed)
        if not session or not is_up(session):
            print("%s: not running" % name)
        elif session["kind"] == "interactive":
            print("%s: running in a terminal; close it there" % name)
        else:
            done = lanes.claude("stop", session["id"])
            failed |= done.returncode != 0
            print("%s: %s" % (name, done.stdout.strip()))
    return failed


def status(directors):
    if not directors:
        print("no directors yet. Add one with: fleet.py add <name> <folder>")
        return
    listed = lanes.everything()
    for name, director in directors.items():
        session = session_of(director, listed)
        print("%s: %s  %s" % (name, describe(session), (session or {}).get("id", "")))
        print("  %s in %s%s" % (agent(director), place(director), " · " + director["owns"] if director.get("owns") else ""))
        if session:
            print("  write to: %s" % (session.get("name") or session.get("id", "")))
        for lane, found in lanes.sessions(place(director), listed).items():
            print("  %s: %s  %s" % (lane, lanes.describe(found), found.get("id", "")))


def add(wanted, directors):
    if not re.fullmatch(r"[\w.-]+", wanted.name) or wanted.name == "all":
        sys.exit("a name is one word, such as library-app")
    director = {"folder": wanted.folder}
    director.update({key: getattr(wanted, key) for key in ("agent", "owns", "say") if getattr(wanted, key)})
    try:
        check(director)
    except ValueError as reason:
        sys.exit(str(reason))
    if not os.path.isdir(place(director)):
        sys.exit("there is no folder " + place(director))
    twin = next((name for name, other in directors.items()
                 if name != wanted.name and (place(other), agent(other)) == (place(director), agent(director))), None)
    if twin:
        sys.exit("%s already has %s in that folder" % (twin, agent(director)))
    directors[wanted.name] = director
    save(directors)
    print("%s: saved in %s" % (wanted.name, FILE))


def main(arguments):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action")
    actions.add_parser("status")
    for action in ("start", "stop"):
        actions.add_parser(action).add_argument("names", nargs="+")
    actions.add_parser("remove").add_argument("name")
    adding = actions.add_parser("add")
    adding.add_argument("name")
    adding.add_argument("folder")
    for option in ("--agent", "--owns", "--say"):
        adding.add_argument(option)
    wanted = parser.parse_args(arguments)

    directors = load()
    if wanted.action == "add":
        return add(wanted, directors)
    names = [wanted.name] if wanted.action == "remove" else getattr(wanted, "names", [])
    names = list(directors) if names == ["all"] else names
    unknown = [name for name in names if name not in directors]
    if unknown:
        sys.exit("no director called %s; the fleet has %s" % (", ".join(unknown), ", ".join(directors) or "none"))
    if wanted.action == "remove":
        del directors[wanted.name]
        save(directors)
        print("%s: off the list. If it is still running, stop it with: claude agents" % wanted.name)
        return None
    if wanted.action in ("start", "stop"):
        return (start if wanted.action == "start" else stop)(names, directors)
    return status(directors)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
