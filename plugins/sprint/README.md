# sprint

Sprint work, one item at a time, documented as you go so you can stop anywhere (a restart, a new
session, another machine) and pick up exactly where you left off.

- The items come from your tool: **Jira** (tickets in sprints) or **Linear** (issues in cycles).
  Everything the plugin says uses that tool's words.
- Each item gets its own Markdown file with a field table, Summary, **Requirements**, **Standards**,
  Plan, **Checklist**, Decisions and a dated **Log**. The agent logs every prompt, step, piece of
  feedback and decision there.
- **A living checklist per item**, in five sections (Understanding, Planning, Building, Testing,
  Closing) with numeric ids (`3.2`, `1.3.1`). It starts with defaults (read the item, write down the
  requirements, read the PR and code standards, plan split into phases and approved, full test
  suite, requirements review, PRs stacked, tool status; each phase adds its own build, comment
  cleanup, code review, security review, tests, PR and review comments) and the agent adds every finding, failed
  run, review comment and decision that creates work as it happens, without asking. Entries are
  ticked only once verified; an item can't be Done with open entries.
- **Requirements and standards stay in the context.** A hook adds the item's requirements, its
  standards (PR policy, company policies, code standards) and open ⚠️ entries to every prompt of
  the session working on it. Anything that isn't a requirement is flagged ⚠️ and waits for you;
  agreed requirement changes are posted to the tool as "Requirement changed/added" comments.
- Sync keeps every tracked item's tool status and **assignee** current. When an item is unassigned
  from you, given to someone else or moved out of the sprint, it gets a ⚠️ flag naming who and when,
  and you're asked whether to pause or drop it.
- `STATUS.md` in the sprint folder is generated from the item files: what is in progress, where it
  stopped, the next step, checklist counts, the agreed order, open questions and the history of
  finished items. `INDEX.md` in the sprints folder lists every item ever, newest first.

## Commands

| Command | What it does |
|---|---|
| `/sprint:connect [jira\|linear]` | Picks the tool, checks its session connector and helps connect it, asks for the settings, runs a test read and creates the current sprint folder |
| `/sprint:status [ID]` | Syncs with the tool and shows this session's item: where it stopped and the next step. Say "let's continue my sprint" after a restart |
| `/sprint:sessions` | Every item in progress across all sessions, linked to the tool, with a short status each |
| `/sprint:start <ID>` | Fetches the item by id from the tool, creates its file and checklist, writes down its requirements (in the file and the tool) and the repo's standards, and creates the worktree and branch on your go |
| `/sprint:checklist [all] [ID]` | The checklist of this session's item (no id needed): open entries, ⚠️ first; `all` shows every entry |

## Setup

Needs the GitHub CLI (`gh`), signed in: every phase's PR is opened with it.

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
  "branch": "{id}/{slug}",
  "pull_requests": {"stack": true, "max_lines": 400, "max_files": 15}
}
```

Jira and Linear are read through the session's claude.ai connectors (Atlassian, Linear): no tokens
to manage. Nothing is written to the tool, the work repo or GitHub without your go, except the
item's requirements at start and "Requirement changed/added" comments after you decide a change.

## Layout

```
sprints/
  INDEX.md             generated: every item ever, newest first, with checklist counts
  sessions.json        which Claude Code session works on which item (for the hook)
  2026-12-01/          one folder per sprint, named by its start date
    sprint.json        name, dates, goal, agreed order, open questions
    STATUS.md          generated resume point; never edit by hand
    PROJ-123.md        one file per item
```

Unfinished items move to the next sprint's folder with their whole history (`carry`).

## The checklist

```
### 1. Understanding
- [x] 1.1 Read the ticket, its attachments and linked artifacts
- [x] 1.2 Write down the requirements, in this file and in Jira
- [x] 1.3 Read the PR policy, company policies and code standards
  - [ ] 1.3.1 ⚠️ Couldn't find the PR policy: where is it?
### 2. Planning
- [x] 2.1000 Plan split into phases (one thing each, within the PR size limits) and approved by the person
### 3. Building
- [x] 3.1 Phase 1: session timeout setting (PR #41)
  - [x] 3.1.1 Built
  - [x] 3.1.2 Unneeded comments removed
  - [x] 3.1.3 Code review run; every finding fixed
  - [x] 3.1.4 Security review run; every finding fixed
  - [x] 3.1.5 Automated tests pass
  - [x] 3.1.6 Size checked against the limits; stacked PR opened
  - [x] 3.1.7 PR review comments resolved
- [ ] 3.2 Phase 2: expired-token response
  - [x] 3.2.1 Built
  - [ ] 3.2.2 Unneeded comments removed
  - [ ] 3.2.3 Code review run; every finding fixed
    - [ ] 3.2.3.1 Handle the empty refresh token (from 3.2.3)
  - …
### 4. Testing
- [ ] 4.1000 Full test suite passes on the top of the stack (the repo's own command)
### 5. Closing
- [ ] 5.1000 Requirements reviewed: what was built meets every one
- [ ] 5.1001 Every phase's PR open and stacked in order, review comments resolved
- [ ] 5.1002 Jira status moved
```

- Defaults that must stay last use 1000+, so new entries (`3.1`, `3.2`…) sort before them. Ids are
  never renumbered. `[-]` is n/a and counts as done.
- **Phases** live only in Building: one stacked PR each (on the previous phase's branch), one thing
  each, within the size limits (about 400 lines and 15 files by default, `sprint.py pr-config`).
  Every phase gets code review, a mandatory security review and automated tests before its PR.
  A small item is one phase.
- `(from 3.2.3)` ties a finding to the entry that raised it: that entry (and 5.1000, the
  requirements review) can't be ticked while anything it found is open.
- Items from 0.2.0 keep working without a checklist; `sprint.py check seed <ID>` adds one.
