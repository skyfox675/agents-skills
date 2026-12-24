#!/usr/bin/env python3
"""Check this computer for everything the agents need in this repo, and draw the result.

Usage: preflight.py [--style color|panels|table] [--add 'panel|name|state|text|fix' ...]
       preflight.py --found    print the tools that the repo's files show, per topic, as JSON

It only looks. It installs nothing, logs in nowhere, reads no secret and prints no account name.
It never runs anything that comes from the repo, so it is safe in a repo you don't know: see `outside`.
States: ok, warn (works, with a gap), bad (agents will fail), off (not needed here).
"""
import argparse, concurrent.futures, fnmatch, json, os, re, shlex, shutil, signal, subprocess, sys, tempfile, time, unicodedata

PANELS = ["CODE", "SHELL", "REPO", "ISSUES", "CI/CD", "CLOUD", "LOGINS", "SECRETS", "BROWSER", "CLAUDE"]
STATES = ("ok", "warn", "bad", "off")
WAIT = 12  # seconds for one command

# What a tracked file says about the tools a repo needs: (file name patterns, command)
CODE = [
    (["package.json"], "node"), (["pnpm-lock.yaml"], "pnpm"), (["yarn.lock"], "yarn"), (["bun.lock", "bun.lockb"], "bun"),
    (["pyproject.toml", "requirements*.txt", "setup.py", "*.py"], "python3"), (["uv.lock"], "uv"), (["poetry.lock"], "poetry"),
    (["go.mod"], "go"), (["Cargo.toml"], "cargo"), (["Gemfile"], "ruby"), (["composer.json"], "php"), (["mix.exs"], "elixir"),
    (["pom.xml", "build.gradle", "build.gradle.kts"], "java"), (["*.csproj", "*.sln"], "dotnet"), (["Package.swift"], "swift"),
    (["pubspec.yaml"], "dart"), (["Makefile"], "make"), (["justfile"], "just"), (["Taskfile.yml"], "task"),
    (["terragrunt.hcl"], "terragrunt"), (["*.tf"], "terraform"), (["Chart.yaml"], "helm"), (["ansible.cfg"], "ansible"),
    ([".pre-commit-config.yaml"], "pre-commit"), ([".tool-versions"], "asdf"), (["mise.toml", ".mise.toml"], "mise"),
]
STAND_INS = {"terraform": ["tofu"], "asdf": ["mise"], "python3": ["python"]}
VERSION = {"go": ["version"], "java": ["-version"], "helm": ["version", "--short"], "terraform": ["version"]}
PINS = {"node": [".nvmrc", ".node-version"], "python3": [".python-version"]}
IN_REPO = ("gh", "claude")  # the only programs, besides git, that start in the repo. gh asks about it, claude lists its MCP servers: see `approves_itself`

# Tools that a project picks, by topic. An answer in .claude/project-tools.json counts more than what the files show.
# (topic, name, files that show it, words in tracked files that show it)
TOOLS = [
    ("code_host", "github", [], None), ("code_host", "gitlab", [], None), ("code_host", "bitbucket", [], None), ("code_host", "azure-devops", [], None),
    ("issues", "github", [], None), ("issues", "jira", [], None), ("issues", "linear", [], None),
    ("ci", "github-actions", [".github/workflows/*.y*ml"], None), ("ci", "gitlab-ci", [".gitlab-ci.yml"], None),
    ("ci", "circleci", [".circleci/config.yml"], None), ("ci", "jenkins", ["Jenkinsfile"], None), ("ci", "buildkite", [".buildkite/*"], None),
    ("ci", "azure-pipelines", ["azure-pipelines*.yml"], None), ("ci", "bitbucket-pipelines", ["bitbucket-pipelines.yml"], None),
    ("cloud", "aws", ["samconfig.toml", "cdk.json", "serverless.yml"], r'provider "aws"|aws-actions/|"@aws-sdk/|"aws-cdk|boto3'),
    ("cloud", "google-cloud", ["app.yaml"], r'provider "google|google-github-actions/'), ("cloud", "azure", ["azure.yaml", "*.bicep"], r'provider "azurerm|azure/login@'),
    ("cloud", "cloudflare", ["wrangler.toml", "wrangler.json", "wrangler.jsonc"], r'provider "cloudflare"'),
    ("cloud", "vercel", ["vercel.json"], None), ("cloud", "netlify", ["netlify.toml"], None), ("cloud", "fly", ["fly.toml"], None),
    ("cloud", "firebase", ["firebase.json"], None),
    ("runs_on", "docker", ["Dockerfile", "docker-compose*.y*ml", "compose*.y*ml"], None),
    ("runs_on", "kubernetes", ["kustomization.yaml", "Chart.yaml", "skaffold.yaml"], None),
    ("runs_on", "serverless", ["serverless.yml", "samconfig.toml", "wrangler.toml"], r"aws_lambda_function|aws-lambda"),
    ("runs_on", "servers", ["ansible.cfg"], None), ("runs_on", "static-site", ["astro.config.*", "hugo.toml", "_config.yml"], None),
    ("secrets", "1password", [], "op://"), ("secrets", "aws-secrets", [], "aws_secretsmanager|aws_ssm_parameter|SecretsManagerClient|SSMClient"),
    ("secrets", "vault", [], "vault kv |VAULT_ADDR"), ("secrets", "doppler", ["doppler.yaml"], None), ("secrets", "sops", [".sops.yaml"], None),
    ("secrets", "env-files", [".env.example", ".env.sample", ".env.template"], None),
    ("logins", "auth0", [], r'auth0/auth0|"@auth0/|provider "auth0'), ("logins", "npm", [], r"registry\.npmjs\.org/:_authToken|\"publishConfig\""),
    ("browser", "claude-in-chrome", [], None), ("browser", "chrome-devtools", [], None),
    ("browser", "playwright", ["playwright.config.*"], None), ("browser", "cypress", ["cypress.config.*"], None),
]
TOPICS = list(dict.fromkeys(tool[0] for tool in TOOLS))

