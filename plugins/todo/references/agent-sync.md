# Syncing agent and assisted integrations

- **agent** mode: reached through tools in the session instead of a script (e.g. Slack, the phone form).
- **assisted** mode: the script fetches candidates with the project's credentials
  (`TODO candidates <name>`), and you judge which ones are real to-dos (e.g. Gmail with a
  credential file).
- Gmail with no credential file shows `mode: agent` in `TODO integrations --json`: read it through
  the session's Gmail connector (the gmail section below, "through the connector").
- iCloud and Zoho (and any extra mailbox, e.g. `zoho-sales` of type `zoho`) are always assisted:
  the email inboxes section below.

`TODO refresh` says which ones have something to collect (and, for assisted ones, where it saved
the candidates). For each, collect items as below, write the ones that count to a temp JSON file
(the session's scratchpad), and run `TODO -q ingest <name> <file>`. The merge rules (mirror vs capture) are applied
by the script, exactly as for script integrations.

Item shape: `{"id": "<stable external id>", "title": "...", "due": "YYYY-MM-DD"|null, "done": false,
"priority": null, "details": ["..."], "url": null}`.

If the integration's settings have an `ignore` list (plain text, e.g. "automated posts from
bots"), leave out every item that matches one of those descriptions.

Before ingesting a capture item, check the open list (`TODO list --json`): if an item already
covers the same ask (same issue, PR or topic), leave it out — and if the new message changes the
ask, add the new detail to that item with `TODO -q set <id> --detail "…"` instead.

## slack (capture)

Settings: `user_id` (the person's Slack user id).

1. `TODO state slack` → `last_checked` (unix ts). Missing → 24 hours ago.
2. Use whichever Slack search tool the session has (the claude.ai connector or a Slack MCP server).
   First check it's the right account: look up `user_id` and the workspace in a message link. Wrong
   workspace → stop and say so. Then two searches, newest first, from the day before `last_checked`
   (date filters leave out the day itself): `is:dm -from:me` (DMs and group DMs) and `<@USER_ID>`
   (mentions in channels). Follow the cursor until a page has nothing newer than `last_checked`;
   keep only messages with `ts > last_checked`. Read the thread when a hit is a reply.
3. Skip the person's own messages and automated posts (bots, integrations, recaps). People who post
   through an agent still count.
4. A message counts when it asks the person for something: a decision, an answer, a review, work,
   a date. FYIs and thanks don't.
5. Item: `id` = the message ts; `title` = the ask, short (issue ids with their titles);
   `details` = `["[Slack · <first name> · MM-DD] (<DM or #channel> HH:MMZ). <one line of context>"]`;
   `due` only when the message names a date ("today" → today).
6. After ingesting: `TODO -q state slack last_checked <newest ts processed>`.
7. Never close, edit or drop an item because of a Slack message — even when someone says it's
   resolved. Items close only when the person says so.

## gmail, icloud, zoho — email inboxes (capture)

Every mailbox entry works the same way; `<name>` is the entry's name (`gmail`, `icloud`, `zoho`, or
an extra account such as `zoho-sales`), and each keeps its own `last_checked`. iCloud and Zoho only
run assisted (step 1). Gmail has two ways to collect candidates, to collect candidates, picked by `TODO integrations --json` → the gmail row's `mode`.
Collect with **one** of them, then continue at step 2.

**Assisted** (a credential file is configured):

1. The candidates file `TODO refresh` named (`<name>: N to judge → <file>`; same JSON as `TODO
   candidates <name>`) → `candidates` (inbox emails since `last_checked`, one per conversation,
   your own messages and conversations already on the list left out) and `newest` (unix seconds).
   `0 to judge` → skip to step 4.

**Agent** (no credential file; the session's Gmail connector), in place of step 1:

- 1a. Check it's the right account: the connector's profile or a search result's recipient must be
  the account the project's rules allow. Wrong account → stop and say so.
- 1b. `TODO state gmail` → `last_checked` (unix seconds). Missing → now minus `lookback_days`
  (default 3) days.
- 1c. Search threads with the connector: the `query` setting (default
  `in:inbox -from:me -category:promotions -category:social`) plus `after:<YYYY/MM/DD of the day
  before last_checked>` (date filters work by whole days). Follow the page token until a page has
  nothing newer than `last_checked`; keep only threads whose newest message is newer. Leave out
  threads already on the list (`TODO list --json`, source `gmail:<thread id>`). `newest` = the
  newest message time seen, in unix seconds.

Then, for both:

2. An email counts when it asks the person to do something or carries a deadline: a bill or payment
   due, a form or document to send, an appointment to book or confirm, a reply someone is waiting
   for, a status that needs action (e.g. "your submission was rejected"). Newsletters, receipts,
   confirmations, marketing and FYIs don't, and neither do automated notifications (tool alerts,
   "X assigned you a ticket") unless they ask for something no other integration already captures.
   Leave out anything matching the `ignore` setting. Read the full email (the project's own mail
   tool or script) when the snippet isn't enough to tell.
3. Item: keep the candidate's `id` and `url` (through the Gmail connector: `id` = the thread id,
   `url` = the thread's `viewUrl`, detail line `[Gmail · <sender name> · MM-DD]`); rewrite `title`
   as the action ("Send the signed lease to Sam"), keep the `[<Gmail|iCloud|Zoho> · sender · MM-DD]`
   detail line, and set `due` when the email names a date.
4. After ingesting (even when nothing counted): `TODO -q state <name> last_checked <newest>`.
5. Never close or edit an item because of a later email; say what changed and let the person decide.
6. Read only: never send, reply, label, archive, trash or mark anything read.

## phone-form (capture)

One form per Claude account; a session only ever reads its own account's. Everything on the form was
added by the person as a to-do, so every entry counts: no judging, no rewriting.

1. **Account:** `session_form` in the `TODO integrations --json` row is the form of the account this
   session is on. `null` → that account has no form switched on here: skip, and never use another
   account's link. (`session_account: null` → say the account couldn't be told.)
2. `ArtifactData` (load it with ToolSearch if needed): `action: list`, `url` from `session_form`, `collection: entries`,
   `query: {limit: 1000}`, `out_dir:` a **new, empty** folder in the session's scratchpad. Follow
   `next_cursor` until there is none. Keep each entry's id and **version** from the result. An error
   isn't an empty form: report it.
3. No entries → done. Otherwise `TODO -q ingest phone-form <that folder>`. It stops without adding
   anything if an entry can't be read: say which one, and delete nothing. An entry that repeats an
   open item is still added; mention it ("#74 looks like #12").
4. **Save first:** follow the project's git rules for the list file (where the project commits and
   pushes its own files, that means pushed).
5. **Only then clear the form:** `ArtifactData` `batch` (up to 50 at a time) of
   `{op: delete, collection: entries, doc_id, if_version}` for exactly the entries ingested in
   step 3. If the save failed or a version changed, leave them: the next sync won't add them twice.
   Never delete an entry that wasn't ingested and saved.
