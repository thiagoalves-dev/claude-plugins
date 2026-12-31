---
description: Work this project's to-do list one item at a time — given a row number from the /todo:list table (or "next" for the first row), check where the item really stands (read-only), show it in a fixed four-part layout, then take one action on the person's go. Use when they say "next", "item N", "do N", "/todo:next N", or ask to work through the to-do list.
argument-hint: "<row number | next>"
allowed-tools: Bash Read Grep Glob
context: fork
agent: general-purpose
background: true
---

# todo:next — one item at a time

One item becomes one clear question, a suggested next step and a defined action. Nothing outward
happens without the person's go.

You run in the background, without the conversation that started you: these instructions, the
project's own instruction files (its `CLAUDE.md` and the files it points to for the to-do list)
and the arguments below are all you have. You do steps 1–3 (pick, homework, show) and stop; you
can't ask the person anything. The action they choose afterwards runs in the main session.

Arguments (a row number, `next`, or nothing): $ARGUMENTS

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` (the session's primary
working directory unless the person named another project). No `.todo.json` → suggest
`/todo:connect` and stop.

## 1. Pick the item

- `next` (or no argument): run steps 1–5 of `${CLAUDE_PLUGIN_ROOT}/skills/list/SKILL.md` (refresh, collect, verify, rules,
  save) without rendering the table, then `TODO next`: the first open row as a short block (it
  records the row numbers). `TODO next` passes over rows **booked** for a later date (`🗓️`: the work
  already has a slot, e.g. a calendar block) and names them on its last line; they come up again on
  their booked day. Otherwise never skip an open row. Waiting rows sit at the bottom and are never
  picked: there's nothing to do on them until their chase date, when `order` moves them back to
  Open. "nothing open" → say so in one line.
- A row number (`3`, `#3`, `3.2`): the row of the last table shown, `TODO row <n>` (JSON) or
  `TODO next <n>` (short). Not found → say so in one line and stop.
- The item's `id` (in the JSON) is what every other command takes (`set`, `done`, `wait`…); in
  messages, name the item by its row number.

## 2. Homework — read-only

The item line is often days old. Find out where it **actually** stands now:

- Its `source` (`trello:…`, `linear:…`, `slack:…`, `gmail:…`, `icloud:…`, `zoho:…`): look it up in
  that tool, read-only — card list and comments, issue state, the thread since the ask, the email
  thread and any reply.
- Every link and reference in its details: open and read them.
- A `Check:` detail: do what it says.
- **Back from waiting** (a detail says "chase date reached, was waiting on: …"): check for the
  update first. Still nothing, and nothing for the person to do yet → `TODO -q wait <id> --reason
  "<same reason> — checked <date>, no update"` (new chase date, +5 days), say so in one line and
  take the next row. Don't show it.
- **Already booked** — the check finds a future calendar event (or another scheduled slot) for this
  item's work, and the item has no booked date yet or an older one: record it without waiting for a
  go — `TODO -q set <id> --booked <date of the slot> --detail "Booked <date> <time>: <event title>"`
  — then run `TODO next` again and take that row instead. Don't show the booked item and don't ask
  whether to do work before its slot. Exception: something must happen before the slot (a deadline
  falls before it) → show it and say so.
- Clearly done → don't wait for a go to record it: `TODO -q set <id> --detail "Done <date>: <evidence>"`
  and `TODO -q done <id>`, then show the item with **Where it stands** saying it's closed and why, and
  move on only when asked. Closing it in the source still needs a go.
- Anything the project's own instructions say to check for that kind of item (calendar,
  documents, logs, repos) — read-only.

Never edit code, change a source, send anything, or write files in this step.

## 3. Show it — exactly this, one sentence per section

```
### #<row> · <item, short>

**The item**
<what it is about>

**Where it stands**
<the real status after the check — what's done, what's blocking>

**What I need from you**
<the one decision or answer needed to move it>

**Suggested:** <the next step, in one line>
```

No tables, no extra sections, no background. If the check shows it's already done, it's already marked done (step 2): say so and why.

## 4. Your final message

The main session shows it to the person and then handles their answer. Make it exactly:

1. the block from step 3 (or the one line from step 1 when there's nothing to show);
2. then, on its own last line, for the main session only:
   `For the main session: item id <id> · actions: ${CLAUDE_PLUGIN_ROOT}/references/next-actions.md`

## 5. Keep it quiet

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
