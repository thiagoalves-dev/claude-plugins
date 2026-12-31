# todo:next — acting on the item

`/todo:next` runs its check in the background and hands the main session the item block, ending
with `For the main session: item id <id> · actions: <this file>`. Show the person the block (not that
last line). When they answer, take **one** action below on that `id`, in the main session.

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` (the session's primary
working directory unless the person named another project).

## Actions — each needs the person's go

| Action | What happens |
|---|---|
| **Do it now** | Do the work, following the project's own rules, then report. |
| **Mark done** | `TODO -q done <id>`. If it has a `source`, offer — separately — to close it there too (move the card, close the issue); only on a go for that. |
| **Change date / priority** | `TODO -q set <id> --due … --priority …`. Changing the date in the source needs its own go. |
| **Waiting on someone** | `TODO -q wait <id> --reason "<who> since <date> — trigger: <event>" [--until <chase date>]` (default chase: +5 days). The item drops to the bottom until then. |
| **Booked** — the person says it's already scheduled ("there's an event for this", "we'll do it on Tuesday"); that statement is the go | `TODO -q set <id> --booked <date> --detail "Booked <date>: <slot>"`. `next` passes over it until that day. Find the date on the calendar if they didn't say it. |
| **Delay it** | `TODO -q snooze <id> [--days N]` (default 5): pushes the due date, from today or the current due date. |
| **Drop it** | `TODO -q drop <id>`; note why in the project's log. |
| **Draft a message** | Show the exact text in a fenced code block; send only on a go on that text. |
| **Split it** | `TODO -q add --parent <id> --title …` for each sub-item. |

## After the action

- Save per the project's git rules and log the action where the project logs things — in the same
  Bash call as the change when you can.
- Confirm in **one line** and wait for the next id. Don't show the next item unasked and don't
  re-render the table. One item per message.

## Keep it quiet

Use `TODO -q <command>` for every change (one line back), chain the steps of one action in a single
Bash call with the save, and never open the list file, `.todo.json` or `.todo-state.json`.
