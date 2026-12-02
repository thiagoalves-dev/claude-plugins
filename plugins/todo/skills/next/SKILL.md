---
description: Work this project's to-do list one item at a time — given a row number from the /todo:list table (or "next" for the first row), check where the item really stands (read-only), show it in a fixed four-part layout, then take one action on the person's go. Use when they say "next", "item N", "do N", "/todo:next N", or ask to work through the to-do list.
argument-hint: "<row number | next>"
allowed-tools: Bash Read Grep Glob
---

# todo:next — one item at a time

One item becomes one clear question, a suggested next step and a defined action. Nothing outward
happens without the person's go.

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` (the session's primary
working directory unless the person named another project). No `.todo.json` → suggest
`/todo:connect` and stop.

## 1. Pick the item

- `next` (or no argument): run steps 1–5 of `/todo:list` (sync, verify, order, rules, save) without rendering
  the table, then `TODO list` (it records the row numbers) and take row 1. Never skip an open row,
  even one the person asked to leave alone: showing an item isn't acting on it. Waiting rows sit
  at the bottom and are never picked: there's nothing to do on them until their chase date, when
  `order` moves them back to Open. Row 1 is waiting → nothing is open; say so in one line.
- A row number (`3`, `#3`, `3.2`): the row of the last table shown, `TODO row <n>`. Not found →
  say so in one line and stop.
- The item's `id` (in the JSON) is what every other command takes (`set`, `done`, `wait`…); in
  messages, name the item by its row number.

## 2. Homework — read-only

The item line is often days old. Find out where it **actually** stands now:

- Its `source` (`trello:…`, `linear:…`, `slack:…`, `gmail:…`): look it up in
  that tool, read-only — card list and comments, issue state, the thread since the ask, the email
  thread and any reply.
- Every link and reference in its details: open and read them.
- A `Check:` detail: do what it says.
- **Back from waiting** (a detail says "chase date reached, was waiting on: …"): check for the
  update first. Still nothing, and nothing for the person to do yet → `TODO wait <id> --reason
  "<same reason> — checked <date>, no update"` (new chase date, +5 days), say so in one line and
  take the next row. Don't show it.
- Clearly done → don't wait for a go to record it: `TODO set <id> --detail "Done <date>: <evidence>"`
  and `TODO done <id>`, then show the item with **Where it stands** saying it's closed and why, and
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

## 4. Actions — each needs the person's go

| Action | What happens |
|---|---|
| **Do it now** | Do the work, following the project's own rules, then report. |
| **Mark done** | `TODO done <id>`. If it has a `source`, offer — separately — to close it there too (move the card, close the issue); only on a go for that. |
| **Change date / priority** | `TODO set <id> --due … --priority …`. Changing the date in the source needs its own go. |
| **Waiting on someone** | `TODO wait <id> --reason "<who> since <date> — trigger: <event>" [--until <chase date>]` (default chase: +5 days). The item drops to the bottom until then. |
| **Delay it** | `TODO snooze <id> [--days N]` (default 5): pushes the due date, from today or the current due date. |
| **Drop it** | `TODO drop <id>`; note why in the project's log. |
| **Draft a message** | Show the exact text in a fenced code block; send only on a go on that text. |
| **Split it** | `TODO add --parent <id> --title …` for each sub-item. |

## 5. After the action

- Save per the project's git rules and log the action where the project logs things.
- Confirm in **one line** and wait for the next id. Don't show the next item unasked and don't
  re-render the table. One item per message.
