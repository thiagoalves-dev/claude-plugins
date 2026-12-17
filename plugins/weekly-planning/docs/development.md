# weekly-planning — development

```
scripts/weekly_planning.py     stdlib CLI: settings, instructions, weeks, plan, map, check, todo, trello, backlog
skills/run/SKILL.md            /weekly-planning:run
skills/config/SKILL.md         /weekly-planning:config
tests/test_weekly_planning.py  python3 -m unittest discover -s plugins/weekly-planning/tests
```

**Split of work.** The agent reads the calendar through the session's connector (no calendar
credentials in the plugin), asks the questions and applies the project's instructions. The script
does everything that has one right answer: week dates, windows, free gaps, block filling, the
overlap check, to-do grouping and Trello filtering.

**Blocks.** For each workday: events inside the window (all-day and transparent ones ignored) are
merged into busy spans; events on `work_event_calendars` count toward the day's hours; the rest of
the hours fill the free gaps from the earliest, skipping gaps shorter than `min_block_minutes`.
`short_h` is what didn't fit. Event times may carry any offset; they're converted to `timezone`.

**Hours per day.** Every run starts from `work_hours_per_day` (default 8); `--day-hours tue=6,…`
changes single days in `plan` and `map`.

**Map.** `map` runs `plan` (or takes the final blocks with `--blocks`) and, for each day with a
window in `map_windows` (empty = the workdays' `day_window`s), subtracts every busy event and every
block from the window; free ranges shorter than `min_free_minutes` are dropped. Workdays also get
`work_h`: blocks plus non-out-of-office events on `work_event_calendars`, merged so a meeting inside
a block counts once, against `work_target_h`. All-day events are listed per day so holidays show
up. The output is JSON; the skill turns it into prose (no table).

**Out of office.** A work-calendar event at least half inside one of the person's own events (a
class, a doctor) is a hold, not work: it counts neither in `plan` nor in `map`.

**To-do list.** `todo` runs the `todo` plugin's `todo.py list --json`: a sibling checkout
(`plugins/todo`), else the newest copy in the plugin cache (`$CLAUDE_CONFIG_DIR` or `~/.claude`),
else `WEEKLY_PLANNING_TODO`.

**Trello.** Read-only REST calls with the configured env file; all lists of each board, open cards
whose due date is on or before the week's Sunday and not marked complete.

**Backlog review.** `backlog` runs only when `.todo.json` has Trello on and `backlog_review` > 0.
It lists every open board the token can open (`members/me/boards`), keeps those with a list named
`Backlog` (case-insensitive), and sorts their cards by `dateLastActivity`, oldest first. Parked cards
(`.weekly-planning-backlog.json`) are skipped until their `until` date (`null` = parked until the person says otherwise), then come
back with `park_ended`. `backlog-act` is the only Trello write in the plugin: a comment (park, keep), `due` or
`idList` (do: the board's first list named "To do"/"Todo"), or `closed` (archive). Park refuses an
empty reason. A comment updates the card's activity, so a kept card goes to the end of the line.

**Testing.** `WEEKLY_PLANNING_TODAY=YYYY-MM-DD` fixes "today"; `trello_week(..., fetch=)`, `backlog_review(..., fetch=)`
and `backlog_act(..., fetch=, send=)` take fakes.
