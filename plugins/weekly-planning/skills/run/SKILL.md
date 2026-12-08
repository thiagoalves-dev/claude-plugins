---
description: Plan a week — next week by default, or a later one the person picks. Asks the work hours per day (pre-selected from the settings), reads every calendar, the to-do list and Trello for that week, follows the project's own planning instructions, proposes work blocks in the free gaps and to-dos per day, and creates the calendar events only after the person's go. Use when the person runs /weekly-planning:run, says "plan my week", "plan next week", "let's do the weekly planning".
argument-hint: "[YYYY-MM-DD of a day in the week to plan]"
allowed-tools: Bash Read Write AskUserQuestion
---

# weekly-planning:run — plan one week

`WP = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/weekly_planning.py" -C <project root>` (the session's
primary working directory unless the person named another project).

Nothing is created, moved or sent until the person says go on the final plan (step 7).

1. **Settings:** `WP config --show`. No `.weekly-planning.json` → say so in one line and suggest
   `/weekly-planning:config`; stop.
2. **Which week:** a date in the arguments → that week. Otherwise `WP weeks --count 4` and ask with
   AskUserQuestion: next week first, marked "(Recommended)", then the later weeks; on a Monday the
   list also has this week (`n: 0`), offered after next week. A past week is
   refused by `WP week`.
3. **Hours and days:** one AskUserQuestion with two questions:
   - "Work hours per day?" — options: the configured `work_hours_per_day` first, marked
     "(Recommended)", then one hour less and one hour more (the person can type another);
   - "Workdays?" (multiSelect) — the configured `workdays` listed first.
4. **Read the sources** that are on in `sources` (skip one that's off; say which were skipped):
   - **calendar** — through the session's calendar connector (tools whose names contain
     `calendar`). List the calendars first and read **every** calendar (`calendars: "all"`), or the
     ones listed, on every account the connector has, for the week's 7 days. Write all events as
     one JSON list (format in the script's docstring: `summary`, `calendar`, `start`, `end`,
     `all_day`, `transparent`) to the session's scratchpad. No calendar connector → say so and
     plan without blocks.
   - **todo** — `WP todo --start <monday>`: overdue, due this week, high priority with no date,
     waiting items whose chase date falls in the week.
   - **trello** — `WP trello --start <monday>`: cards due this week or overdue, on every list.
5. **Project instructions:** follow every entry of `instructions` (in `WP config --show`), in
   order. They may ask you to read files, look for patterns (e.g. in a journal), apply rules or add
   fixed items. Read-only, like everything before step 7. What each one found goes in the
   **🧭 Insights** section of the draft (step 6), each with the change to the draft it suggests.
6. **Draft:** `WP plan <events file> --start <monday> --hours <H> --workdays <days>` gives each
   workday's events, free gaps, proposed work blocks (`blocks`) and any shortfall (`short_h`).
   Adjust the blocks to what the instructions say (e.g. a lunch hour, no blocks before a given
   time) and write them to a blocks file. Then show the draft, in this order:
   1. **The week, as one table:** `WP grid <events file> --start <monday> --blocks <blocks file>`
      and print its `markdown` exactly as it comes (a real Markdown table, never inside a code
      block). All 7 days as columns; rows are real time ranges that start a new row only where
      something changes on some day; **one item per cell** (only `grid_groups` pairs share one);
      empty cells "—"; times nobody planned get no row; new blocks in **bold**; a **Total** row.
      Two things at once show as "⚠️ A + B": list them under Conflicts. This table is the only way
      the draft is drawn: no per-day tables, no other layouts.
   2. **🧭 Insights**, right under the table and clearly highlighted (its own `###` heading, named
      after its source, e.g. "🧭 Journal Insights"): a numbered list, each item one pattern → one
      concrete change to the draft ("move Tuesday's Client block to Saturday"), so the person can take
      or leave each one.
   3. **To-dos for the week** by day (overdue and due items on their day or the first workday, plus
      Trello cards), each with its source; then **Conflicts** (days short of hours, items with no room).
   Then ask which insight changes to apply and what else to adjust. Apply the changes, re-run
   `WP grid` and show the table again until the person says go. Separately (numbered list): which
   to-dos get their own calendar slot?
7. **On the go:** write the final blocks (work blocks plus any approved to-do slots, each with
   `start`, `end`, `title`) to a file and run `WP check <blocks file> <events file>`. Any overlap →
   fix it and check again; never create an overlapping block. Then create each event with the
   calendar connector on `work_calendar` (to-do slots too, unless the person names another
   calendar). `work_calendar` empty → ask once which calendar and save it with
   `WP set work_calendar "<name>"`. Read the week back from the connector and run `WP check`
   against the other events once more.
8. **Save** as the project's git rules say (a log of the plan, if the project keeps one).

Close with one line: the week, blocks created per day (hours), to-do slots created, sources
skipped and why, then `✅`.