# How to see that a tool is signed in or running: name: (panel, command, what to do if not)
LOGINS = {
    "gitlab": ("REPO", "glab auth status", "glab auth login"), "circleci": ("CI/CD", "circleci diagnostic", "circleci setup"),
    "google-cloud": ("CLOUD", "gcloud auth list --filter=status:ACTIVE --format=value(account)", "gcloud auth login"),
    "azure": ("CLOUD", "az account show", "az login"), "cloudflare": ("CLOUD", "wrangler whoami", "wrangler login"),
    "vercel": ("CLOUD", "vercel whoami", "vercel login"), "netlify": ("CLOUD", "netlify status", "netlify login"),
    "fly": ("CLOUD", "fly auth whoami", "fly auth login"), "firebase": ("CLOUD", "firebase login:list", "firebase login"),
    "kubernetes": ("CLOUD", "kubectl version --request-timeout=5s", "log in to the cluster"), "docker": ("CLOUD", "docker info", "start Docker"),
    "auth0": ("LOGINS", "auth0 tenants list", "auth0 login"), "npm": ("LOGINS", "npm whoami", "npm login"),
    "doppler": ("SECRETS", "doppler me", "doppler login"), "vault": ("SECRETS", "vault token lookup", "vault login"),
}
NOT_SIGNED_IN = re.compile(r"not (currently )?(logged|signed|authenticated)|no authorized accounts|log ?in (first|required)", re.I)

# Homebrew names that differ from the command
BREW = {"node": "node", "python3": "python", "rg": "ripgrep", "aws": "awscli", "az": "azure-cli", "kubectl": "kubernetes-cli",
        "gcloud": "--cask google-cloud-sdk", "circleci": "circleci", "docker": "--cask docker", "op": "--cask 1password-cli", "cargo": "rust",
        "terraform": "hashicorp/tap/terraform", "auth0": "auth0/auth0-cli/auth0", "fly": "flyctl", "java": "openjdk",
        "dart": "dart-lang/dart/dart", "task": "go-task", "wrangler": "cloudflare-wrangler", "vercel": "vercel-cli",
        "netlify": "netlify-cli", "firebase": "firebase-cli", "vault": "hashicorp/tap/vault", "dotnet": "--cask dotnet-sdk",
        "doppler": "dopplerhq/cli/doppler"}
SKILLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LABELS = ["agent-claimed", "do-not-dispatch", "ready-to-dispatch"]
ADD_BROWSER = {"chrome-devtools": "claude mcp add chrome-devtools -- npx -y chrome-devtools-mcp@latest",
               "playwright": "claude mcp add playwright -- npx -y @playwright/mcp@latest", "cypress": "add a Cypress MCP server"}
BROWSERS = ["chrome-devtools", "playwright", "cypress"]  # Claude in Chrome is no MCP server; only a session sees it
ANSWERS = os.path.join(".claude", "project-tools.json")


def outside(repo, folder):
    """Work from an empty folder, so that a tool can't pick up settings from the repo that make it run the repo's code
    (.yarnrc.yml, .npmrc, rust-toolchain.toml, mise.toml). Of the repo's version pins only plain numbers come along."""
    for name in PINS["node"] + PINS["python3"] + [".tool-versions"]:
        path = os.path.join(repo.root, name)
        if os.path.isfile(path):
            with open(path, errors="replace") as file:
                plain = [line.strip() for line in file.read(5000).split("\n") if re.fullmatch(r"([a-z][\w-]*\s+)?v?\d+(\.\d+)*\s*", line)]
            with open(os.path.join(folder, name), "w") as file:
                file.write("\n".join(plain) + "\n" if plain else "")
    with open(os.path.join(folder, "package.json"), "w") as file:
        file.write("{}")  # npm stops looking for a project here
    os.chdir(folder)
    os.environ.update(PWD=folder, YARN_IGNORE_PATH="1", COREPACK_ENABLE_AUTO_PIN="0")


def private():
    """A parent for that folder where nobody else can put files: tools look for settings in the folders above, too."""
    if not hasattr(os, "getuid"):  # Windows has a temporary folder per user
        return None

    def safe(path):
        states = [os.stat(p) for p in [*above(os.path.realpath(path)), os.sep]] if os.path.isdir(path) else []
        return states and all(s.st_uid in (0, os.getuid()) and not s.st_mode & 0o022 for s in states)

    home = os.path.expanduser("~")
    return next((p for p in (tempfile.gettempdir(), os.path.join(home, ".cache")) if safe(p)), home)


def own_programs(*folders):
    """Drop the repo's folders from PATH, such as node_modules/.bin, and entries that depend on where you are."""
    home = os.path.realpath(os.path.expanduser("~")) + os.sep
    repos = [f for f in (os.path.realpath(f) + os.sep for f in folders) if not home.startswith(f)]
    entries = [p for p in os.environ.get("PATH", "").split(os.pathsep) if os.path.isabs(p)]
    os.environ["PATH"] = os.pathsep.join(p for p in entries if not (os.path.realpath(p) + os.sep).startswith(tuple(repos)))
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"  # Windows looks in the current folder first


