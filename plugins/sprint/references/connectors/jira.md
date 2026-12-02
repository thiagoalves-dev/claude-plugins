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
| My tickets in it | `searchJiraIssuesUsingJql`: `project = <project> AND sprint in openSprints() AND (<filter>) ORDER BY rank`, `<filter>` = the `filter` setting or `assignee = currentUser()`; fields `summary, status, issuetype, priority` |
| Tickets already in the folder | `searchJiraIssuesUsingJql`: `key in (<ids>)`, same fields: they stay tracked even when not assigned in Jira |
| One ticket | `getJiraIssue` with the key; `listJiraIssueComments` for the thread |

Map to `SPRINT add`: `--title` summary, `--type` issue type, `--priority` priority (skip "None" and "Blank"),
`--tool-status` status name, `--summary` 3–6 lines written from the description and comments (no
personal data). The link is built from `site`.

Sprint names can carry the dates (`Sprint 42 (12/1/2026 - 12/15/2026)`): use the part before ` (` as
`--name`, and the start and end dates (local date) for `--start`/`--end`.

Tickets are often handed out in a meeting or chat and left unassigned in Jira, so the "my tickets"
query can miss them. When the person names tickets as theirs, `/sprint:start` adds them; offer to
assign them in Jira (a write, on their go) or to set a `filter`.

## Writes

Moving a status, editing, assigning or commenting changes Jira: only on the person's go for that
exact action, each time. Log it afterwards.
