# Gmail

Source id: `gmail:<thread id>`. URL: the thread's link.

## Find

Search threads after the day before `since` (Gmail date filters work by whole days) that carry
meeting notes:

- notes sent by a meeting tool (auto-generated notes or recaps, often with a subject starting
  "Notes:", "Meeting notes", "Recap", "Summary of");
- recaps people send after a meeting ("notes from today's …", "recap", "minutes", "follow-up from").

Example query: `after:<YYYY/MM/DD> (subject:notes OR subject:recap OR subject:minutes OR
subject:"follow-up") -category:promotions`. Then judge each thread: a newsletter, an invite or a
calendar notification is not meeting notes.

## Read

Read the whole thread. The meeting's title and date come from the content (the subject without
"Notes:" and similar prefixes, the date the email names), not the send time. When the email links
to a notes doc in Drive, keep the email as the source and put the doc's link in `notes`; if the
Drive source imports that doc too, both merge into one note.
