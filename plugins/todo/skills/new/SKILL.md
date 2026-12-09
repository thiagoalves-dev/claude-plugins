---
description: Add a new item to this project's to-do list — take the item from the message, ask for its priority (high/medium/low or none) and due date (or none), then save it. Use when the person says "add to my to-do", "new todo", "remind me to…", "put X on the list", or runs /todo:new.
argument-hint: "<the item>"
allowed-tools: Bash Read AskUserQuestion
---

# todo:new — add one item

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` (the session's primary
working directory unless the person named another project). No `.todo.json` → suggest
`/todo:connect` and stop.

1. **The item:** take the title from the arguments or the message — short, imperative, the way the
   person would scan it in a table. Anything longer (numbers, links, context) becomes `--detail`
   lines. No item given → ask what to add.
2. **Ask both questions in one AskUserQuestion call** (skip any the person already answered):
   - **Priority:** 🔴 High · 🟡 Medium · 🟢 Low · None.
   - **Due date:** offer dates that fit the item (e.g. Today, This Friday, Next week) plus None;
     the person can type any date. Convert to `YYYY-MM-DD` relative to today.
3. **Duplicates:** check `TODO list --json > <scratchpad>/list.json` and search that file (don't
   print the whole list); if an open item already covers it, say which one
   (`#<row> — title`, from the last table) and ask whether to add anyway or update that one (`TODO set`).
4. **Add:** `TODO -q add --title "…" [--priority high|medium|low] [--due YYYY-MM-DD] [--detail "…"]…`.
   Sub-item of an existing item → `--parent <id>`. Already blocked on someone → `--waiting "<who / trigger>"`.
   "Put it at the top" → `--pin`.
5. **Save:** follow the project's git rules for the list file, in the same Bash call as the add
   (git output to `/dev/null` unless it fails). Never `Read` the list file or `.todo-state.json`.
6. **Confirm** in one line: `Added #<row> — <title> (<priority>, due <MM-DD>)`,
   with `row` from the add output (`added #<id> · row <n>`: where it shows in the table now).
