# Linear connector

Items are **issues**; sprints are **cycles**. Read through the session's **Linear** connector
(claude.ai Linear MCP). Settings: `workspace` (url key, as in `linear.app/<workspace>`), `team` (key).

## Is it connected?

Look for Linear tools in the session (names containing `Linear`, e.g. `get_issue`, `list_issues`).

- Tools present: make one read-only call (the current user, or `list_teams`). Works → connected.
- Only an `authenticate` tool for Linear: not connected. Call it; give the person the sign-in link,
  wait for them to finish, call `complete_authentication` if offered, then retry.
- No Linear tools at all: tell the person to add the Linear connector at claude.ai → Settings →
  Connectors (or `/mcp` in Claude Code), then restart the session. Stop.

## Settings choices

- `team`: from `list_teams`.
- `workspace`: from any issue's url (`https://linear.app/<workspace>/issue/...`).

## Reads

| Need | Call |
|---|---|
| Current cycle (name/number, start, end) | the team's active cycle (`list_cycles` for the team, the one whose dates contain today) |
| My issues in it | `list_issues` for the team, assignee me, cycle = current |
| Issues already in the folder | `get_issue` for each id: its assignee (`--mine`: the current user's id) and cycle (`--in-sprint`: the current cycle) |
| Who changed it | the issue's history: the newest assignee (or cycle) change gives the actor and the time |
| One issue | `get_issue` with the identifier; its comments |

Map to `SPRINT add` / `update`: `--title` title, `--assignee` the assignee's name (empty when unassigned), `--type` first label or "Issue", `--priority` priority name,
`--tool-status` workflow state name, `--summary` 3–6 lines from the description and comments.

## Not-started list

`list_issues` for the team, assignee me (or the `filter` setting), cycle = current, state type
`triage`, `backlog` or `unstarted`, in the team's manual order. Priority: Urgent, High, Medium, Low;
"No priority" → empty. Points: the issue's `estimate` when points are on.

## In-progress status

- **Has it started?** The issue's workflow state `type`: `triage`, `backlog` or `unstarted` → not
  started, whatever the state is named: move it; `started` → leave it; `completed` or `canceled` →
  a red flag (ask whether to start it anyway).
- **Whose is it?** An assignee other than the current user (`get_user` "me") → a red flag (ask);
  unassigned → fine.
- **Which status:** the team's workflow states (`list_issue_statuses` for the team) of type
  `started`; the lowest `position` is usually the first one. Several (e.g. "In Progress" and "In
  Review") → ask once, save with `statuses --in-progress`.
- **Move:** `update_issue` with the state of the saved name.

## On-stage status

- **Which status:** the team's workflow states (`list_issue_statuses`) that mean "on staging / ready
  for QA" (names vary: "On Stage", "Ready for QA", "In QA"…), usually of type `started`. One → confirm
  it once; several → ask once; save with `statuses --on-stage`. Never guessed.
- **Move:** `update_issue` with that state. **Comment:** `create_comment` mentioning the creator
  (the issue's `creator`): Linear turns a link to the user's profile
  (`https://linear.app/<workspace>/profiles/<username>`) or `@<username>` into a mention:
  "@<username> this is on stage and ready for QA."

## Story points

- **Read / write:** the issue's `estimate` (`get_issue`; `update_issue` with `estimate`). Linear has
  one estimate field: use one-field mode (`actual_field` empty; `overwrite_estimate` decides
  whether the final value replaces it).
- **Scale:** the team's estimate type (Fibonacci, linear, t-shirt…) decides the allowed values; set
  `points.scale` to match (t-shirt sizes map to Linear's numeric values).

## Writes

Changing state, editing or commenting changes Linear: only on the person's go, each time. Log it.

Four writes need no extra go, because the person already asked for them: moving a not-started
issue to the in-progress status at `/sprint:start`; moving it to the on-stage status once the
staging tests passed (checklist 5.1003); posting the item's requirements at start when
they aren't all in the description (the description if editable, otherwise a comment headed
"Requirements"); and a comment headed "Requirement changed:" or "Requirement added:" once the person
decided a change ([checklist.md](../checklist.md)). Log each.

The on-stage comment to the reporter (5.1003) is the exception: show the exact draft and post it
only after the person approves it.