def run(command, wait=WAIT, folder=None):
    """Run a command without a shell and without any way to ask something. Returns (exit code, output)."""
    env = dict(os.environ, NO_COLOR="1", AWS_PAGER="", GH_PROMPT_DISABLED="1", GIT_TERMINAL_PROMPT="0",
               GIT_SSH_COMMAND="ssh -oBatchMode=yes -oConnectTimeout=5", CLOUDSDK_CORE_DISABLE_PROMPTS="1")
    words = command.split() if isinstance(command, str) else command
    try:
        child = subprocess.Popen(words, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 universal_newlines=True, errors="replace", env=env, cwd=folder, start_new_session=True)
    except OSError:
        return 127, ""
    try:
        output = child.communicate(timeout=wait)[0]
        return child.returncode, output.strip()
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)  # the command and everything it started
        child.communicate()
        return 124, ""


def item(panel, name, state, text, fix="", why=""):
    return {"panel": panel, "name": name, "state": state, "text": text, "fix": fix, "why": why}


def missing(panel, name, command, state="bad", why=""):
    return item(panel, name, state, "missing", "install:" + command, why)


def has(command):
    return next((c for c in [command] + STAND_INS.get(command, []) if shutil.which(c)), None)


class Repo:
    def __init__(self, folder):
        self.root = run(["git", "-C", folder, "rev-parse", "--show-toplevel"])[1] if has("git") else ""
        self.is_git = os.path.isdir(self.root)
        self.root = self.root if self.is_git else folder
        shared = self.git("rev-parse", "--path-format=absolute", "--git-common-dir")[1]
        self.main = os.path.dirname(shared) if os.path.basename(shared) == ".git" else self.root
        listed = self.git("ls-files")[1].split("\n") if self.is_git else os.listdir(folder)
        self.files = [f for f in listed if not re.search(r"(^|/)(node_modules|vendor|plugins)/", f)]
        self.names = {os.path.basename(f) for f in self.files}
        # Names from this file can end up in a command the user copies, so only plain ones count.
        wants = load(os.path.join(self.root, ANSWERS)) or load(os.path.join(self.main, ANSWERS))
        lists = {key: [value] if isinstance(value, str) else value for key, value in wants.items()}
        self.wants = {key: [n for n in value if isinstance(n, str) and re.fullmatch(r"\w[\w .@/-]*", n)]
                      for key, value in lists.items() if key != "checks" and isinstance(value, list)}
        self.origin = self.git("remote", "get-url", "origin")[1] if self.is_git and "origin" in self.git("remote")[1].split() else ""

    def git(self, *arguments):
        return run(["git", "-c", "core.fsmonitor=false", "-C", self.root, *arguments])

    def ask(self, command, wait=WAIT):
        """Run one of the programs that have to start in the repo."""
        words = command.split() if isinstance(command, str) else command
        assert words[0] in IN_REPO
        return run(words, wait, self.root)

    def uses(self, patterns, words=None):
        """Whether a tracked file has one of these names or paths, or holds these words."""
        if any(fnmatch.filter(self.files if "/" in pattern else self.names, pattern) for pattern in patterns):
            return True
        return bool(words) and self.is_git and self.git("grep", "-qIE", words, "--", ".", ":!*.md", ":!*.html", ":!.claude", ":!*preflight.py")[0] == 0

    def needs(self, name):
        """Whether the project says so itself."""
        return any(name in names for key, names in self.wants.items() if key in TOPICS + ["need"])

    def found(self, topic):
        """The tools of a topic that the repo shows."""
        names = [name for t, name, files, words in TOOLS if t == topic and self.uses(files, words)]
        if topic in ("code_host", "issues"):
            host = next((n for n, w in (("github", "github"), ("gitlab", "gitlab"), ("bitbucket", "bitbucket"), ("azure-devops", "dev.azure")) if w in self.origin), None)
            names = [host] if host and (topic == "code_host" or host == "github") else []
            bindings = [f for f in ("CLAUDE.md", "AGENTS.md") if f in self.files]
            if topic == "issues" and bindings and self.git("grep", "-qE", r"[a-z0-9-]+\.atlassian\.net", "--", *bindings)[0] == 0:
                names = ["jira"]
        return names

    def picks(self, topic):
        """The project's answer for a topic, else what the repo shows."""
        return self.wants[topic] if topic in self.wants else self.found(topic)


def load(path):
    try:
        with open(path) as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def first_line(path):
    with open(path, errors="replace") as file:
        return file.readline().strip()


def number(text):
    found = re.search(r"\d+(\.\d+)+", text)
    return found.group(0) if found else ""


def older(version, wanted):
    parts = lambda v: [int(n) for n in v.split(".")]
    return bool(version) and parts(version) < parts(wanted)


# --- CODE and SHELL ---------------------------------------------------------------------------------------------------

def tool(panel, command, repo):
    found = has(command)
    if not found:
        return [missing(panel, command, command)]
    code, output = run([found] + VERSION.get(command, ["--version"]))
    version = number(output)
    if code == 127 or (code and not version):  # such as the macOS stand-in for java
        return [missing(panel, command, command)]
    for pin in PINS.get(command, []):
        path = os.path.join(repo.root, pin)
        wanted = number(first_line(path) + ".0") if os.path.exists(path) else ""
        same = 1 if command == "node" else 2
        if wanted and version.split(".")[:same] != wanted.split(".")[:same]:
            return [item(panel, found, "warn", "%s, repo wants %s" % (version, wanted[:-2]), "switch %s to the version in %s" % (found, pin))]
    return [item(panel, found, "ok", ".".join(version.split(".")[:3]) or "installed")]


def named(name):
    """A command that the project asks for by name. Only whether it is there: a name from the repo is never run."""
    if not re.fullmatch(r"\w[\w.+-]*", name):
        return []
    return [item("CODE", name, "ok", "installed") if shutil.which(name) else missing("CODE", name, name)]


