---
description: List the person's not-started items in the current sprint (Jira tickets, Linear issues…), read live from the tool and ordered by priority, as one numbered table they can start from by row number. Use when the person runs /sprint:list, asks "what can I start next", "what's left to pick up", "my not-started tickets by priority", or "the whole list, only what I haven't started".
argument-hint: "[start <N>]"
allowed-tools: Bash Read
---

# sprint:list — what can be started next

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json`
→ suggest `/sprint:connect`. Stop.

`start <N>` as the argument (or "start 5" said after a list) → `SPRINT queue-row <N>` and run
`/sprint:start` with its `id`. Stop here.

1. **Read live** from the tool: "Not-started list" in `references/connectors/<connector>.md`. The
   scope is always the same: the person's items in the current (active) sprint that haven't
   started, meaning the tool's to-do category, whatever the status is named (Draft, Backlog, To
   Do…). Keep the tool's board order.
2. **Rows**, in that order, as a JSON list: `id`, `title` (short and plain: what it is, a few
   words, no prefixes like "[PROD]" or "Full Stack:"), `type`, `priority` (the tool's name; empty
   when none), and `points` when `SPRINT points-config` shows `enabled` (the estimate field's value).
3. `SPRINT queue` with the JSON on stdin: it sorts by priority (highest first; the board's order
   inside one priority; items without a priority where `priority-config` says, shown as "Not set"),
   prints the table and keeps it for `start <N>`. Print the table exactly as it comes.
   Nothing not started → it says so in one line; print that.
4. Close with one line: `➡️` row 1 ("start 1" to begin it), or `✅` when the list is empty.

Read-only: nothing is written to the tool or the item files.
