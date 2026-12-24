# /project-init — tell the agents which tools this project uses

Arguments: the text you type after the command

Follow the **project-init** skill. No arguments: ask about every topic that has no answer yet, and offer to change the others. A topic (`code_host`, `issues`, `ci`, `cloud`, `runs_on`, `secrets`, `logins`, `browser`) or a sentence such as "we moved to CircleCI": ask about, or save, only that.

Look at the repo before you ask, and never save a guess that the user didn't confirm.
