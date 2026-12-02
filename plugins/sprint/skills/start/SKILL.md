---
description: Start (or pick back up) one sprint item by its id — fetch it from the connected tool (Jira ticket, Linear issue…), create or update its file, read the target repo's conventions, propose the worktree and branch and create them on the person's go, then log. Use when the person runs /sprint:start <ID>, says "let's start PROJ-123", "pick up ENG-9", or "work on <ID>".
argument-hint: "<ID>"
allowed-tools: Bash Read Write Edit Grep Glob AskUserQuestion
---

# sprint:start — one item, from the tool to a worktree

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json`
→ suggest `/sprint:connect`. Stop. No `<ID>` → ask for it (only the id is needed).

1. **Fetch** the item from the configured tool ("One item" in
   `references/connectors/<connector>.md`): title, type, priority, status, description, comments,
   links (related PRs, other items). Not found → say so in the tool's words ("no Jira ticket
   PROJ-9"). Stop.
2. **File:** `SPRINT show <ID>`.
   - none → `SPRINT add <ID> …` with the mapping from the connector file;
   - in an earlier sprint → `SPRINT carry <ID>`;
   - exists → it's a resume: update `Tool status` and go to `/sprint:status <ID>` behaviour.
   Write `## Summary` from the description and comments (no personal data). If the item is in a
   pre-start state (e.g. Draft), say so and ask whether it can start before going further.
3. **Repo:** decide the work repo from the item (component, labels, links, description); ask if it
   isn't clear. It lives under `repos` (`SPRINT config`); not cloned → propose cloning it there.
   Read the repo's CLAUDE.md / AGENTS.md and every file they reference, plus its contributing docs,
   for branch naming, base branch, worktree and local setup rules. Nothing written → read recent
   history (`git branch -r --sort=-committerdate`, merged PRs' head and base branches) and use the
   dominant pattern, saying it came from history.
4. **Plan the worktree:** `SPRINT worktree <ID> --repo <repo> --slug <short-slug>` gives the
   configured path and branch; the repo's own rules override the branch template. Show path,
   branch and base (`origin/<base>`), and ask for the go. Nothing is created without it.
5. **On the go:** `git -C <repo> fetch origin`, then
   `git -C <repo> worktree add <path> -b <branch> origin/<base>` (the parent folder is created if
   needed). Existing branch → check it out instead of `-b`. Then
   `SPRINT set <ID> --field "Repo=<repo>" --field "Worktree=<path>" --field "Branch=<branch>"`.
6. **Log:** `SPRINT log <ID> "Started: …" --status "In progress" --stopped "…" --next "…"`
   ([logging.md](../../references/logging.md)), and save as the project's rules say.

Moving the item's status in the tool (e.g. to In Progress) is a write: offer it, never do it
without the go. Close with the item, the worktree and `➡️` the first step of the work.
