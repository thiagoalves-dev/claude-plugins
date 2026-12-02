---
description: Show this project's whole to-do list as one table — sync the enabled integrations (Trello, Gmail, Linear, Slack, the phone form…), apply the project's ordering rules, save, render every open item. Use when the person asks for their to-do list, "the list", "what's on my plate", or runs /todo:list.
allowed-tools: Bash Read Write Grep Glob
---

# todo:list — the whole list, one table

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` — the project root is
the session's primary working directory unless the person named another project. Every list read
and write goes through `TODO`; never edit the list file by hand.

If `TODO list` fails with "no .todo.json", say this project has no to-do list yet and suggest
`/todo:connect`. Stop.

1. **Sync script integrations:** `TODO sync`. It adds, updates and closes items for the enabled
   mirror sources and adds new asks from capture sources. Note what it reports (`added`, `closed`,
   `drift`, `skipped`).
2. **Sync agent and assisted integrations** (`TODO integrations --json`: enabled rows with
   `mode: agent` or `mode: assisted`):
   follow [agent-sync.md](../../references/agent-sync.md) for each one, then `TODO ingest <name> <file>`.
3. **Verify:** check every item that has a source, a link or a waiting reason, and close the ones
   that are clearly done — follow [verify.md](../../references/verify.md). Read-only outside the
   list; never change a source here.
4. **Order:** `TODO order` applies the default order. Then read the rules (`TODO rules`); if there
   are any, apply them on top of the default order and save with `TODO reorder <id> <id> …` (the
   ids whose position the rules change, in the order they should come first). No rules → skip.
5. **Save:** if the list file, `.todo.json` or `.todo-state.json` changed, follow the project's own
   git rules for them (some projects commit and push their own files automatically; others leave
   changes for the person). If phone-form entries were ingested, clear them from the form now
   (agent-sync.md, phone-form step 5), never before the save.
6. **Render:** print the output of `TODO list` as it is — one table, no category headers, no
   slicing. The `#` column is the row number, 1, 2, 3… in
   the order above (sub-items 2.1, 2.2…). It's what the person and `/todo:next` use; item ids stay
   internal.
7. **Close** with one line: what the sync changed, if anything (e.g. "2 added from Trello, 1
   closed"), what the verify step found (verify.md, Report), any `drift` as "#7 is done here but still open in Trello", then `➡️ Next: #<first
   row> — <item>`. Nothing else, unless the project's reply rules ask for a different closing.
