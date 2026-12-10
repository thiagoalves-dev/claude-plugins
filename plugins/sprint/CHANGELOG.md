# Changelog

## 0.4.0 — 2026-12-10

- **Phases and stacked PRs.** The plan (2.1000) splits the work into phases: one thing each,
  reviewable and mergeable on its own, within the PR size limits. `sprint.py check phase <ID>
  "<title>"` adds `3.N Phase N` to Building with fixed steps: built, unneeded comments removed, code
  review, **security review (mandatory)**, automated tests, size check + stacked PR (on the previous
  phase's branch, with `gh`), PR review comments resolved. A small item is one phase.
- **PR settings** in `.sprint.json` (`pull_requests`: `stack`, `max_lines` 400, `max_files` 15),
  shown and changed with `sprint.py pr-config`, asked at `/sprint:connect`.
- **`sprint.py size --base <ref>`**: lines and files changed against the limits.
- Defaults reshaped around phases: 4.1000 full test suite on the top of the stack; Closing is
  requirements review, every PR open and stacked with comments resolved, tool status. Comment
  cleanup and reviews moved into each phase.
- `/sprint:checklist`, STATUS.md and the hook show one line per phase; the hook also states the PR
  rules. `gh` (signed in) is now required.

## 0.3.0 — 2026-12-10

- **A living checklist per item.** New items get a `## Checklist` with five sections
  (Understanding, Planning, Building, Testing, Closing), numeric ids (`3.2`, `1.3.1`, defaults that
  stay last at 1000+) and default entries. `sprint.py check add|done|na|reopen|edit|seed`; the agent
  adds every finding, failed run, review comment and decision that creates work, without asking.
  `(from N)` ties findings to the entry that raised them; that entry can't be ticked while they're
  open. Done is refused while entries are open (`--force` on the person's say-so).
- **`/sprint:checklist [all] [ID]`**: this session's item without an id; open entries (⚠️ first) or
  everything. `/sprint:status`, `/sprint:sessions` and STATUS.md show counts
  ("150 items · 120 done · 30 left · 80%").
- **Requirements and Standards sections**, written at `/sprint:start` (requirements also posted to
  the tool when they aren't all there). Off-requirement work becomes a ⚠️ entry; agreed changes are
  posted as "Requirement changed/added" comments.
- **Hook:** on every prompt (and after compaction or resume) the session's item adds its
  requirements, standards and open ⚠️ entries to the context. Sessions are bound with
  `sprint.py bind` (`sessions.json`) or by working inside the item's worktree.
- **`INDEX.md`**: every item in every sprint, newest first, with checklist counts.
  `/sprint:connect` offers a pointer to it in the project's instructions file.
- 0.2.0 item files keep working: the new sections are added empty, no checklist until
  `check seed`.

## 0.2.0 — 2026-12-03

- **Sync notices when an item stops being yours.** Tracked items now record their **Assignee**.
  When one is unassigned from you, reassigned or moved out of the sprint (even with no status
  change), sync logs it, sets a ⚠️ **Attention** flag with who changed it and when (from the item's
  history), reports it, and proposes Paused or Dropped on your go. Setting the item Paused, Dropped
  or Done clears the flag.
- New `sprint.py update <ID>`: the comparison sync used to do by hand, in code and tested.
- `STATUS.md` gets a "Needs attention" section; `/sprint:sessions` shows the flag.
- 0.1.0 item files get their Assignee on the first sync; one already assigned to someone else is
  flagged then.

## 0.1.0 — 2026-12-02

- First version. `/sprint:connect` (Jira and Linear connectors: checks the session connector and
  helps connect it, settings, test read, current sprint folder), `/sprint:status` (sync, this
  session's item, resume after a restart), `/sprint:sessions` (every item in progress across
  sessions, linked to the tool, with a short status), `/sprint:start <ID>` (fetch by id, file,
  repo conventions, worktree on the person's go).
- `scripts/sprint.py`: item files (format v1), dated log and decisions, generated STATUS.md,
  carry-over between sprints, worktree planning. Each tool's own words (tickets/sprints,
  issues/cycles) throughout.
