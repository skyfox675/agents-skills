# Stalled-agent recovery

Part of the `dispatching-subagents` skill. Placeholders such as `<integration-branch>` are defined in its SKILL.md.

Sub-agents stall: runtime watchdogs kill them after a no-progress timeout (e.g. ~600s, often a transient infrastructure blip) and report `status: failed`. A failed status does not mean lost work — the agent's worktree retains all local changes. Treating a stall as a total loss wastes a full implementation cycle, so always audit before re-dispatching.

## Audit the worktree

```bash
git -C <worktree-dir>/<name> log --oneline origin/<integration-branch>..HEAD
git -C <worktree-dir>/<name> status --short
```

## Decide

| Worktree state | Action |
| --- | --- |
| Local commits, clean tree | Orchestrator finishes the job itself: rebase, `<lockfile-install-cmd>`, plain push, `gh pr create` + auto-merge per section 4(g) of SKILL.md |
| Uncommitted changes | Stage code only (exclude `<derived-files>`), commit, then as above |
| No commits, no changes, or worktree gone | Re-dispatch fresh on a `-v2` branch (below) |

Before any salvage push: fetch + rebase onto the integration branch + `<lockfile-install-cmd>`, then plain push — the same hygiene the agent would have owed. If multiple agents stalled at once, parallelize the installs and pushes, but only after per-branch confirmation that each working tree actually has the code intact; batch-pushing unverified worktrees ships partial work.

## `-v2` re-dispatch for irretrievable attempts

When the first attempt left nothing salvageable:

```bash
git -C <repo-root> worktree add <worktree-dir>/<name>-v2 \
  -b <branch>-v2 origin/<integration-branch>
```

Include in the new brief: "A prior agent on this issue stalled before pushing and its worktree was cleaned up. Start fresh." The `-v2` suffix avoids collisions with remote ghosts of the dead branch; the note prevents the new agent from being confused by residue. Do not redo the implementation yourself in this case — dispatch a fresh agent so the audit trail stays clean.
