---
description: The person approves the plan of the sprint item this session works on — ticks 2.1000, creates the phases, then creates one worktree per repo in the plan (on the person's go) and sets up each repo's local environment. Run only by the person, never by the agent.
argument-hint: "[<ID>] [note]"
disable-model-invocation: true
allowed-tools: Bash Read Write Edit Grep Glob AskUserQuestion
---

# sprint:approve — the plan is approved; build can start

The person typed this command: that is the approval. `SPRINT = python3
"${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json` → suggest
`/sprint:connect`. Stop.

1. **Which item:** an `<ID>` argument wins; otherwise `SPRINT which --session ${CLAUDE_SESSION_ID}`.
   None → ask. `SPRINT show <ID>`: no `## Plan` → say there's nothing to approve yet. Stop.
2. **Story points first** (only when the item has an open 2.1000.1): suggest the value again with
   its one-line reason and ask: accept, change or skip. Their answer → `SPRINT points <ID> estimate
   <value>|skip --reason "<why>"`, write the returned `write` field to the tool. The approval is
   refused while it's open.
   **Approve:** `SPRINT approve <ID> [--note "<anything the person added>"]`. This ticks 2.1000 and
   records the decision.
3. **Phases:** for each phase of `## Plan`, in order:
   `SPRINT check phase <ID> "<title>" --repo <repo>`.
4. **Repos:** for each repo the phases name: `SPRINT repo add <ID> --repo <repo> --base <base>
   [--slug <slug>]` (the repo's own naming rules win: pass `--branch`/`--worktree`). Show one table
   (repo, worktree, branch, base) and ask for the go in one question. Nothing is created without it.
5. **On the go**, per repo: `git -C <repo path> fetch origin`, then
   `git -C <repo path> worktree add <worktree> -b <branch> origin/<base>` (existing branch → check it
   out instead of `-b`). Then `SPRINT env <ID> setup --repo <repo>` and run its commands in order
   (none configured → the repo's own setup docs). Add a sub-entry per repo under 2.1001
   (`SPRINT check add <ID> 2.1001 "<repo>: worktree created, environment up"`) and tick it when the
   environment answers; tick 2.1001 when every repo is done. A failure → a ⚠️ sub-entry, stop there.
6. **Log** (`SPRINT log <ID> "Plan approved; …" --stopped "…" --next "Phase 1: …"`) and save as the
   project's rules say.

Close with the repos table, the checklist counts and `➡️` Phase 1's first step.
Rules for phases, freshness and cleanup: [checklist.md](../../references/checklist.md).
