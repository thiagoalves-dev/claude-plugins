---
description: Every sprint item in progress across all sessions, as a clickable list with a short current status for each (where it stopped, next step) — read from the item files that each session keeps. Use when the person runs /sprint:sessions, asks "what's in progress", "what are my other sessions doing", or "show all my open tickets/issues".
allowed-tools: Bash Read
---

# sprint:sessions — all work in progress

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json`
→ suggest `/sprint:connect`. Stop.

Every session logs its item into the same project, so the item files are the shared view.

1. **Pull** the project holding the logs if its rules say to, so other sessions' latest logs are in.
2. `SPRINT sessions` and print its table exactly as the command prints it (same cells, same words;
   no rewording or shortening): one row per item in progress (In progress,
   Paused, In review, Blocked) from every sprint folder, newest update first. Each id links to the
   item in the tool; the status columns are each session's own last record; Checklist is
   done/total, the percentage and the number of open ⚠️ entries.
3. A row updated more than a day ago with status In progress: add one line under the table saying
   it may be stale ("PROJ-1: last logged 2026-11-30").
4. Close with one line: `➡️` the row the person is most likely to pick up (the most recent one not
   in this session), or `✅ Nothing in progress` with the next Not started item.

Read-only: this command changes no file.
