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
  requirements, read the PR and code standards, plan split into phases and approved, a global
  Testing with final reviews, the full suite and browser tests on your go, requirements review, tool
  status; each phase adds its own building, testing and closing) and the agent adds every finding, failed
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
| `/sprint:start <ID>` | Fetches the item by id from the tool, moves it to your team's in-progress status if it hasn't started (asking only when it's assigned to someone else or already finished), creates its file and checklist, writes down its requirements (in the file and the tool) and the repos' standards, writes the plan in phases, and stops for your approval |
| `/sprint:approve [ID]` | **Only you run it** (the agent can't): approves the plan, creates the phases, then one worktree per repo on your go, with each repo's local environment set up |
| `/sprint:list [start N]` | Your not-started items in the current sprint, read live from the tool, ordered by priority (board order inside one), with points when configured; `start 3` starts row 3 |
| `/sprint:checklist [all] [ID]` | The checklist of this session's item (no id needed): a progress bar, ⚠️ entries first, each section with its counts and open entries, one line per phase (the current one with its open steps); `all` shows every entry |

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
  "statuses": {"in_progress": "In Progress", "on_stage": "Ready for QA"},
  "review": {"level": "high", "rules": ["policies/pr-policy.md"]},
  "pull_requests": {"stack": true, "max_lines": 400, "max_files": 15},
  "environments": {
    "api": {"setup": ["make up {id}"], "teardown": ["make down {id}"]}
  },
  "points": {"enabled": true, "estimate_field": "customfield_10016", "scale": [1, 2, 3, 5, 8, 13]}
}
```

Every setting, with its default and the command that changes it, is in
**[references/config.md](references/config.md)**: the tool, folders and templates, status names, PR
limits, reviews, local environments and the optional **story points** strategy (field(s), scale,
meaning of each value, guidance, split threshold), so each team runs its own way without a plugin
change.

Jira and Linear are read through the session's claude.ai connectors (Atlassian, Linear): no tokens
to manage. Nothing is written to the tool, the work repo or GitHub without your go, except the
status moves (to in progress at `/sprint:start`, to on stage after the staging tests), the item's
requirements at start, "Requirement changed/added" comments after you decide a change, and story
points once you answer. The on-stage note to the reporter is always shown to you as a draft first.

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

It stays true by rule and by the CLI: results recorded after the fact go in ticked
(`check add … --done --evidence <sha|PR>`), open text that reads as finished work is refused,
`check reconcile` finds open entries with proof they're done (merged PRs, existing commits, recorded
decisions, phase steps with a done copy), `log` refuses while those stay open, and the hook warns on
every prompt. Entries waiting on someone else (`check wait … --on "PR review"`) count apart from the
work left.

`/sprint:checklist` shows it like this:

```
**PROJ-1 — Fix the login timeout**

`█████████░░░░░░░░░░░` **45%** · 17 of 38 done · 20 left · ⏳ 1 waiting

### ⚠️ Needs you

- [ ] `1.3.1` ⚠️ Couldn't find the PR policy: where is it?

### 1. Understanding · 3/4

### 2. Planning · 2/2 ✅

### 3. Phases · 0/3 done

- ⏳ **Phase 1 (api): session timeout setting** — built and checked, waiting on PR review
- ███░░░░ **Phase 2 (web): expired-token response** — 3/9
  - [ ] `3.2.1.2` Building › Escape the redirect URL ← 3.2.2.3
  - [ ] `3.2.2.3` Testing › Security review run; every finding fixed
  - [ ] `3.2.3.1` Closing › Unneeded comments removed, tests run again
  - …
- ░░░░░░░ **Phase 3 (web): remember-me copy** — 0/8 · not started

### 4. Testing · 0/5
…
```

The file itself:

```
### 1. Understanding
- [x] 1.1 Read the ticket, its attachments and linked artifacts
- [x] 1.2 Write down the requirements, in this file and in Jira
- [x] 1.3 Read the PR policy, company policies and code standards
  - [ ] 1.3.1 ⚠️ Couldn't find the PR policy: where is it?
### 2. Planning
- [x] 2.1000 Plan split into phases (one thing each, within the PR size limits) and approved by the person
- [x] 2.1001 Worktrees created (one per repo in the plan) and their local environments set up
### 3. Phases
- [x] 3.1 Phase 1 (api): session timeout setting (PR #41)
  - [x] 3.1.1 Building
    - [x] 3.1.1.1 Built
  - [x] 3.1.2 Testing
    - [x] 3.1.2.1 Automated tests pass
    - [x] 3.1.2.2 Code review run; every finding fixed
    - [x] 3.1.2.3 Security review run; every finding fixed
  - [x] 3.1.3 Closing
    - [x] 3.1.3.1 Unneeded comments removed, tests run again
    - [x] 3.1.3.2 Size checked against the limits; stacked PR opened
    - [x] 3.1.3.3 PR review comments resolved
    - [x] 3.1.3.4 PR merged (closes the phase)
- [ ] 3.2 Phase 2 (web): expired-token response
  - [ ] 3.2.1 Building
    - [x] 3.2.1.1 Built
    - [ ] 3.2.1.2 Escape the redirect URL (from 3.2.2.3)
  - [ ] 3.2.2 Testing
    - [x] 3.2.2.1 Automated tests pass
    - [x] 3.2.2.2 Code review run; every finding fixed
    - [ ] 3.2.2.3 Security review run; every finding fixed
  - …
### 4. Testing
- [ ] 4.1000 Requirements reviewed: what was built meets every one (before anything merges)
- [ ] 4.1001 Final code review of the whole change
- [ ] 4.1002 Final security review of the whole change
- [ ] 4.1003 Final unneeded-comment cleanup
- [ ] 4.1004 Full build and full test suite pass on the top of the stack
- [ ] 4.1005 Local browser / manual tests, run only on the person's go
### 5. Closing
- [ ] 5.1000 PR approvals requested from the reviewers
- [ ] 5.1001 Every PR merged (by the person or the repo's process)
- [ ] 5.1002 Browser tests on staging, run only on the person's go
- [ ] 5.1003 Jira status moved to on stage / ready for QA, with a comment mentioning the reporter
- [ ] 5.1004 Worktrees, branches and local environments removed (on the person's go)
- [ ] 5.1005 Work documented in the project's files; the person told whether the session can be closed
```

- Defaults that must stay last use 1000+, so new entries (`3.1`, `3.2`…) sort before them. Ids are
  never renumbered. `[-]` is n/a and counts as done.
- **Phases** (section 3): one stacked PR each (on the previous phase's branch), one thing each,
  within the size limits (about 400 lines and 15 files by default, `sprint.py pr-config`). Each has
  its own Building, Testing (automated tests, code review, mandatory security review) and Closing
  (comment cleanup, size check and PR, review comments). A small item is one phase.
- **Global Testing** (section 4) runs on the whole change, before anything merges: the requirements
  review first (a gap goes back into its phase), then the final code review, security review and
  comment cleanup, the full build and suite, and local browser / manual tests only on your go. Its
  findings go into a phase called Testing.
- **Closing** (section 5) starts only when section 4 is closed (the CLI enforces it): PR approvals
  requested, PRs merged, browser tests on staging (your go), the item moved to your on-stage / ready
  for QA status (`statuses.on_stage`) with a comment mentioning the reporter, cleanup, and last, the
  work documented and a word on whether the session can be closed.
- `(from 3.2.2.3)` ties a fix to the step that found it: that step can't be ticked while the fix
  is open. Findings inside a phase stay in that phase.
- **Nothing is built before `/sprint:approve`.** Phases can't be created and 2.1000 can't be ticked
  any other way. Then one worktree per repo in the plan (`## Repos`), each from a fresh base, with
  the repo's `environments` setup run. Before each phase's tests and PR, `sprint.py fresh` says how
  far each worktree is behind and a rebase entry is added.
- **Every code and security review** (each phase's and the final ones) runs the repo's own review
  tools, `/code-review` (default level high) and `/security-review`, plus a check against the repo's
  rules, your company rule files (`review.rules`), the item's standards and requirements and best
  practices. A review can't be ticked without a record of what ran on which commit, is never n/a,
  and a final review goes stale (and reopens) when a later commit lands.
- **Cleanup** (5.1004): after every PR merges, on your permission, each
  repo's teardown, then the worktree and the branch, once they're checked clean and pushed. Sync
  flags a merged item whose worktree is still on disk.
- Items from 0.2.0 keep working without a checklist; `sprint.py check seed <ID>` adds one.
