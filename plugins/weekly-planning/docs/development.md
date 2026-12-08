# weekly-planning — development

```
scripts/weekly_planning.py     stdlib CLI: settings, instructions, weeks, plan, grid, check, todo, trello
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

**Draft table.** `grid` turns the events plus the proposed blocks into one Markdown table, one
column per day. Titles are mapped first (`grid_groups` → one label, `grid_rename`), `grid_hide` drops
titles, and touching or overlapping pieces with the same label on a day join into one item ("Go to
gym" + "Gym"). Every start and end time becomes a cut; each slot between cuts is a row, rows with
nothing on any day are dropped, and consecutive identical rows merge. A cell holds one item; two
different things at once show as `⚠️ A + B`. The Total row sums, per day, the hours of each
`grid_totals` title; events on `work_event_calendars` count toward `block_title`, and overlaps inside
one title (a stand-up inside a work block) are counted once.

**To-do list.** `todo` runs the `todo` plugin's `todo.py list --json`: a sibling checkout
(`plugins/todo`), else the newest copy in the plugin cache (`$CLAUDE_CONFIG_DIR` or `~/.claude`),
else `WEEKLY_PLANNING_TODO`.

**Trello.** Read-only REST calls with the configured env file; all lists of each board, open cards
whose due date is on or before the week's Sunday and not marked complete.

**Testing.** `WEEKLY_PLANNING_TODAY=YYYY-MM-DD` fixes "today"; `trello_week(..., fetch=)` takes a
fake fetcher.
