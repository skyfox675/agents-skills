---
description: Set up this project's tools for the agents. Asks where code, issues and CI/CD live, which cloud, how the app runs, where secrets are kept and which browser agents should drive, then saves the answers as the project's defaults and for /pre-flight. Run it again to change one. Example — /project-init, or /project-init browser
argument-hint: [topic to change, such as browser or ci]
agent: agent
---

# /project-init — tell the agents which tools this project uses

Arguments: `${input:args}`

Follow the **project-init** skill. No arguments: ask about every topic that has no answer yet, and offer to change the others. A topic (`code_host`, `issues`, `ci`, `cloud`, `runs_on`, `secrets`, `logins`, `browser`) or a sentence such as "we moved to CircleCI": ask about, or save, only that.

Look at the repo before you ask, and never save a guess that the user didn't confirm.
