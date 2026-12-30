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

## Writes

Changing state, editing or commenting changes Linear: only on the person's go, each time. Log it.

Three writes need no extra go, because the person already asked for them: moving a not-started
issue to the in-progress status at `/sprint:start`; posting the item's requirements at start when
they aren't all in the description (the description if editable, otherwise a comment headed
"Requirements"); and a comment headed "Requirement changed:" or "Requirement added:" once the person
decided a change ([checklist.md](../checklist.md)). Log each.
