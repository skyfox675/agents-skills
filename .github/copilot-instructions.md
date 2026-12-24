# GitHub Copilot instructions

This repository's working instructions are maintained tool-neutrally in [`AGENTS.md`](../AGENTS.md) (Claude Code's copy is [`CLAUDE.md`](../CLAUDE.md)). Read `AGENTS.md` first — it is the source of truth. The essentials:

- **Public, shareable collection of AI toolchains** (Skills + Agents) consumed across Claude Code, Copilot, and Cursor. Content/config repo — no build; validate artifacts by structure, and run `make test` for the format of skills and agents and for scripts that ship inside skills. Requirement specs follow the `writing-specs` skill.
- **No personal or prior-project data.** No employer names, internal URLs, ticket IDs, secrets, or private paths. Keep learnings generic and reusable.
- **A skill/agent `name` is a public API** — keep it stable; renaming breaks consumers. Pointer skills (thin `SKILL.md` → upstream) keep the local name even when the upstream target moves.
- **Models lean Anthropic** (Sonnet default; Haiku or the cheapest native model for mechanical work; Opus only when the operator asks). Substitute other providers only when context window and reasoning effort match; note the substitution.
