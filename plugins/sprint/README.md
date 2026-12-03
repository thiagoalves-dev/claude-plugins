# sprint

Sprint work, one item at a time, documented as you go so you can stop anywhere (a restart, a new
session, another machine) and pick up exactly where you left off.

- The items come from your tool: **Jira** (tickets in sprints) or **Linear** (issues in cycles).
  Everything the plugin says uses that tool's words.
- Each item gets its own Markdown file with a field table, Summary, Plan, Decisions and a dated
  **Log**. The agent logs every prompt, step, piece of feedback and decision there.
- Sync keeps every tracked item's tool status and **assignee** current. When an item is unassigned
  from you, given to someone else or moved out of the sprint, it gets a ⚠️ flag naming who and when,
  and you're asked whether to pause or drop it.
- `STATUS.md` in the sprint folder is generated from the item files: what is in progress, where it
  stopped, the next step, the agreed order, open questions and the history of finished items.

## Commands

| Command | What it does |
|---|---|
| `/sprint:connect [jira\|linear]` | Picks the tool, checks its session connector and helps connect it, asks for the settings, runs a test read and creates the current sprint folder |
| `/sprint:status [ID]` | Syncs with the tool and shows this session's item: where it stopped and the next step. Say "let's continue my sprint" after a restart |
| `/sprint:sessions` | Every item in progress across all sessions, linked to the tool, with a short status each |
| `/sprint:start <ID>` | Fetches the item by id from the tool, creates its file, reads the repo's conventions, and creates the worktree and branch on your go |

## Setup

```
/plugin install sprint@thiago
/sprint:connect jira
```

`/sprint:connect` writes `.sprint.json` at the project root (the project that holds the logs, not
the work repo):

```json
{
  "connector": "jira",
  "settings": {"site": "acme.atlassian.net", "project": "PROJ", "board": "12"},
  "dir": "sprints",
  "repos": "~/Coding",
  "worktree": "~/Coding/worktrees/{repo}-{id}",
  "branch": "{id}/{slug}"
}
```

Jira and Linear are read through the session's claude.ai connectors (Atlassian, Linear): no tokens
to manage. Nothing is written to the tool, the work repo or GitHub without your go.

## Layout

```
sprints/
  2026-12-01/          one folder per sprint, named by its start date
    sprint.json        name, dates, goal, agreed order, open questions
    STATUS.md          generated resume point; never edit by hand
    PROJ-123.md        one file per item
```

Unfinished items move to the next sprint's folder with their whole history (`carry`).
