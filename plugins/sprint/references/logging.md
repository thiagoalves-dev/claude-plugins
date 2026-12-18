# Logging — the session's memory

The item file and STATUS.md are the only memory that survives a restart. Keeping them current is the
agent's job, every time, without being asked and without asking whether to log.

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`

## When to log

After every meaningful step on an item:

- the person's prompt was acted on (what was asked, what was done, what came out);
- feedback the person gave, and any change of direction it caused;
- a plan agreed, a decision made (`SPRINT decide`), a question asked or answered;
- a code change, a test run (pass/fail counts), a commit, push or PR (only on the person's go);
- a review comment received or answered, a status moved in the tool (only on the person's go).

Several small steps from one prompt can share one line. Never let a turn end with work unlogged.

Every `SPRINT check …` call logs itself. Work that a step creates (a finding, a failed run, a
follow-up) goes on the checklist as well as in the log: [checklist.md](checklist.md).

## How

```
SPRINT log <ID> "<what happened, past tense, with the result>" \
  --stopped "<where things stand now>" --next "<the next concrete step>" [--status "In progress"]
SPRINT decide <ID> "<the decision and its short why>"
SPRINT set <ID> --field "Worktree=<path>" --field "Branch=<name>" --field "PR=<url>"
```

- `log` is the moment the checklist must match where things stand: it refuses while open entries
  look finished (`SPRINT check reconcile <ID>`, see [checklist.md](checklist.md)); `--ack-open` only
  when they really are still open.
- `--stopped` and `--next` are what a new session reads first: make them specific enough to resume
  from cold ("test for the timeout written, failing as expected; next: the fix in the session config").
- Local statuses: Not started, In progress, Paused, In review, Blocked, Done, Dropped. Done is
  refused while the checklist has open entries (`--force` only on the person's say-so).
- **Attention** is set by sync (`SPRINT update`) when an item is no longer the person's or left the
  sprint; setting the item Paused, Dropped or Done clears it.
- The plan goes into the item's `## Plan` section, the requirements into `## Requirements` and the
  standards into `## Standards` (edit the file; keep the field table and headings). `## Checklist`
  is written only by `SPRINT check`.
- No personal data in logs: use the tool's ids, work-order ids, never customer names.
- The CLI rewrites STATUS.md and INDEX.md on every write. Never edit them by hand.

## Then save

Follow the project's own git rules for the sprint folder and `.sprint.json` (some projects commit
and push their own files after every change; others leave that to the person). These rules are
about the project holding the logs, never the work repo, whose commits need the person's go.
