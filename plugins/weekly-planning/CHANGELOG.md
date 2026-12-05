# Changelog

## 0.1.0 — 2026-12-04

- First version: `/weekly-planning:run` plans next week or a later one the person picks, with the
  work hours per day pre-selected from the settings. Reads every calendar (session connector), the
  `todo` list and Trello cards due that week on every list, follows the project's planning
  instructions, proposes work blocks in the free gaps, and creates events only after a go and an
  overlap check. `/weekly-planning:config` manages `.weekly-planning.json` (settings +
  instructions).
