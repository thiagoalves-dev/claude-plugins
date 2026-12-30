---
description: Set up where this project's sprint work comes from (Jira now; Linear and others later) — pick the tool, check that its connector is connected in this session and help connect it if not, choose the settings (site, project, board / workspace, team), run a test read and create the current sprint folder. Use when the person runs /sprint:connect, asks to "connect my sprint to Jira", "switch the sprint to Linear", or another sprint command says the project has no .sprint.json.
argument-hint: "[jira | linear]"
allowed-tools: Bash Read Write Edit AskUserQuestion
---

# sprint:connect — the tool the sprint comes from

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>` (the session's
primary working directory unless the person named another project).

Each tool names things its own way: Jira has **tickets** in **sprints**, Linear has **issues** in
**cycles**. Use the connected tool's words in everything you say (`SPRINT connectors` lists them).

## No argument — status

`SPRINT connectors` (table) and, if the project is set up, `SPRINT config`: say which tool is
configured, with which settings, and whether its session connector answers (check as in
`references/connectors/<name>.md`, one read-only call). Stop with one line on what can be connected.

## `connect <name>`

1. `SPRINT connectors --json` → the row for `<name>` (settings, required, session connector). Not
   in the list → say which tools are supported; a new one is added to the plugin
   (`docs/development.md`), never improvised. Stop.
2. **Connector:** follow "Is it connected?" in
   [`references/connectors/<name>.md`](../../references/connectors/). If it isn't, walk the person
   through connecting it (sign-in link, or adding the connector), wait, and check again. Never
   handle their password or 2FA.
3. **Settings:** read the choices from the tool (connector file, "Settings choices") and ask for
   every required setting in one AskUserQuestion call. Also confirm the defaults that fit the
   person's machine: `repos` (where work repos are cloned), `worktree` (path template, `{repo}`,
   `{id}`, `{slug}`) and `branch` (template; a repo's own conventions win when it has them). Use the
   project's own docs (its CLAUDE.md, README) before asking.
   Also check the GitHub CLI: `gh auth status`. Missing or signed out → help install it and
   `gh auth login` (the person runs it); every phase's PR is opened with it. Ask for the PR settings
   too (defaults: stacked PRs, about 400 lines and 15 files per PR; the project's or company's own
   rules win) and save them with `SPRINT pr-config --stack yes|no --max-lines N --max-files N`.
   Then the in-progress status: find it as "In-progress status" in the connector file says (the
   team's names differ: "In Progress", "In Development", "Doing"…); one candidate → confirm it,
   several → ask which one; save with `SPRINT statuses --in-progress "<name>"`. The same for the
   on-stage / ready-for-QA status ("On-stage status" in the connector file):
   `SPRINT statuses --on-stage "<name>"`; none in the workflow → leave it unset.
   Then the reviews: the `/code-review` level (default high) and the company rule files every review
   checks against (PR policy, platform rules, the security-sensitive definition…), found in the
   project's own docs: `SPRINT review-config --level <level> --add-rule <path>` for each, on the go.
   Then story points (optional): does the team point its items? No → leave `points` out. Yes →
   find the tool's field(s) ("Story points" in the connector file), ask for the scale, what each
   value means, the guidance (how to count AI help…) and the split threshold, read from the
   project's own docs first, and save with `SPRINT points-config --enable --estimate-field …
   [--actual-field …] --scale … --meaning N=… --split-from N --guidance "…"`.
   ([config.md](../../references/config.md) lists every setting.)
   Then the local environments: for each work repo whose docs describe a setup (containers, a
   database, installs, a dev server), propose its `setup` and `teardown` commands (placeholders
   `{id}`, `{repo}`, `{worktree}`, `{branch}`, `{base}`) and, on the go, write them under
   `environments.<repo>` in `.sprint.json`. They can be added later the same way.
4. `SPRINT init <name> --set key=value … [--dir …] [--repos …] [--worktree …] [--branch …]`.
   Re-running it switches tools or changes settings; existing item files are kept.
5. **Test read and seed:** run [sync](../../references/sync.md). It creates the current sprint
   folder and one file per item assigned to the person.
6. **Index:** the sprints folder's `INDEX.md` lists every item ever worked on, newest first. If the
   project's main instructions file (CLAUDE.md or AGENTS.md) has no pointer to it, offer to add
   one line there (e.g. "Every sprint item ever: `sprints/INDEX.md`"); add it only on the go.
7. Follow the project's git rules for `.sprint.json` and the sprint folder.

Close with one line: tool, account, sprint name and how many items were found, then
`➡️ /sprint:status`.
