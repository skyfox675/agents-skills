---
description: Check this computer for everything the agents need in this repo (code tools, shell commands, GitHub, Jira, cloud and service logins, secrets tools, browser tools, Claude Code limits) and show a cockpit of lights with the exact fix for each gap. Only looks, changes nothing. Example — /pre-flight
argument-hint: [panel or tool to look at closely]
allowed-tools: Bash(python3 .claude/skills/pre-flight/scripts/preflight.py:*)
---

# /pre-flight — is this computer ready for the agents?

Arguments: `$ARGUMENTS`

Follow the **pre-flight** skill: check what only this session can see, run its script, and paste the result into your reply unchanged. If the arguments name a panel or a tool, show everything all the same, then say in one or two sentences what is wrong with that one and how to fix it.

Only look. Install nothing and log in nowhere unless the user asks for it.
