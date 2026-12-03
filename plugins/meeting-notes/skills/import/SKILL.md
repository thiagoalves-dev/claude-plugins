---
description: Import meeting notes into this project — find the notes written since the last run in every connected source (auto-generated notes docs and transcripts in Google Drive, notes and recap emails in Gmail, notes shared in Slack), write one Markdown file per meeting with front matter, merge a meeting found in two places, and keep an INDEX.md to search them. No arguments. Use when the person runs /meeting-notes:import, asks to "import my meeting notes", "pull in the notes from today's meetings", or needs notes from a past meeting that isn't in the folder yet.
allowed-tools: Bash Read Write
---

# meeting-notes:import — every meeting's notes, in one folder

`MN = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/meeting_notes.py" -C <project root>` (the session's
primary working directory unless the person named another project).

Read-only on every source: never send, reply, label, move, comment or mark anything read.

1. **Settings:** `MN config` (it creates `.meeting-notes.json` with defaults on the first run: say so
   in one line). The `sources` that are on are the ones to read.
2. **Connectors:** for each source that's on, check the session has its connector (tools whose
   names contain Gmail, Google Drive / Drive, Slack). Missing → skip that source and say which one
   in the final line. None at all → stop and say which connectors to add.
3. **Per source**, following [`references/sources/<source>.md`](../../references/sources/):
   - `MN since <source>` → the date to search from;
   - search for meeting notes since then, and for each candidate `MN seen <source>:<id>` (skip if
     seen);
   - read it in full and build one JSON per meeting: `title` (the meeting's name, without prefixes
     like "Notes:" or "Notes by …"), `date` (YYYY-MM-DD, the meeting's day, not the email's),
     `time` (HH:MM when known), `attendees` (names), `source`, `url`, `summary` (3–6 lines),
     `decisions`, `action_items` ("Owner: action"), `transcript` (link or short text), `notes`
     (anything else worth keeping). Only what the source says; unknown stays out. If a calendar
     connector is available and the time or attendees are missing, take them from the matching
     event (same day, similar title).
   - write it to a temp file in the scratchpad and `MN add <file>` → `created`, `merged` (the same
     meeting from another source) or `skipped`.
   - after the source is done (even with nothing new): `MN state <source> last_checked <today>`.
4. **Action items (only with `todo: true`):** collect the items `add` returned whose owner is the
   person, show them as a numbered list and offer to add them to the to-do list with the `todo`
   plugin (`/todo:new`); add only the ones the person picks.
5. **Save** as the project's git rules say (the notes folder, `.meeting-notes.json`,
   `.meeting-notes-state.json`).

Close with one line: how many meetings were created and merged per source, which sources were
skipped and why, and the INDEX link, then `✅` (or `➡️` the action items waiting for a go).
