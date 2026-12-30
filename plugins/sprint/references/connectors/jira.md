# Jira connector

Items are **tickets**; sprints are **sprints**. Read through the session's **Atlassian** connector
(claude.ai Atlassian MCP). Settings: `site` (e.g. `acme.atlassian.net`), `project` (key), `board` (id).

## Is it connected?

Look for Atlassian tools in the session (names containing `Atlassian` with `getJiraIssue` or
`searchJiraIssuesUsingJql`). Then make one read-only call: `atlassianUserInfo`.

- Tools present and the call works: connected. Note the account email for the report.
- Only an `authenticate` tool for Atlassian: not connected. Call it; it returns a sign-in link. Give
  the person the link, wait for them to finish in the browser, then call `complete_authentication`
  if offered, and retry `atlassianUserInfo`.
- No Atlassian tools at all: the connector isn't enabled for this session. Tell the person to add
  the Atlassian connector at claude.ai → Settings → Connectors (or `/mcp` in Claude Code), then
  restart the session. Stop.
- `getAccessibleAtlassianResources` lists the sites; use it to offer the `site` choices.

## Settings choices

- `project`: from the person's recent tickets (`searchJiraIssuesUsingJql` with
  `assignee = currentUser() ORDER BY updated DESC`), offer the project keys found.
- `board`: `discover` "list boards for a project" → run with `executeRead`; offer the boards.

## Reads

| Need | Call |
|---|---|
| Active sprint (name, start, end, goal) | the `Sprint` custom field of any ticket in it (`view: full`, fields incl. the Sprint field: entry with `state: active` and `boardId` = board), or `discover` "active sprint of a board" → `executeRead` |
| My tickets in it | `searchJiraIssuesUsingJql`: `project = <project> AND sprint in openSprints() AND (<filter>) ORDER BY rank`, `<filter>` = the `filter` setting or `assignee = currentUser()`; fields `summary, status, issuetype, priority, assignee` |
| Tickets already in the folder | `searchJiraIssuesUsingJql`: `key in (<ids>)`, the same fields plus the Sprint field: they stay tracked even when not assigned in Jira. `--mine`: the assignee's `accountId` is the connected user's (`atlassianUserInfo`). `--in-sprint`: the Sprint field has an entry with `state: active` for the board |
| Who changed it | `getJiraIssue` with `expand: changelog`: the newest history entry whose item `field` is `assignee` (or `Sprint`) gives `author.displayName` and `created` |
| One ticket | `getJiraIssue` with the key; `listJiraIssueComments` for the thread |

Map to `SPRINT add` / `update`: `--title` summary, `--assignee` the assignee's display name (empty when unassigned), `--type` issue type, `--priority` priority (skip "None" and "Blank"),
`--tool-status` status name, `--summary` 3–6 lines written from the description and comments (no
personal data). The link is built from `site`.

Sprint names can carry the dates (`Sprint 42 (12/1/2026 - 12/15/2026)`): use the part before ` (` as
`--name`, and the start and end dates (local date) for `--start`/`--end`.

Tickets are often handed out in a meeting or chat and left unassigned in Jira, so the "my tickets"
query can miss them. When the person names tickets as theirs, `/sprint:start` adds them; offer to
assign them in Jira (a write, on their go) or to set a `filter`.

## Not-started list

`searchJiraIssuesUsingJql`: `project = <project> AND sprint in openSprints() AND statusCategory =
"To Do" AND (<filter>) ORDER BY Rank ASC`, `<filter>` = the `filter` setting or `assignee =
currentUser()`; fields `summary, issuetype, priority, status` plus the points estimate field when
points are on. Priority: `priority.name` (empty when unset or "None").

## In-progress status

- **Has it started?** The ticket's `status.statusCategory.key`: `new` → not started, whatever the
  status is named (Draft, Backlog, To Do…): move it; `indeterminate` → leave it; `done` → a red flag
  (ask whether to start it anyway).
- **Whose is it?** `assignee.accountId` other than the connected user's (`atlassianUserInfo`) → a
  red flag (ask); unassigned → fine.
- **Which status:** `getTransitionsForJiraIssue` on the ticket; the candidates are the transitions
  whose target status has category `indeterminate`. Prefer the one the board puts first; several
  that could fit (e.g. "In Progress" and "In Review") → ask once, save with `statuses --in-progress`.
- **Move:** `transitionJiraIssue` with the transition whose target status name is the saved one.
  Not offered from the current status → say so and leave it (some workflows need a step between).

## On-stage status

- **Which status:** from `getTransitionsForJiraIssue`, the target statuses that mean "on staging /
  ready for QA" (names vary: "On Stage", "Ready for QA", "In QA", "Staging"…). One → confirm it once;
  several → ask once; save with `statuses --on-stage`. Never guessed.
- **Move:** `transitionJiraIssue` to it. **Comment:** `addCommentToJiraIssue` mentioning the reporter
  (`fields.reporter.accountId`): in wiki markup `[~accountid:<id>] this is on stage and ready for QA.`
  (an ADF `mention` node when the tool takes ADF).

## Story points

- **Read:** `getJiraIssue` with the field ids in `points.estimate_field` / `actual_field` (custom
  fields, e.g. `customfield_10016`).
- **Find the fields** (at `/sprint:connect`): the ticket's edit metadata
  (`getJiraIssueTypeMetaWithFields`, or `getJiraIssue` with `expand: editmeta`) lists the fields
  with their names; pick the ones named like "Story Points" / "Story point estimate" and "Actual
  Points". Ask when several fit.
- **Write:** `editJiraIssue` with `fields: {"<field id>": <number>}`.

## Writes

Moving a status, editing, assigning or commenting changes Jira: only on the person's go for that
exact action, each time. Log it afterwards.

Four writes need no extra go, because the person already asked for them: moving a not-started
ticket to the in-progress status at `/sprint:start`; moving it to the on-stage status once the
staging tests passed (checklist 5.1003); posting the item's requirements at start when
they aren't all in the description (the description if editable, otherwise a comment headed
"Requirements"); and a comment headed "Requirement changed:" or "Requirement added:" once the person
decided a change ([checklist.md](../checklist.md)). Log each.

The on-stage comment to the reporter (5.1003) is the exception: show the exact draft and post it
only after the person approves it.
