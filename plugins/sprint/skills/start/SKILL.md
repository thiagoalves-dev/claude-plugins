---
description: Start (or pick back up) one sprint item by its id — fetch it from the connected tool (Jira ticket, Linear issue…), move it to the team's in-progress status if it isn't there yet, create its file with the default checklist, write down its requirements (in the file and the tool) and the repos' standards, write the plan in phases, then stop and ask the person to approve it with /sprint:approve. Use when the person runs /sprint:start <ID>, says "let's start PROJ-123", "pick up ENG-9", or "work on <ID>".
argument-hint: "<ID>"
allowed-tools: Bash Read Write Edit Grep Glob AskUserQuestion
---

# sprint:start — one item, from the tool to an approved-ready plan

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json`
→ suggest `/sprint:connect`. Stop. No `<ID>` → ask for it (only the id is needed). A bare number → a row of
the last `/sprint:list`: `SPRINT queue-row <N>` gives the id.

The checklist entries 1.1–1.3 are this skill's job: do them, tick them, and never hand them to the
person unless something can't be found. Rules: [checklist.md](../../references/checklist.md).

1. **Fetch** the item from the configured tool ("One item" in
   `references/connectors/<connector>.md`): title, type, priority, status, description, comments,
   attachments, links (related PRs, other items, documents). Not found → say so in the tool's words
   ("no Jira ticket PROJ-9"): probably a wrong id. Stop.
   **Only two red flags stop the start** (one question, then go on or stop as the person says):
   - **assigned to someone else** (not the connected account; unassigned is fine): "PROJ-9 is
     assigned to Sam: start it anyway?";
   - **already finished** (Jira status category `done`; Linear state type `completed` or
     `canceled`): "PROJ-9 is Done: start it anyway?".
   Nothing else is questioned: the person picked the id from the board. A status like Draft,
   Backlog, Triage or To Do is simply "not started", whatever the team calls it.
   **Move it to in progress — the first thing, no go needed.** If the item hasn't started in the
   tool (any to-do / draft / backlog / unstarted status), move it to the project's in-progress status:
   `SPRINT statuses` → `in_progress`. Not set → find it from the tool ("In-progress status" in the
   connector file): one candidate → use it and save it (`SPRINT statuses --in-progress "<name>"`);
   several → ask once which one this team uses, then save it. Teams name it differently ("In
   Progress", "In Development", "Doing", "Started"…): always the saved name, never a guess. Already
   started, in review or later → leave it. Say the move in one line and log it with step 6.
2. **File:** `SPRINT show <ID>`.
   - none → `SPRINT add <ID> …` with the mapping from the connector file (this creates the
     default checklist);
   - in an earlier sprint → `SPRINT carry <ID>`;
   - exists → it's a resume: update `Tool status` and go to `/sprint:status <ID>` behaviour.
   Then `SPRINT bind <ID> --session ${CLAUDE_SESSION_ID}`: the `sprint` hook now keeps this item's
   requirements and standards in the context of every prompt.
   Write `## Summary` from the description and comments (no personal data).
   **1.1** Read every attachment, linked document and artifact the tool or the person gives. One
   that can't be opened → `SPRINT check add <ID> 1.1 "<what's missing>: where is it?" --flag`.
   Tick 1.1 when everything readable is read.
   **1.2** Write `## Requirements`: a numbered list of everything that defines the item (description,
   acceptance criteria, attachments, linked docs, what the person said). Anything not already in the
   tool's description goes to the tool now: into the description if it can be edited, otherwise a
   comment headed "Requirements" (no extra go needed for this). Tick 1.2.
3. **Repos:** find every repo the item may touch from the item itself (component, labels, links,
   description) and the code; the tool's repo field is only a hint. Each lives under `repos`
   (`SPRINT config`); not cloned → propose cloning it there. For each, read its CLAUDE.md /
   AGENTS.md and every file they reference, plus its contributing docs, for branch naming, base
   branch, worktree and local setup rules. Nothing written → read recent history
   (`git branch -r --sort=-committerdate`, merged PRs' head and base branches) and use the dominant
   pattern, saying it came from history.
   **1.3** Write `## Standards`: the short rules from the PR policy (template, labels, required
   checks, review), the company policies and the code standards found there, one line each with
   its source file. One that can't be found → a flagged sub-entry of 1.3 asking where it is. Tick
   1.3.
4. **The plan (2.1000):** write `## Plan` as phases, each one thing that can be reviewed and merged
   on its own, within the size limits (`SPRINT pr-config`), and each naming its repo; a small item
   is one phase. End it with the repos, their base branch and the worktree/branch each will get
   (`SPRINT worktree <ID> --repo <repo> --slug <short-slug>`; the repo's own rules override the
   templates).
   **Story points** (only when `SPRINT points-config` shows `enabled`): read the item's current
   points from the tool, then suggest a value with a one-line reason from the plan and the project's
   strategy (scale, meanings, guidance; at or above `split_from` also propose splitting), even when
   a value is already set. Ask the person: accept, change or skip. Their answer →
   `SPRINT points <ID> estimate <value>|skip --reason "<why>"`, then write the returned `write`
   field to the tool. No answer yet → leave 2.1000.1 open; `/sprint:approve` asks again.
   Details: [config.md](../../references/config.md).
5. **Log:** `SPRINT log <ID> "Started: …" --status "In progress" --stopped "plan written, waiting
   for approval" --next "/sprint:approve"` ([logging.md](../../references/logging.md)), and save as
   the project's rules say.

**Stop here.** No worktree, branch, environment or code before the plan is approved, and only the
person approves it: show the plan and ask them to run **`/sprint:approve`** (the agent can't run
it). Changes they ask for go into the plan first, then ask again.

Other status moves in the tool are writes: offer them, never do them without the go. Close with the item, the checklist counts, the plan, and
`❓ Approve the plan with /sprint:approve?`
