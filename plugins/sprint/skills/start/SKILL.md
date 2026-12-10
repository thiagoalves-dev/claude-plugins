---
description: Start (or pick back up) one sprint item by its id — fetch it from the connected tool (Jira ticket, Linear issue…), create its file with the default checklist, write down its requirements (in the file and the tool) and the repo's standards, propose the worktree and branch and create them on the person's go, then log. Use when the person runs /sprint:start <ID>, says "let's start PROJ-123", "pick up ENG-9", or "work on <ID>".
argument-hint: "<ID>"
allowed-tools: Bash Read Write Edit Grep Glob AskUserQuestion
---

# sprint:start — one item, from the tool to a worktree

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json`
→ suggest `/sprint:connect`. Stop. No `<ID>` → ask for it (only the id is needed).

The checklist entries 1.1–1.3 are this skill's job: do them, tick them, and never hand them to the
person unless something can't be found. Rules: [checklist.md](../../references/checklist.md).

1. **Fetch** the item from the configured tool ("One item" in
   `references/connectors/<connector>.md`): title, type, priority, status, description, comments,
   attachments, links (related PRs, other items, documents). Not found → say so in the tool's words
   ("no Jira ticket PROJ-9"). Stop.
2. **File:** `SPRINT show <ID>`.
   - none → `SPRINT add <ID> …` with the mapping from the connector file (this creates the
     default checklist);
   - in an earlier sprint → `SPRINT carry <ID>`;
   - exists → it's a resume: update `Tool status` and go to `/sprint:status <ID>` behaviour.
   Then `SPRINT bind <ID> --session ${CLAUDE_SESSION_ID}`: the `sprint` hook now keeps this item's
   requirements and standards in the context of every prompt.
   Write `## Summary` from the description and comments (no personal data). If the item is in a
   pre-start state (e.g. Draft), say so and ask whether it can start before going further.
   **1.1** Read every attachment, linked document and artifact the tool or the person gives. One
   that can't be opened → `SPRINT check add <ID> 1.1 "<what's missing>: where is it?" --flag`.
   Tick 1.1 when everything readable is read.
   **1.2** Write `## Requirements`: a numbered list of everything that defines the item (description,
   acceptance criteria, attachments, linked docs, what the person said). Anything not already in the
   tool's description goes to the tool now: into the description if it can be edited, otherwise a
   comment headed "Requirements" (no extra go needed for this). Tick 1.2.
3. **Repo:** decide the work repo from the item (component, labels, links, description); ask if it
   isn't clear. It lives under `repos` (`SPRINT config`); not cloned → propose cloning it there.
   Read the repo's CLAUDE.md / AGENTS.md and every file they reference, plus its contributing docs,
   for branch naming, base branch, worktree and local setup rules. Nothing written → read recent
   history (`git branch -r --sort=-committerdate`, merged PRs' head and base branches) and use the
   dominant pattern, saying it came from history.
   **1.3** Write `## Standards`: the short rules from the PR policy (template, labels, required
   checks, review), the company policies and the code standards found there, one line each with
   its source file. One that can't be found → a flagged sub-entry of 1.3 asking where it is. Tick
   1.3.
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
without the go. Close with the item, the worktree, the checklist counts and `➡️` the first open
entry (a ⚠️ one first; otherwise the plan).

**The plan (2.1000)**, when the work starts: write `## Plan` as phases, each one thing that can be
reviewed and merged on its own, within the size limits (`SPRINT pr-config`); a small item is one
phase. Show it and wait for the person's approval; then `SPRINT check phase <ID> "<title>"` for each
phase, in order, and tick 2.1000. How each phase runs (branches, reviews, size, stacked PR):
[checklist.md](../../references/checklist.md#phases-one-stacked-pr-each).
