---
description: Plan a week — next week by default, or a later one the person picks. Reads every calendar, the to-do list and Trello for that week, follows the project's own planning instructions, lays down the configured work hours per day, then shows the Map — the free time left, the to-dos that fit in it, insights, things to check and a few old Trello backlog cards to decide on — and creates the calendar events only after the person's go. Use when the person runs /weekly-planning:run, says "plan my week", "plan next week", "let's do the weekly planning".
argument-hint: "[YYYY-MM-DD of a day in the week to plan]"
allowed-tools: Bash Read Write AskUserQuestion
---

# weekly-planning:run — plan one week

`WP = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/weekly_planning.py" -C <project root>` (the session's
primary working directory unless the person named another project).

The person has already looked over the week's calendar (recurring items, one-offs) before starting.
The run's job is to show what time is left once work is in, and what to do with it. Seven steps,
named in this order: **Setup, Gather, Anchor, Map, Shape, Commit, Wrap**. Nothing is created,
moved or sent before Commit.

## 1. Setup

1. `WP config --show`. No `.weekly-planning.json` → say so in one line and suggest
   `/weekly-planning:config`; stop.
2. **Which week:** a date in the arguments → that week. Otherwise `WP weeks --count 4` and ask with
   AskUserQuestion: next week first, marked "(Recommended)", then the later weeks; on a Monday the
   list also has this week (`n: 0`), offered after next week. A past week is refused by `WP week`.

No question about hours: every run starts from `work_hours_per_day` on `workdays`. The person
changes hours in Shape, after seeing the Map.

## 2. Gather

Read the sources that are on in `sources` (skip one that's off; say which were skipped):

- **calendar** — through the session's calendar connector (tools whose names contain
  `calendar`). List the calendars first and read **every** calendar (`calendars: "all"`), or the
  ones listed, on every account the connector has, for the week's 7 days. Write all events as one
  JSON list (format in the script's docstring: `summary`, `calendar`, `start`, `end`, `all_day`,
  `transparent`) to the session's scratchpad. No calendar connector → say so and plan without
  blocks.
- **todo** — `WP todo --start <monday>`: overdue, due this week, high priority with no date,
  waiting items whose chase date falls in the week.
- **trello** — `WP trello --start <monday>`: cards due this week or overdue, on every list.
- **backlog** — `WP backlog`: the `backlog_review` cards with the oldest activity from the Backlog
  list of every board the Trello token can open (parked cards stay out until their date). Only when
  Trello is a to-do source; `available: false` → skip it and say why in Wrap.

Then follow every entry of `instructions` (in `WP config --show`), in order. They may ask you to
read files, look for patterns (e.g. in a journal), apply rules or add fixed items. Read-only.

## 3. Anchor

`WP plan <events file> --start <monday>` lays down `work_hours_per_day` on each workday:
each day's free gaps, proposed work blocks (`blocks`) and `short_h` when the hours don't fit. Adjust
the blocks to what the instructions say (e.g. one block running through meetings, no blocks before
a given time) and write them to a blocks file. The blocks are not shown on their own.

## 4. Map

`WP map <events file> --start <monday> --blocks <blocks file>` gives, per day, the free ranges
inside `map_windows` (`free`, `free_h`), the work hours each workday reaches (`work_h` against
`work_target_h`, `short_h`) and its all-day events; plus the week's totals.

Show the Map. **No tables and no drawing of the week** (no grid, no per-day agenda of
everything): the defaults that happen every week are noise here. In this order:

1. **Bold first line:** the week, the free time in total, and where most of it is.
2. **Free time** — one line per day with a window: the free ranges and their hours, plus a short
   note when something explains the day (an event that pushes work late, the day's all-day event).
   Then one line on work: every workday reaches its target, or which days don't and by how much,
   stated as a fact (the person decides in Shape whether to change hours; don't propose making
   them up).
3. **To-dos in that time** — each overdue or due item, Trello card and high-priority item placed
   in a free range that fits it ("Wed 18:00: <item> (due 12-27)"), then **No room:** what doesn't
   fit and why (too long, needs business hours, needs no slot).
4. **🧭 Insights** — what the instructions found, its own `###` heading named after the source
   (e.g. "🧭 Journal Insights"): a numbered list, each one pattern → one concrete change to the Map
   ("keep Monday evening free"), so the person can take or leave each one.
5. **Things to check** — numbered: anything on the calendar that looks off for this week (a work
   hold with none of the person's own events at that time, a holiday on a workday, a recurring
   event that may not apply), each with what it changes if it's wrong.
6. **From the backlog** — numbered, oldest first: the card, its board, how long since anything
   happened on it ("Fix the fence · Home · 9 months"), and for a parked card whose date has come,
   its reason. For each, one suggested decision:
   - **Do** — a date (it then shows up in a week's free time) or move to the board's to-do list;
   - **Park** — waiting for something specific; **only with the person's reason** in a few words
     (never invent one), and a date to look again (default 90 days; `--until never` when the person says
     it waits until they say so);
   - **Keep** — still wanted, no plan yet; goes back to the end of the line;
   - **Archive** — no longer wanted.
   The person answers per card ("1 do 12-20, 2 park saving money, 3 archive"). A card with no
   answer is left as it is.

Then ask what to change.

## 5. Shape

The person adjusts: fewer or more work hours on some days, insights to apply, which to-dos get
their own calendar slot. Hours per day → re-run `WP plan … --day-hours tue=6,thu=5` (and
`--workdays` if a workday is dropped), adjust the blocks again, then `WP map … --blocks …` and show
the whole Map again (all six parts). Repeat until the person says go.

## 6. Commit

Write the final blocks (work blocks plus the approved to-do slots, each with `start`, `end`,
`title`) to a file and run `WP check <blocks file> <events file>`. Any overlap → fix it and check
again; never create an overlapping block. Then create each event with the calendar connector on
`work_calendar` (to-do slots too, unless the person names another calendar). `work_calendar` empty
→ ask once which calendar and save it with `WP set work_calendar "<name>"`. Read the week back from
the connector and run `WP check` against the other events once more.

Then apply the backlog decisions the person gave, one call each:
`WP backlog-act <card id> do --due <date>` (or `do` alone to move it to the to-do list),
`keep`, `park --reason "<their words>" [--until <date>|never]`, `archive`. Parking without a reason is
refused. Nothing else on Trello changes.

## 7. Wrap

Save as the project's git rules say (a log of the plan, if the project keeps one).

Close with one line: the week, work blocks created per day (hours), to-do slots created, backlog
decisions applied (do · park · keep · archive), sources skipped and why, then `✅`.
