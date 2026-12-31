# todo

One to-do list per project, worked the same way everywhere. A list is a set of items; each item may
have a **priority** and a **due date** (both optional). What differs between projects is only
**which integrations feed the list**, and that's set in the project's own `.todo.json`.

- [Commands](#commands)
- [Getting started](#getting-started)
- [How it works](#how-it-works)
- [Ordering and rules](#ordering-and-rules)
- [The list file](#the-list-file-format-v1)
- [Project settings](#project-settings-todojson)
- [CLI](#cli)
- Integrations reference: [docs/integrations.md](docs/integrations.md)
- Architecture and adding an integration: [docs/development.md](docs/development.md)
- [CHANGELOG](CHANGELOG.md)

## Commands

| Command | What it does |
|---|---|
| `/todo:list` | Syncs every enabled integration, **checks items against their sources** (emails, Slack threads, cards, links, waiting items) and closes the ones that are clearly done, applies the default order and the project's rules, saves, and shows the whole list as one table. **Runs in the background**: you get the table when it's done |
| `/todo:next [id]` | Works one item: checks where it really stands (read-only), shows a four-part summary, then takes **one** action on your go (do it, mark done, change date, wait, drop, draft a message, split). The check **runs in the background**; the action runs in the main session |
| `/todo:new <item>` | Adds an item. Asks for priority (🔴 high · 🟡 medium · 🟢 low · none) and due date (or none) |
| `/todo:connect [name]` | Sets up the list in a project, and connects or disconnects integrations (credentials, settings, test call) |
| `/todo:rules [add/remove]` | Manages plain-text ordering rules on top of the default order |

You can also just talk: "what's on my plate", "add X to my to-do", "next", "stop pulling from
Trello".

## Getting started

In a project that has no list yet:

1. Run `/todo:connect`. It asks where the list file should live (default `todo.md` at the root) and
   creates it plus `.todo.json`. If the project already has a to-do file in another format, it
   offers a one-time migration.
2. Run `/todo:connect trello` (or `gmail`, `icloud`, `zoho`, `linear`, `slack`, `phone-form`) for each source you
   want. It tells you which credential keys to put in which env file, asks for the settings, runs a
   test call, and enables the integration.
3. Run `/todo:list`.

## How it works

| Lives in the plugin | Lives in the project |
|---|---|
| The skills, the list format and its parser, ordering, **every integration adapter** | The list file, `.todo.json` (settings, enabled integrations, rules), `.todo-state.json` (sync state), the credentials (gitignored env files) |

**An integration feeds a project's list only when `.todo.json` enables it _and_ its credentials
are present** (for agent mode, when the session has the connector). Account-wide connectors (the claude.ai Slack, Gmail or Linear apps) being available
in a session doesn't make them part of a project's list. Built-in integrations are public services ([docs/integrations.md](docs/integrations.md)); a tool of
your own (an internal app) plugs in as a
[custom integration](docs/integrations.md#custom-integrations) that lives in your project.

Each integration is one of two kinds:

| Kind | Behaviour | Integrations |
|---|---|---|
| **mirror** | The source is the truth. Sync adds missing items, updates titles, due dates and the source tag line (board · list), and closes items whose source closed. Mismatches it won't fix itself are reported as *drift* | Trello, Linear |
| **capture** | The source only feeds new asks in. Sync adds; it never updates or closes anything | Gmail, iCloud, Zoho, Slack, Phone form |

and runs in one of three modes:

| Mode | Who fetches | Integrations |
|---|---|---|
| **script** | A Python adapter with the project's credentials (`todo.py sync`) | Trello, Linear |
| **assisted** | The adapter fetches candidates; the agent judges which are real to-dos and ingests those | iCloud, Zoho, Gmail with a credential file |
| **agent** | The agent reads the source through tools in the session, then ingests | Slack, Phone form, Gmail through the connector (the default) |

**More than one account.** Gmail, iCloud, Zoho, Trello and Linear can run once per account: two
mailboxes are two `.todo.json` entries (`zoho`, `zoho-sales` with `"type": "zoho"`), each with its own
credentials and sync state.

**Nothing ever writes back to a source without your go.** Marking a Trello-backed item done closes it
on the list only; `/todo:next` then offers, separately, to move the card. The one exception is the
phone form: it's an inbox, so imported entries are cleared from it once the list is saved. Each Claude
account has its own form, and a session only reads the one of the account it's logged in to.

## Ordering and rules

Default order, applied after every sync:

1. 📌 pinned items ("put it at the top"), in their current order
2. overdue and due today, earliest first
3. by priority (high → medium → low → none); inside a priority, dated items first (earliest first),
   then undated ones in their current order

Waiting items sort the same way in their own group, always below the open ones; each has a chase date (its due date), and on that date it moves back to Open as overdue. Done items: most recently completed first.

**Booked** items (`🗓️ date`: the work already has a slot, such as a calendar block) keep their place in the table, but `/todo:next` passes over them until their booked day. `/todo:next` books an item by itself when its check finds the slot on the calendar.

**Rules** are plain-text adjustments a project adds on top (`/todo:rules add …`), for example *"Current
undated requests from people come right after overdue items; items due more than 3 days out go
below them."* After the default order, the agent applies the rules and saves the result with
`todo.py reorder`. The file order is the display order.

## The list file (format v1)

```markdown
# To-do

<!-- Managed by the todo plugin (format v1). Edit freely, but keep the item line format. -->

## Open

- [ ] #12 🔴 **Call the bank** 📅 2026-11-28 📌 `trello:5f3a1b`
  Details: any indented lines under the item.
  - [ ] #12.1 **A sub-item** 📅 2026-11-30
    - [ ] #12.1.1 **Sub-items nest to any depth**

## Waiting

- [ ] #5 🟢 **Tax letter** ⏳ accountant — trigger: accountant found

## Done

- [x] #3 **Open a savings account** ✅ 2026-09-20
```

| Part | Meaning |
|---|---|
| `## Open` / `## Waiting` / `## Done` | The only sections. Anything above the first section is a free-text preamble, kept as is |
| `#12`, `#12.1` | Stable ids. They never change when the list is re-ordered; new items get the next free number |
| 🔴 🟡 🟢 | Priority high / medium / low, before the title. No emoji = no priority |
| `**title**` | Required |
| `📅 YYYY-MM-DD` | Due date |
| `📌` | Pinned to the top |
| `🗓️ date` | Booked: the work already has a slot that day (a calendar block). `/todo:next` passes over the item until then; the table still shows it |
| `⏳ text` | What a Waiting item waits on (who, since when, the trigger) |
| `✅ YYYY-MM-DD` | Completed on |
| `` `integration:id` `` | Where the item came from, e.g. `` `trello:5f3a1b` ``, `` `linear:ENG-5298` `` |
| Indented lines | Details: links, numbers, context |

You can edit the file by hand; `todo.py check` validates it. The skills always go through the CLI.

## Project settings (`.todo.json`)

```json
{
  "file": "todo.md",
  "rules": ["Current undated requests come right after overdue items"],
  "integrations": {
    "trello": {
      "enabled": true,
      "credentials": "integrations/trello.env",
      "boards": ["5f0e1b2c3d4a5b6c7d8e9f00"],
      "lists": ["To do", "Doing", "Review"],
      "done_lists": ["Done"]
    }
  }
}
```

| Key | Meaning |
|---|---|
| `file` | The list, relative to the project root |
| `rules` | Plain-text ordering rules (`/todo:rules`) |
| `integrations.<name>.enabled` | On/off (`/todo:connect`, `/todo:connect disconnect <name>`) |
| `integrations.<name>.credentials` | Env file with the integration's keys, relative to the project root. Never the secrets themselves |
| `integrations.<name>.*` | Integration settings, see [docs/integrations.md](docs/integrations.md) |

`.todo-state.json` holds sync state such as `last_checked` per integration. Commit both files; keep
credential files gitignored.

## CLI

Everything goes through `scripts/todo.py` (Python 3.9+, standard library only). Output is JSON
unless noted. `-C DIR` runs it for the project in `DIR`; `-q` prints one short line instead of JSON
(`added #12 · row 3`, `done #12`), which is what the skills use for every change.

| Command | What it does |
|---|---|
| `init --file PATH` | Create `.todo.json` and an empty list |
| `list [--json] [--all]` | The list as a table (or JSON); `--all` includes Done |
| `show ID` | One item as JSON |
| `row N` | The item at row N of the last table shown (1, 2, 2.1…), as JSON |
| `add --title T [--priority P] [--due D] [--booked D] [--detail X]… [--parent ID] [--pin] [--source S] [--waiting W]` | Add an item; prints its id |
| `set ID [--title] [--priority P\|none] [--due D\|none] [--booked D\|none] [--pin\|--unpin] [--detail X]…` | Change an item; `--booked` marks the date its work is scheduled |
| `done ID` · `reopen ID` · `drop ID` | Close, reopen, remove |
| `wait ID --reason R [--until D]` · `unwait ID` | Move to Waiting until a chase date (default today + 5 days) / back to Open |
| `snooze ID [--days N]` | Delay an item: push its due date N days (default 5) |
| `order` | Move waiting items whose chase date arrived back to Open, apply the default order, save |
| `reorder ID [ID…]` | Put these ids first, in this order |
| `check` | Validate the list file |
| `rules [add TEXT \| remove N]` | Manage ordering rules |
| `integrations [--json]` | Supported integrations: enabled, credentials, and the account each enabled one is logged in to. `--json` skips the account lookup (no network) and adds kind, mode and settings |
| `connect NAME [--credentials PATH] [--set KEY=VALUE]…` · `disconnect NAME` | Enable (with a test call) / disable |
| `sync [NAME]` | Run enabled script integrations and merge |
| `candidates NAME` | Fetch candidates for an assisted integration, without merging |
| `ingest NAME FILE` | Merge a JSON list of items an agent collected (`phone-form`: the folder of saved entries) |
| `state NAME [KEY VALUE]` | Read / write sync state |
| `refresh [--json]` | Everything before picking an item, in one call: script syncs, assisted candidates saved to a file outside the project, default order, save, row numbers. Prints a few short lines: what changed, drift, and what's left for the agent to collect (`gmail: 3 to judge → <file>`, `phone-form: read <url>`) |
| `next [N]` | Row N of the list as it is now, as a short text block; without N, the first open row not booked for a later date. Records the row numbers |

Exit codes: `0` ok, `1` bad input or failed action, `2` no `.todo.json` found, `3` list file format
error. Errors go to stderr as `{"error": "…"}`.
