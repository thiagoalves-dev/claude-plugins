# weekly-planning

Plan a week in one conversation: Claude reads your calendars, your to-do list and your Trello
cards for that week, follows your project's own planning instructions, proposes work blocks in the
free gaps and the to-dos for each day, and creates the calendar events only after your go.

| Command | What it does |
|---|---|
| `/weekly-planning:run [date]` | Plan next week (or pick a later one). Asks the work hours per day, pre-selected from the settings |
| `/weekly-planning:config` | Settings and the project's planning instructions |

## How a run goes

1. **Week:** next week by default; you can pick any later week (or pass a date in it), and on a
   Monday the week that starts that day.
2. **Hours and days:** "Work hours per day?" comes pre-selected with `work_hours_per_day`; workdays
   with `workdays`. Change them for this week only.
3. **Sources** (each can be turned off):
   - **calendar** — every calendar on every account the session's calendar connector has;
   - **todo** — overdue items, items due that week, high priority with no date, and waiting items
     whose chase date falls in the week (needs the [`todo`](../todo) plugin and a `.todo.json`);
   - **trello** — open cards due that week or overdue, on **every** list of the configured boards.
4. **Your instructions**, in order, e.g. "Check the journal entries of the last two weeks and list
   patterns to plan around".
5. **The draft:** the whole week as **one table** (all 7 days as columns, rows at the real times
   where something changes, one item per cell, new blocks in bold, a Total row), then **🧭 Insights** from your instructions, each with a change to the
   draft you can take or leave, then the to-dos and conflicts. You adjust; the table is redrawn
   until you say go. Work blocks only go in free gaps; events on `work_event_calendars` count
   toward the day's hours.
6. **On your go:** the blocks (and any to-dos you pick for their own slot) are checked for overlaps
   against every event, then created on `work_calendar`.

## Settings — `.weekly-planning.json`

One file per project, owned by the plugin: change it with `/weekly-planning:config` (or the
script's `set` / `instructions` commands), never by hand.

| Setting | Default | What it does |
|---|---|---|
| `work_hours_per_day` | `7` | The pre-selected answer to "work hours per day?" |
| `workdays` | `["mon", …, "fri"]` | Days that get work blocks |
| `day_window` | `09:00`–`18:00` | The part of the day blocks can go in |
| `day_windows` | `{}` | Per-day changes, e.g. `{"fri": {"start": "10:00", "end": "17:00"}}` |
| `timezone` | machine's zone | IANA name, e.g. `America/Chicago` |
| `calendars` | `"all"` | Calendars to read: `"all"` or a list of names |
| `work_calendar` | `""` | Where blocks are created (asked on the first run if empty) |
| `work_event_calendars` | `[]` | Events on these calendars count as work hours |
| `block_title` | `"Work"` | Title of the created blocks |
| `min_block_minutes` | `30` | Shorter gaps are skipped |
| `sources` | all on | `calendar`, `todo`, `trello` |
| `trello` | from `.todo.json` | `credentials` (env file with `TRELLO_API_KEY`, `TRELLO_TOKEN`) and `boards` |
| `instructions` | `[]` | The project's planning instructions, followed in order |
| `grid_groups` | `[]` | Titles shown as one item, e.g. `[{"titles": ["Breakfast", "Reading"], "label": "Breakfast · Reading"}]` |
| `grid_hours` | `{}` | Optional `start`/`end` limits for the draft table |
| `grid_hide` | `[]` | Event titles left out of the table (routine noise) |
| `grid_rename` | `{}` | Long title → short label in the table, e.g. `{"Client project": "Client"}` |
| `grid_totals` | `[]` | Titles summed in the Total row (empty = `block_title`) |

Development notes: [docs/development.md](docs/development.md).
