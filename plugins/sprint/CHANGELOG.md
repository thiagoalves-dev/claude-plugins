# Changelog

## 0.1.0 — 2026-12-02

- First version. `/sprint:connect` (Jira and Linear connectors: checks the session connector and
  helps connect it, settings, test read, current sprint folder), `/sprint:status` (sync, this
  session's item, resume after a restart), `/sprint:sessions` (every item in progress across
  sessions, linked to the tool, with a short status), `/sprint:start <ID>` (fetch by id, file,
  repo conventions, worktree on the person's go).
- `scripts/sprint.py`: item files (format v1), dated log and decisions, generated STATUS.md,
  carry-over between sprints, worktree planning. Each tool's own words (tickets/sprints,
  issues/cycles) throughout.
