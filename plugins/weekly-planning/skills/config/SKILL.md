---
description: Set up or change this project's weekly planning — work hours per day (the pre-selected answer in /weekly-planning:run), workdays and daily windows, timezone, which calendars to read and where blocks go, the sources (calendar, to-do list, Trello) and the project's own planning instructions (e.g. "check the journal for patterns before planning"). Use when the person runs /weekly-planning:config, says "change my planning hours", "add a planning instruction", "set up weekly planning".
argument-hint: "[what to change, e.g. 'add instruction: …' or 'hours 6']"
allowed-tools: Bash Read AskUserQuestion
---

# weekly-planning:config — settings and planning instructions

`WP = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/weekly_planning.py" -C <project root>` (the session's
primary working directory unless the person named another project).

Every setting and instruction lives in one file the plugin owns, `.weekly-planning.json` at the
project root. Change it only through `WP set` and `WP instructions`; never edit it by hand.

1. `WP config` — creates the file with defaults on the first run (Trello credentials and boards
   are copied from `.todo.json` when the project has one): say so in one line.
2. **The person said what to change** (in the arguments or the message) → do just that:
   - a setting: `WP set <key> <value>` (JSON values: `WP set workdays '["mon","tue","wed","thu"]'`,
     `WP set day_windows '{"fri": {"start": "10:00", "end": "19:00"}}'`,
     `WP set sources '{"calendar": true, "todo": true, "trello": false}'`);
   - an instruction: `WP instructions add "<text>"` or `WP instructions remove <n>`.
3. **Nothing named** (or the first run) → show the settings as one table (setting · value · what it
   does) and the numbered instructions, then ask what to change. On a first run, walk through
   these one AskUserQuestion at a time: work hours per day, workdays, the daily window (and
   per-day changes), timezone, the calendar for new blocks (list the calendars through the
   calendar connector to offer the names), the calendars whose events count as work hours
   (`work_event_calendars`), and the sources to use.
5. **The draft table** (`WP grid`): `grid_groups` (titles shown as one item, e.g. Breakfast +
   Reading), `grid_hide` (titles left out, e.g. busy holds), `grid_rename` (long title → short
   label), `grid_totals` (titles summed in the Total row; default `block_title`) and the optional
   `grid_hours` limits.
4. **Instructions** are plain text the planning run follows in order. Keep each one a single,
   self-contained ask ("Read utils/schedule.md and follow its rules", "Check the journal entries
   of the last two weeks and list patterns to plan around"). Paths are relative to the project.

Close with one line: what changed (or "no changes"), then `✅`.