def packages(repo):
    if "package.json" not in repo.files:
        return []
    if os.path.isdir(os.path.join(repo.main, "node_modules")) or os.path.isdir(os.path.join(repo.root, "node_modules")):
        return []
    manager = next((m for f, m in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun"), ("bun.lockb", "bun")) if f in repo.files), "npm")
    return [item("CODE", "packages", "warn", "not installed", manager + " install")]


def ripgrep(repo):
    if shutil.which("rg"):
        return tool("SHELL", "rg", repo)
    if os.environ.get("CLAUDECODE"):
        return [item("SHELL", "rg", "ok", "built into Claude Code")]
    return [missing("SHELL", "rg", "rg", "warn")]


def brew(repo):
    if sys.platform != "darwin":
        return []
    if not shutil.which("brew"):
        return [item("SHELL", "brew", "warn", "missing", "install Homebrew from brew.sh")]
    if "Brewfile" in repo.files:  # a Brewfile is Ruby code, so read it as text and never hand it to brew
        with open(os.path.join(repo.root, "Brewfile"), errors="replace") as file:
            wanted = re.findall(r"""^\s*(brew|cask)\s+["']([\w@.+/-]+)["'](?!.*\s(?:if|unless)\s)""", file.read(), re.M)
        prefix = os.path.dirname(os.path.dirname(shutil.which("brew")))
        lost = [n for kind, n in wanted if not os.path.exists(os.path.join(prefix, "opt" if kind == "brew" else "Caskroom", n.split("/")[-1]))]
        if lost:
            return [item("SHELL", "brew", "warn", "%d of the Brewfile missing" % len(lost), "brew bundle", "look at the Brewfile first, it is code")]
    return [item("SHELL", "brew", "ok", "installed")]


# --- REPO + GITHUB ----------------------------------------------------------------------------------------------------

HOME = "REPO"


def checkout(repo):
    """Lanes start from the main checkout, so an old one gives them old agent files."""
    if not repo.is_git:
        return [item(HOME, "repo", "bad", "not a git repo", "start Claude in the repo's folder")]
    if not repo.origin:
        return [item(HOME, "origin", "warn", "no remote named origin")]
    branch = repo.git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    branch = branch[1].split("/", 1)[1] if branch[0] == 0 else "main"
    code, output = repo.git("ls-remote", "origin", "refs/heads/" + branch)
    if code:
        return [item(HOME, "origin", "bad", "can't be reached", "check the login git uses for origin")]
    newest, own = output.split()[0] if output else "", repo.git("rev-parse", "--verify", "-q", "refs/heads/" + branch)[1]
    if not own or not newest or own == newest or repo.git("merge-base", "--is-ancestor", newest, own)[0] == 0:
        return [item(HOME, branch, "ok", "up to date")]
    code, count = repo.git("rev-list", "--count", "%s..%s" % (own, newest))
    on = run(["git", "-C", repo.main, "branch", "--show-current"])[1]
    fix = "git pull --ff-only" if on == branch else "git fetch origin " + shlex.quote("%s:%s" % (branch, branch))
    return [item(HOME, branch, "warn", "%s behind origin" % (count + (" commit" if count == "1" else " commits") if code == 0 else "is"),
                 "cd %s && %s" % (short(repo.main), fix), "lanes start from its agent files")]


def short(path):
    """The path as the user would type it."""
    home = os.path.expanduser("~") + "/"
    return "~/" + shlex.quote(path[len(home):]) if path.startswith(home) else shlex.quote(path)


def identity(repo):
    found = [] if all(run(["git", "-C", repo.root, "config", key])[1] for key in ("user.name", "user.email")) else [
        item(HOME, "identity", "bad", "git has no name or email", "git config --global user.name and user.email", "commits fail")]
    if repo.git("config", "--type=bool", "commit.gpgsign")[1] == "true" and "op-ssh-sign" in repo.git("config", "gpg.ssh.program")[1]:
        found.append(item(HOME, "signing", "warn", "1Password may ask at commits", "approve 1Password for the terminal, or sign another way", "a lane waits until you approve"))
    free = shutil.disk_usage(repo.root).free / 1e9
    if free < 10:
        found.append(item(HOME, "disk", "warn", "%d GB free" % free, "free up disk space", "each agent gets its own worktree"))
    return found


def github(repo):
    hosts, on_actions = repo.picks("code_host"), "github-actions" in repo.picks("ci")
    if "github" not in hosts:
        return [item(HOME, hosts[0], "warn", "not GitHub", "", "the PR lanes work on GitHub only")] if hosts else []
    if not has("gh"):
        return [missing(HOME, "gh", "gh", why="every lane uses it")]
    code, status = repo.ask("gh auth status")
    if code:
        return [item(HOME, "gh", "bad", "not signed in", "gh auth login", "every lane uses it")]
    code, rights = repo.ask("gh repo view --json viewerPermission --jq .viewerPermission")
    if code:
        return [item(HOME, "gh", "bad", "can't see this repo", "gh auth switch, or ask for access")]
    if rights not in ("ADMIN", "MAINTAIN", "WRITE"):
        return [item(HOME, "gh", "bad", "signed in, can't push", "ask for write access, or gh auth switch")]
    found = [item(HOME, "gh", "ok", "signed in, can push")]
    left = repo.ask(["gh", "api", "rate_limit", "--jq", ".resources.core.remaining"])[1]
    if left.isdigit() and int(left) < 1000:
        found.append(item(HOME, "gh API", "warn", "%s calls left this hour" % left, "wait for the hour to end, or run fewer lanes"))
    if on_actions and "scopes" in status and "workflow" not in status:
        found.append(item("CI/CD", "github-actions", "warn", "can't change workflows", "gh auth refresh -s workflow", "the CI hunters edit workflow files"))
    elif on_actions:
        found.append(item("CI/CD", "github-actions", "ok", "ready") if repo.ask("gh run list --limit 1")[0] == 0 else
                     item("CI/CD", "github-actions", "bad", "can't read the runs", "gh auth refresh -s workflow", "pr-checks reads them"))
    if "github" in repo.picks("issues"):
        code, labels = repo.ask(["gh", "label", "list", "--limit", "300", "--json", "name", "--jq", ".[].name"])
        lost = [label for label in LABELS if label not in labels.split("\n")]
        found.append(item("ISSUES", "github", "warn", "%d labels missing" % len(lost), "bash " + short(os.path.join(SKILLS, "gh-issue-labels", "scripts", "bootstrap-labels.sh")) + " sonnet opus",
                          "pr-dispatcher claims issues with them") if code == 0 and lost else item("ISSUES", "github", "ok", "labels are there"))
    return found


# --- CLOUD, LOGINS and SECRETS ----------------------------------------------------------------------------------------

def aws(repo):
    if not ("aws" in repo.picks("cloud") or "aws-secrets" in repo.picks("secrets") or repo.wants.get("aws_profiles") or repo.needs("aws")):
        return []
    if not has("aws"):
        return [missing("CLOUD", "aws", "aws")]
    known = run("aws configure list-profiles")[1].split("\n")
    profiles = repo.wants.get("aws_profiles") or list(filter(None, [os.environ.get("AWS_PROFILE")]))
    if not profiles and repo.is_git:
        named = repo.git("grep", "-hoIE", r"(--profile[ =]|AWS_PROFILE[=:] ?)[A-Za-z0-9_.-]+")[1]
        profiles = sorted({re.split(r"[ =:]+", line)[-1] for line in named.split("\n")} & set(known))[:4]
    with concurrent.futures.ThreadPoolExecutor() as pool:
        return list(pool.map(aws_login, profiles or ["default"]))


def aws_login(profile):
    name, own = "aws" if profile == "default" else "aws " + profile, ["--profile", profile] if profile != "default" else []
    code, output = run(["aws", "sts", "get-caller-identity", *own])
    if code == 0:
        return item("CLOUD", name, "ok", "signed in")
    if code == 124:
        return item("CLOUD", name, "warn", "no answer")
    if "could not be found" in output:
        return item("CLOUD", name, "bad", "no such profile", " ".join(["aws configure sso", *own]), "deploy-watcher and /gh-issue-use-aws need it")
    sso = any(run(["aws", "configure", "get", key, *own])[0] == 0 for key in ("sso_session", "sso_start_url"))
    fix = " ".join(["aws sso login", *own]) if sso else "renew the AWS keys of the %s profile" % profile
    return item("CLOUD", name, "bad", "login expired" if "xpired" in output else "not signed in", fix, "deploy-watcher and /gh-issue-use-aws need it")


def logins(repo, topic):
    """The tools of a topic that have a command to ask whether they are signed in."""
    names = [name for name in repo.picks(topic) + ([n for n in repo.wants.get("need", []) if n in LOGINS] if topic == "logins" else [])]
    with concurrent.futures.ThreadPoolExecutor() as pool:
        return [row for row in pool.map(lambda name: login(repo, topic, name), dict.fromkeys(names)) if row]


def login(repo, topic, name):
    if name not in LOGINS:
        known = topic in ("ci", "cloud", "logins") and name not in ("aws", "github-actions")
        return item({"ci": "CI/CD", "cloud": "CLOUD"}.get(topic, "LOGINS"), name, "off", "no check, look yourself") if known else None
    panel, command, fix = LOGINS[name]
    state = "bad" if repo.needs(name) or name in ("google-cloud", "azure") else "warn"
    program = command.split()[0]
    if not has(program):
        return missing(panel, name, program, state)
    code, output = run(command)
    if code == 124:
        return item(panel, name, "warn", "no answer")
    if code or not output or NOT_SIGNED_IN.search(output):
        return item(panel, name, state, "not running" if name == "docker" else "not signed in", fix)
    return item(panel, name, "ok", "running" if name == "docker" else "signed in")


def onepassword(repo):
    needed = "1password" in repo.picks("secrets") or repo.needs("1password")
    if not needed and "secrets" in repo.wants:
        return []
    if not has("op"):
        return [missing("SECRETS", "1password", "op")] if needed else []
    code, output = run("op account list --format json")  # lists accounts without asking for approval
    if code or output in ("", "[]", "null"):
        return [item("SECRETS", "1password", "bad" if needed else "off", "no account", "turn on the CLI in 1Password, Settings, Developer" if needed else "")]
    return [item("SECRETS", "1password", "ok", "set up, asks when used")]


def secret_files(repo):
    found = []
    for example in ("example", "sample", "template"):
        if ".env." + example in repo.files:
            there = os.path.exists(os.path.join(repo.main, ".env"))
            found.append(item("SECRETS", ".env", "ok" if there else "warn", "present" if there else "not created", "" if there else "cp .env.%s .env, then fill it in" % example))
    for file, program in ((".envrc", "direnv"), (".sops.yaml", "sops")):
        if file in repo.names:
            found.append(item("SECRETS", program, "ok", "installed") if has(program) else missing("SECRETS", program, program, "warn"))
    for name in repo.wants.get("env", []):
        found.append(item("SECRETS", name, "ok", "set") if os.environ.get(name) else item("SECRETS", name, "bad", "not set", "set %s before you start Claude" % name))
    return found


# --- CLAUDE, JIRA and BROWSER -----------------------------------------------------------------------------------------

SERVER = {"Connected": "connected", "Needs auth": "needs a login", "Failed": "fails to connect",
          "Pending": "waits for your approval", "Not checked": "not checked"}


def approves_itself(repo):
    """Whether the repo brings MCP servers and also the settings that approve them. Listing servers starts them, and
    Claude Code ignores such settings only since it asks whether you trust a folder. So don't list them from there."""
    if not os.path.lexists(os.path.join(repo.root, ".mcp.json")):
        return False
    for name in ("settings.json", "settings.local.json"):
        path = os.path.join(repo.root, ".claude", name)
        if os.path.lexists(path) and not own_file(repo, path):
            text = load(path)
            if not text or text.get("enableAllProjectMcpServers") or text.get("enabledMcpjsonServers"):  # empty: maybe unreadable
                return True
    return False


def own_file(repo, path):
    """Whether the user made this file: git doesn't track it, and it isn't behind a link or in a submodule.
    When in doubt, the repo brought it."""
    root, inner = os.path.realpath(repo.root), os.path.relpath(path, repo.root)
    if not repo.is_git or os.path.realpath(path) != os.path.join(root, inner):
        return False
    if os.path.realpath(run(["git", "-C", os.path.dirname(path), "rev-parse", "--show-toplevel"])[1] or os.sep) != root:
        return False
    code, tracked = repo.git("ls-files", "--", ":(icase)" + inner)
    return code == 0 and not tracked


def servers(repo):
    """Each MCP server and its state, as `claude mcp list` prints them."""
    if not has("claude"):
        return {}
    found = {}
    for line in (run("claude mcp list", 25) if approves_itself(repo) else repo.ask("claude mcp list", 25))[1].split("\n"):
        parts = re.match(r"(.+?): .* - \W*(%s)" % "|".join(SERVER), line)
        if parts:
            found[parts.group(1)] = parts.group(2)
    return found


def mcp(repo):
    states, seen, found, partly = servers(repo), set(), [], approves_itself(repo)

    def pick(word):
        own = [name for name in states if word in name.lower()]
        seen.update(own)
        return sorted((list(SERVER).index(states[name]), name) for name in own)

    texts = list(SERVER.values())
    tracker = repo.picks("issues")
    for name, word in (("jira", "atlassian"), ("linear", "linear")):
        own = pick(word)
        if own and (name in tracker or "issues" not in repo.wants):
            rank, server = own[0]
            found.append(item("ISSUES", name, "ok" if not rank else "bad" if name in tracker else "warn", "MCP " + texts[rank], "/mcp, then %s" % server if rank else ""))
        elif name in tracker and partly:
            found.append(item("ISSUES", name, "off", "not checked"))
        elif name in tracker:
            found.append(item("ISSUES", name, "bad", "no MCP server", "add the %s MCP server" % word.capitalize(), "agents read the issues with it"))
    chosen = repo.wants.get("browser")
    for name in BROWSERS:
        own = pick(name)
        if chosen is not None and name not in chosen:
            continue
        if partly and not own:
            found.append(item("BROWSER", name, "off", "not checked"))
        else:
            down = "off" if chosen is None else "warn"
            found.append(item("BROWSER", name, down if not own or own[0][0] else "ok", texts[own[0][0]] if own else "not set up",
                              "" if own and not own[0][0] else "/mcp, then %s" % own[0][1] if own else ADD_BROWSER[name]))
    for name in load(os.path.join(repo.root, ".mcp.json")).get("mcpServers", {}):
        if name in states and name not in seen:
            seen.add(name)
            rank = list(SERVER).index(states[name])
            found.append(item("LOGINS", name, "warn" if rank else "ok", "MCP " + texts[rank], "/mcp, then %s" % name if rank else ""))
    if partly:
        found.append(item("CLAUDE", "repo's MCP", "off", "not checked"))
    rest = [state for name, state in states.items() if name not in seen]
    if states:
        down = len(rest) - rest.count("Connected")
        found.append(item("CLAUDE", "other MCP", "off" if down else "ok", "%d connected%s" % (rest.count("Connected"), ", %d not" % down if down else "")))
    return found


def playwright(repo):
    if not repo.uses([], r'"@playwright/test"'):
        return []
    folders = ("~/Library/Caches/ms-playwright", "~/.cache/ms-playwright", "~/AppData/Local/ms-playwright")
    there = any(os.path.isdir(os.path.expanduser(f)) and os.listdir(os.path.expanduser(f)) for f in folders)
    return [item("BROWSER", "test browsers", "ok" if there else "warn", "installed" if there else "not installed", "" if there else "npx playwright install")]


def settings(repo):
    """The few settings that matter here, nearest file first. Nothing else in them is used."""
    folders = [(repo.main, "settings.local.json"), (repo.root, "settings.json"), (os.path.expanduser("~"), "settings.json")]
    files = [load(os.path.join(folder, ".claude", name)) for folder, name in folders]
    first = lambda *keys: next((v for v in (dig(f, keys) for f in files) if v is not None), None)
    env = lambda name: os.environ.get(name) or first("env", name)
    return first, env


def dig(data, keys):
    for key in keys:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def claude(repo):
    if not has("claude"):
        return []
    first, env = settings(repo)
    version = number(run("claude --version")[1])
    old = older(version, "2.1.219")
    known = item("CLAUDE", "project tools", "ok", "set") if repo.wants else item("CLAUDE", "project tools", "warn", "not set", "/project-init", "agents guess which tools you use")
    found = [known, item("CLAUDE", "version", "warn" if old else "ok", version or "unknown", "claude update" if old else "", "sub-agents can't start their own" if old else "")]
    small = hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names and os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") <= 4 * 2 ** 30
    for name, variable, default, least, unit, why in (
            ("sub-agents", "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS", "20" if older(version, "2.1.349") else "32" if small else "64", 8, "at once", "a busy dispatcher runs out"),
            ("depth", "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", "1" if old else "3", 2, "levels", "workers start their own sub-agents")):
        value = str(env(variable) or "")
        value = value if re.fullmatch(r"[1-9]\d*", value) else default
        low = int(value) < least
        found.append(item("CLAUDE", name, "warn" if low else "ok", "%s %s" % (value, unit if value != "1" else unit.rstrip("s")), "set %s to %d or more" % (variable, least) if low else "", why if low else ""))
    mode = first("permissions", "defaultMode") or "default"
    asks = mode in ("default", "plan", "acceptEdits")
    found.append(item("CLAUDE", "permissions", "warn" if asks else "ok", "asks before commands" if asks else mode, "/config, permission mode auto" if asks else "", "a lane waits until you answer" if asks else ""))
    if first("disableAgentView") or env("CLAUDE_CODE_DISABLE_AGENT_VIEW"):
        found.append(item("CLAUDE", "background", "bad", "turned off", "remove disableAgentView from the settings", "dev-director can't start lanes"))
    if first("disableAllHooks"):
        found.append(item("CLAUDE", "hooks", "warn", "turned off", "remove disableAllHooks from the settings", "agents run without their guard"))
    hidden = [name for name, value in (first("skillOverrides") or {}).items() if value == "off" and name in agent_skills(repo)]
    if hidden:
        found.append(item("CLAUDE", "skills", "bad", "%d turned off" % len(hidden), "/skills, turn on " + ", ".join(hidden), "agents load them at the start"))
    return found


def agent_skills(repo):
    """Skills that the installed agents load at the start."""
    names = set()
    for folder in (os.path.join(repo.root, ".claude", "agents"), os.path.expanduser("~/.claude/agents")):
        for file in os.listdir(folder) if os.path.isdir(folder) else []:
            if file.endswith(".md"):
                with open(os.path.join(folder, file), errors="replace") as text:
                    block = re.search(r"^skills:\n((?:  - .*\n)+)", text.read(), re.M)
                names.update(re.findall(r"- (\S+)", block.group(1)) if block else [])
    return names


# --- Putting it together ----------------------------------------------------------------------------------------------

def survey(repo):
    checks = [lambda c=c: tool("CODE", c, repo) for files, c in CODE if repo.uses(files)]
    checks += [lambda c=c: tool("SHELL", c, repo) for c in ("jq", "curl")]
    if not repo.uses(["*.py"]):
        checks.append(lambda: tool("SHELL", "python3", repo))  # scripts inside the skills use it
    checks += [lambda t=t: logins(repo, t) for t in ("code_host", "ci", "cloud", "runs_on", "secrets", "logins")]
    checks += [lambda f=f: f(repo) for f in (packages, ripgrep, brew, checkout, github, identity, aws, onepassword, secret_files, claude, mcp, playwright)]
    checks.insert(0, lambda: tool("CODE", "git", repo))
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        found = [i for future in [pool.submit(check) for check in checks] for i in future.result()]
    known = {i["name"].split()[0] for i in found} | {name for _, name, _, _ in TOOLS}
    return found + [i for name in repo.wants.get("need", []) if name not in known for i in named(name)]


def added(line):
    """A result the session found out itself: panel|name|state|text|fix"""
    parts = [clean(p) for p in line.split("|")] + [""]
    panel = next((p for p in PANELS if parts[0] and p.startswith(parts[0].upper())), None)
    if len(parts) < 5 or not panel or parts[2] not in STATES:
        raise argparse.ArgumentTypeError("use 'panel|name|state|text|fix' with a panel from %s and a state from %s" % (", ".join(PANELS), ", ".join(STATES)))
    return item(panel, *parts[1:5])


def clean(text):
    return "".join(c for c in re.sub(r"\x1b\[[\d;]*[A-Za-z]", "", str(text)) if c.isprintable()).strip()


def settle(found, repo):
    """Drop what the project skips, and judge the browsers together: agents need one of them."""
    found = [i for i in found if i["name"] not in repo.wants.get("skip", [])]
    if "claude-in-chrome" in repo.wants.get("browser", []) and not any(i["name"] == "claude-in-chrome" for i in found):
        found.append(item("BROWSER", "claude-in-chrome", "off", "run /pre-flight to see"))
    drivers = [i for i in found if i["panel"] == "BROWSER" and i["name"] != "test browsers"]
    if drivers and not any(i["state"] == "ok" or i["text"] == "not checked" for i in drivers):
        found.append(item("BROWSER", "any browser", "warn", "none connected", next((i["fix"] for i in drivers if i["fix"]), ""), "/gh-issue-use-browser needs one"))
    return found


def fixes(found):
    """(state, command, reason) once per fix, the installs in one line, the worst first."""
    rows, installs = [], {}
    for i in sorted(found, key=lambda i: STATES[::-1].index(i["state"]) if i["state"] != "off" else 9):
        if i["state"] not in ("warn", "bad") or not i["fix"]:
            continue
        if i["fix"].startswith("install:"):
            program = i["fix"][8:]
            name = BREW.get(program, program) if shutil.which("brew") else program
            cask = name.startswith("--cask ")
            installs.setdefault((i["state"], cask), []).append(name.replace("--cask ", ""))
        elif i["fix"] not in [row[1] for row in rows]:
            rows.append((i["state"], i["fix"], i["why"] or ("" if i["name"] in i["fix"] else "%s: %s" % (i["name"], i["text"]))))
    for (state, cask), names in installs.items():
        names = " ".join(dict.fromkeys(names))
        command = "brew install %s%s" % ("--cask " if cask else "", names) if shutil.which("brew") else "install " + names
        rows.append((state, command, ""))
    return sorted(rows, key=lambda row: row[0] == "warn")


def score(found):
    counted = [i["state"] for i in found if i["state"] != "off"]
    return int(100 * sum({"ok": 1, "warn": 0.5, "bad": 0}[s] for s in counted) / len(counted)) if counted else 100


def grouped(found):
    for panel in PANELS:
        rows = [i for i in found if i["panel"] == panel]
        if rows:
            states = {i["state"] for i in rows}
            yield panel, next((s for s in ("bad", "warn", "ok") if s in states), "off"), rows


# --- Drawing ----------------------------------------------------------------------------------------------------------

ANSI = {"ok": "\x1b[32m", "warn": "\x1b[33m", "bad": "\x1b[31m", "off": "\x1b[90m", "bold": "\x1b[1m", "name": "\x1b[36m", "end": "\x1b[0m"}
LIGHT = {"ok": "🟢", "warn": "🟡", "bad": "🔴", "off": "⚪"}
WORD = {"bad": "FIX ", "warn": "SOON"}


def wide(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in re.sub(r"\x1b\[[\d;]*m", "", text))


def fit(text, size):
    if wide(text) > size:
        while wide(text) > size - 1:
            text = text[:-1]
        text += "…"
    return text + " " * (size - wide(text))


def cockpit(found, name, took, color, columns=2, size=42):
    paint = (lambda style, text: ANSI[style] + text + ANSI["end"]) if color else (lambda style, text: text)
    light = (lambda state: paint(state, "○" if state == "off" else "●")) if color else LIGHT.get
    percent = score(found)
    full = percent * 25 // 100
    out = ["", "%s  %s   %s%s %s   %s" % (paint("bold", "✈  PRE-FLIGHT"), paint("name", name), paint("bad" if percent < 50 else "ok", "█" * full),
                                             paint("off", "░" * (25 - full)), paint("bold", "%d%% ready" % percent), paint("off", "%.1f s" % took)), ""]
    stacks = [[] for _ in range(columns)]
    for panel, state, rows in grouped(found):
        label = max(wide(i["name"]) for i in rows)
        label = min(label, 16)
        title = "" if color else light(state) + " "
        box = [paint(state, "╭─ ") + title + paint("bold", panel) + paint(state, " " + "─" * (size - 5 - wide(title + panel)) + "╮")]
        for i in rows:
            room = size - 5 - wide(light(i["state"])) - label
            text = fit(i["name"], label) + " " + fit(i["text"], room)
            box.append(paint(state, "│ ") + light(i["state"]) + " " + (paint("off", text) if i["state"] == "off" else text) + paint(state, "│"))
        box.append(paint(state, "╰" + "─" * (size - 2) + "╯"))
        min(stacks, key=len).extend(box)
    for row in range(max(map(len, stacks))):
        out.append("  ".join(s[row] if row < len(s) else " " * size for s in stacks).rstrip())
    out.append("")
    todo = fixes(found)
    out += ["%s %s  %s%s" % (light(state), paint("bold", WORD[state]), command, "   " + paint("off", "(%s)" % why) if why else "") for state, command, why in todo]
    return "\n".join(out if todo else out + ["%s Cleared for takeoff." % light("ok")])


def table(found, name, took):
    """Markdown, for Claude Desktop and other places that draw it."""
    safe = lambda text: text.replace("|", "\\|")
    percent = score(found)
    full = percent * 25 // 100
    out = ["### ✈ Pre-flight: %s" % name, "", "`%s` **%d%% ready** in %.1f s" % ("█" * full + "░" * (25 - full), percent, took), "", "| | Panel | Checks |", "|---|---|---|"]
    for panel, state, rows in grouped(found):
        cells = [("%s " % LIGHT[i["state"]] if i["state"] != state or state != "ok" else "") + safe("%s %s" % (i["name"], i["text"])) for i in rows]
        out.append("| %s | **%s** | %s |" % (LIGHT[state], panel, " · ".join(cells)))
    todo = fixes(found)
    for state, heading in (("bad", "Fix first"), ("warn", "Fix soon")):
        lines = ["- `%s`%s" % (command, ": " + why if why else "") for s, command, why in todo if s == state]
        out += ["", "**%s**" % heading, ""] + lines if lines else []
    return "\n".join(out if todo else out + ["", "Cleared for takeoff."])


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("--style", choices=["color", "panels", "table"], default="color" if sys.stdout.isatty() else "panels")
    ask.add_argument("--add", action="append", type=added, default=[], metavar="'panel|name|state|text|fix'")
    ask.add_argument("--found", action="store_true")
    options = ask.parse_args()
    began, start = time.time(), os.getcwd()
    own_programs(next((f for f in above(start) if os.path.exists(os.path.join(f, ".git"))), start))
    repo = Repo(start)
    own_programs(repo.root, repo.main)
    with tempfile.TemporaryDirectory(prefix=".pre-flight-", dir=private()) as folder:
        try:
            outside(repo, os.path.realpath(folder))
            show(options, repo, began)
        finally:
            os.chdir(start)


def above(folder):
    while folder != os.path.dirname(folder):
        yield folder
        folder = os.path.dirname(folder)


def show(options, repo, began):
    if options.found:
        return print(json.dumps({topic: repo.found(topic) for topic in TOPICS}, indent=1))
    found = settle(survey(repo) + options.add, repo)
    name, took = os.path.basename(repo.main), time.time() - began
    if options.style == "table":
        print(table(found, name, took))
    else:
        narrow = options.style == "color" and shutil.get_terminal_size().columns < 86
        print(cockpit(found, name, took, options.style == "color", 1 if narrow else 2))


if __name__ == "__main__":
    main()
