# Changelog

## 0.2.1 — 2026-12-12

- The Total row counts events on `work_event_calendars` even when `grid_hide` leaves them out of the
  table (e.g. free/busy-only meetings).
- A work-calendar event that mostly overlaps one of the person's own events (a class, a doctor; at
  least half of it) is an out-of-office hold: it counts neither in the Total row nor toward the day's hours in `plan`.

## 0.2.0 — 2026-12-08

- The draft is one table for the whole week (new `grid` command): all 7 days as columns, rows at the
  real times where something changes on some day, one item per cell, conflicts as `⚠️ A + B`, new
  blocks in bold, a Total row. New settings `grid_groups`, `grid_hide`, `grid_rename`, `grid_totals`,
  `grid_hours`.
- What the project instructions find shows right under the table as a highlighted **🧭 Insights**
  section, each item a concrete change to the draft; the table is redrawn after each round of
  changes until the go.
- On a Monday, `weeks` also offers the week that starts that day.

## 0.1.0 — 2026-12-04

- First version: `/weekly-planning:run` plans next week or a later one the person picks, with the
  work hours per day pre-selected from the settings. Reads every calendar (session connector), the
  `todo` list and Trello cards due that week on every list, follows the project's planning
  instructions, proposes work blocks in the free gaps, and creates events only after a go and an
  overlap check. `/weekly-planning:config` manages `.weekly-planning.json` (settings +
  instructions).
