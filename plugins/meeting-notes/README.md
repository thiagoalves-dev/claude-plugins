# meeting-notes

Your meeting notes, in one folder. Notes end up everywhere (an auto-generated doc in Drive, a recap
email, a message in Slack); `/meeting-notes:import` pulls them into the project as one Markdown file
per meeting, so the assistant can find and use them.

- **One command, no arguments:** `/meeting-notes:import` reads every source the session has a
  connector for (Google Drive, Gmail, Slack), from where it stopped last time.
- **One file per meeting:** `meeting-notes/<date>-<slug>.md` with front matter (title, date, time,
  attendees, sources with links) and Summary, Decisions, Action items, Transcript and Notes.
- **No duplicates:** each source id is imported once, and the same meeting found in two places (the
  notes doc and the recap email) is merged into one file listing both sources.
- **`INDEX.md`:** newest first, one line per meeting: date, title, attendees, one-line summary.
- **Read-only** on every source.

## Install

```
/plugin install meeting-notes@thiago
/meeting-notes:import
```

The first run writes `.meeting-notes.json` with the defaults:

| Setting | Meaning | Default |
|---|---|---|
| `dir` | Folder for the notes and INDEX.md | `meeting-notes` |
| `lookback_days` | First run of a source: how far back to look | 7 |
| `sources` | Which sources to read | `{"gmail": true, "drive": true, "slack": true}` |
| `ignore` | Titles containing any of these are skipped (e.g. `"1:1"`) | `[]` |
| `meetings_dir` | Link each note to a matching `<date>-<slug>.md` in this folder (your own meeting files) | — |
| `todo` | Offer your action items to the [`todo`](../todo) plugin after an import | `false` |

`.meeting-notes-state.json` keeps each source's `last_checked`.

## A note file

```markdown
---
title: "Weekly sync"
date: "2026-12-02"
time: "10:00"
attendees: ["Sam", "Alex"]
sources: [{"id": "drive:1AbC", "url": "https://docs.google.com/…"}, {"id": "gmail:18c…", "url": "…"}]
---

# Weekly sync — 2026-12-02

## Summary
## Decisions
## Action items
- [ ] Sam: send the draft
## Transcript
## Notes
```

The front matter values are JSON, which is valid YAML.

## Development

`python3 -m unittest discover -s plugins/meeting-notes/tests` (standard library only). Design and
CLI: [docs/development.md](docs/development.md).
