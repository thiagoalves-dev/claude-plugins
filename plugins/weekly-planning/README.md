# weekly-planning

Plan a week in one conversation: Claude reads your calendars, your to-do list and your Trello
cards for that week, follows your project's own planning instructions, lays down your work hours,
shows the **Map** (the free time left, the to-dos that fit in it, insights and things to check) and
creates the calendar events only after your go.

| Command | What it does |
|---|---|
| `/weekly-planning:run [date]` | Plan next week (or pick a later one), starting from the configured work hours per day |
| `/weekly-planning:config` | Settings and the project's planning instructions |

## How a run goes

Look over the week's calendar yourself first (recurring items, one-offs); the run starts from the
calendar as it is. Seven steps:

1. **Setup:** the settings and the week — next week by default; any later week (or a date in it),
   and on a Monday the week that starts that day.
2. **Gather:** the sources (each can be turned off) and your instructions, in order:
   - **calendar** — every calendar on every account the session's calendar connector has;
   - **todo** — overdue items, items due that week, high priority with no date, and waiting items
     whose chase date falls in the week (needs the [`todo`](../todo) plugin and a `.todo.json`);
   - **trello** — open cards due that week or overdue, on **every** list of the configured boards;
   - **instructions**, e.g. "Check the journal entries of the last two weeks and list patterns to
     plan around".
3. **Anchor:** `work_hours_per_day` goes down on each workday as work blocks in the free gaps;
   events on `work_event_calendars` count toward the day's hours, except holds that sit on one of
   your own events (out of office).
4. **Map:** no table and no drawing of the week. What's left, in five parts: free time per day
   inside `map_windows` (and which days don't reach their work hours), the to-dos placed in that
   time (and what has no room), **🧭 Insights** from your instructions, and things on the calendar
   to check.
5. **Shape:** you change hours on some days, take insights, pick to-dos for their own slot; the
   Map is shown again until you say go.
6. **Commit:** the blocks and the picked to-do slots are checked for overlaps against every event,
   then created on `work_calendar`.
7. **Wrap:** saved and logged the way your project does it.

## Settings — `.weekly-planning.json`

One file per project, owned by the plugin: change it with `/weekly-planning:config` (or the
script's `set` / `instructions` commands), never by hand.

| Setting | Default | What it does |
|---|---|---|
| `work_hours_per_day` | `8` | Work hours every run starts from (changed per day in Shape) |
| `workdays` | `["mon", …, "fri"]` | Days that get work blocks |
| `day_window` | `09:00`–`18:00` | The part of the day work blocks can go in |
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
| `map_windows` | `{}` | Where the Map looks for free time, per day, e.g. `{"sat": {"start": "10:00", "end": "14:00"}}`; empty = the workdays' windows |
| `min_free_minutes` | `15` | Shorter free ranges are left out of the Map |

Development notes: [docs/development.md](docs/development.md).
