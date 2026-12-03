# Google Drive

Source id: `drive:<file id>`. URL: the file's web link.

## Find

Search Google Docs created or modified on or after `since` whose name looks like meeting notes:

- auto-generated notes and transcripts (e.g. names containing "Notes by Gemini", "Transcript",
  "Meeting notes", or `<meeting title> - <date> - Notes`);
- docs named after a meeting with "notes", "minutes", "recap" or "summary" in the title.

With the Drive connector: a files search with `modifiedTime >= '<since>'` and
`mimeType = 'application/vnd.google-apps.document'` plus the name filters above
(`name contains 'Notes'` or `name contains 'Transcript'`…). A doc the person only has a link to
counts too when it shows up in the search.

## Read

Read the document's text. Take the meeting's title and date from the document (its heading or
name), not from the file's dates. Auto-generated notes usually have Summary, Details / Decisions
and Suggested next steps / Action items sections: map them to `summary`, `decisions` and
`action_items`. A separate transcript doc for the same meeting is the `transcript` link of that
meeting (add it as its own source; it merges into the same note).
