---
description: Show this project's whole to-do list as one table — sync the enabled integrations (Trello, Gmail, iCloud, Zoho, Linear, Slack, the phone form…), apply the project's ordering rules, save, render every open item. Use when the person asks for their to-do list, "the list", "what's on my plate", or runs /todo:list.
allowed-tools: Bash Read Write Grep Glob
context: fork
agent: general-purpose
background: true
---

# todo:list — the whole list, one table

You run in the background, without the conversation that started you: these instructions, the
project's own instruction files (its `CLAUDE.md` and the files it points to for the to-do list)
and the arguments below are all you have. You can't ask the person anything; when something
needs their decision, leave it and say so in the closing line. Your **final message** is the result
the main session shows the person: the table and the closing line (step 6–7), nothing else.

Arguments: $ARGUMENTS

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` — the project root is
the session's primary working directory unless the person named another project. Every list read
and write goes through `TODO`; never edit the list file by hand.

If `TODO list` fails with "no .todo.json", say this project has no to-do list yet and suggest
`/todo:connect`. Stop.

1. **Refresh:** `TODO refresh`. One call: it syncs the script integrations (adds, updates and
   closes items), fetches the candidates of assisted ones into a file, orders and saves, and prints a
   few short lines: what changed, any `drift`, and what's left for you to collect.
2. **Collect what refresh lists** — only those lines, nothing else:
   - `<name>: N to judge → <file>` (assisted, e.g. iCloud, Zoho, or Gmail with a credential file): judge the
     candidates in that file (`${CLAUDE_PLUGIN_ROOT}/references/agent-sync.md` → that integration),
     `TODO -q ingest <name> <file>` the ones that count, then `TODO -q state <name> last_checked
     <newest>`. `0 to judge` → just the `state` call when a newest is shown.
   - `phone-form: read <url>` / `<name>: collect` (agent mode): follow agent-sync.md for it.
   Nothing listed → skip this step.
3. **Verify:** check every item that has a source, a link or a waiting reason, and close the ones
   that are clearly done — follow `${CLAUDE_PLUGIN_ROOT}/references/verify.md`. Read-only outside the
   list; never change a source here.
4. **Order:** refresh already applied the default order. Read the rules (`TODO rules`); if there
   are any, apply them on top of it and save with `TODO -q reorder <id> <id> …` (the ids whose
   position the rules change, in the order they should come first). No rules → skip. Anything
   ingested in step 2 → `TODO -q order` first.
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

## Keep it quiet

The person reads only your final message, not the tool calls. Keep the calls few and their output
short:

- Use `TODO refresh` / `TODO next` (short text) and `TODO -q <command>` for every change (`add`,
  `set`, `done`, `wait`, `snooze`, `state`…: one line back instead of JSON).
- Chain the steps of one action in a single Bash call (`TODO -q set … && TODO -q done … && <save>`),
  and send git output to `/dev/null` unless it fails.
- Never `Read` or `cat` the list file, `.todo.json` or `.todo-state.json`: the CLI reads them for
  you, and an opened file gets its whole diff shown each time it changes.
- Larger output (candidates, a full item) goes to a file in the session's scratchpad; read only the
  part you need.
