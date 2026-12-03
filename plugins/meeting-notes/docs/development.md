# Development

## Architecture

```
skills/import/SKILL.md            the import flow the agent runs
references/sources/<source>.md    how to find and read notes in one source (drive, gmail, slack)
scripts/meeting_notes.py          the CLI: settings, state, dedupe, merge, note files, INDEX.md
tests/test_meeting_notes.py       unit tests
```

### Design rules

- **Deterministic work lives in code; judgment lives in the skill.** Finding notes and deciding what
  a summary, decision or action item is belongs to the agent; file format, dedupe, merging and the
  index are Python (tested).
- **The CLI is the only writer of note files and INDEX.md.**
- **Sources are read through the session's connectors**, never with stored tokens, and never written to.
- **Standard library only**, Python 3.9+.

### Same meeting, two sources

`add` merges into an existing note when the date matches, the titles are similar (same slug, or
≥ 60% of the significant words shared, ignoring words like "notes" or "meeting"), and the times
don't differ. Lists (decisions, action items) gain the new entries; other sections keep what's there
and only fill empty ones.

## Adding a source

1. `references/sources/<name>.md`: source id format, how to find notes since a date, how to read one.
2. Add `<name>` to `DEFAULTS["sources"]` in `scripts/meeting_notes.py`.
3. Mention it in the skill's connector check and the README.
