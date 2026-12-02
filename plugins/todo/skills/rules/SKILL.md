---
description: Add, list or remove this project's to-do ordering rules — plain-text rules applied on top of the default order every time the list is synced (e.g. "shipping items come right after overdue ones"). Use when the person runs /todo:rules, says "always put X above Y in my list", "add a todo rule", or "drop that ordering rule".
argument-hint: "[add <rule> | remove <n>]"
allowed-tools: Bash Read
---

# todo:rules — how this project's list is ordered

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` (the session's primary
working directory unless the person named another project).

The default order (pinned → overdue/today → priority → due date) is built in. Rules adjust it and
are applied by `/todo:list` and `/todo:next` after every sync.

- **No argument:** `TODO rules`, print them numbered, plus one line on the default order.
- **add:** rewrite the person's words as one clear rule that names *which items* move *where*
  relative to what (e.g. "Items about shipping to production go right after overdue and due-today
  items, above everything else"). Show it, and on their OK: `TODO rules add "<rule>"`. Then run
  `/todo:list` steps 3–4 so the list reflects it.
- **remove:** `TODO rules` to show the numbers, confirm which one, then `TODO rules remove <n>`.

Save `.todo.json` per the project's git rules. Confirm in one line.
