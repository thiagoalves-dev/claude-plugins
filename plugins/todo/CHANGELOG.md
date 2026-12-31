# Changelog

## 0.12.0 — 2026-12-31

- **Booked items.** A new `🗓️ date` token says the item's work already has a slot (a calendar
  block). `todo.py set|add --booked D|none` sets it. `todo.py next` (no row number) and `refresh`
  pass over open rows booked for a later date and name them; they come up again on their booked
  day. Asking for a row by number still shows it. The table marks them `· 🗓️ MM-DD`.
- **`/todo:next` books by itself.** When its check finds a future calendar event for the item, it
  records the booked date and moves on to the next row instead of asking whether to work on it
  before the slot. `references/next-actions.md` gets a **Booked** action for when the person says
  it's already scheduled.

## 0.11.0 — 2026-12-23

- **`/todo:list` runs in the background.** It's a forked skill now (`context: fork`,
  `background: true`): a subagent does the refresh, the judging, the checks and the save, and the
  session shows only the finished table and closing line. No more tool calls and file diffs in the
  conversation while it works.
- **`/todo:next` checks in the background.** Picking the item and the read-only homework run in a
  subagent that returns the four-part block; the action you choose runs in the main session, from
  the new `references/next-actions.md`.
- `/todo:new`, `/todo:rules` and `/todo:connect` stay inline: they ask questions, which a background
  subagent can't.

## 0.10.0 — 2026-12-23

- **iCloud and Zoho inboxes.** Two new built-in integrations, judged like Gmail (assisted: the script
  fetches new inbox emails, the agent keeps the ones that ask for action):
  - **`icloud`** reads iCloud Mail over IMAP with an app-specific password, read-only (`BODY.PEEK`,
    nothing marked read).
  - **`zoho`** reads Zoho Mail through its REST API, so it works on the free plan (no IMAP).
    `todo.py auth zoho` runs the one-time browser login per mailbox. Access tokens are cached for
    their hour; HTTP goes through `curl` when present (some system Pythons fail Zoho's TLS).
- **More than one account per integration.** Gmail, iCloud, Zoho, Trello and Linear can run once
  per account: `todo.py connect zoho-sales --type zoho …` adds an entry with its own credentials,
  settings and `last_checked`; it shows as `Zoho (sales)` and its items carry `zoho-sales:<id>`.
- **`credentials` can list several env files**, merged in order (a shared client file plus each
  mailbox's token file). `connect` takes `--credentials` more than once.
- `references/agent-sync.md`: the gmail section is now "email inboxes", shared by all three.

## 0.9.0 — 2026-12-09

- **Quieter sessions.** `/todo:list` and `/todo:next` now take about two short tool calls before
  showing anything, instead of five or six with long JSON:
  - **`refresh`** does everything before picking an item in one call: script syncs, the candidates
    of assisted integrations (saved to a file outside the project), default order, save and row
    numbers. It prints a few short lines, including what's left for the agent to collect.
  - **`next [N]`** prints row N (default 1) as a short text block.
  - **`-q`** (global) prints one line instead of JSON for any change: `added #12 · row 3`, `done #12`.
- The skills chain the steps of an action in one call, use `-q` everywhere, and never open the list
  or state files (an opened file's diff is shown on every change).

## 0.8.1 — 2026-12-04

- **Mirror items follow their source's title and tag line.** Sync now updates an open mirror item's
  title and its `[Trello · Board · List]` (or `[Linear · State]`) detail line when they change in
  the source, e.g. a renamed card, a renamed board or a card moved to another list. Other details
  are kept. Before, only the due date was updated.

## 0.8.0 — 2026-12-02

- **Gmail through the connector.** `/todo:connect gmail` with no credential file now reads Gmail
  through the session's Gmail connector (agent mode): no OAuth client or refresh token. The steps
  are in `references/agent-sync.md` → gmail. Projects with a credential file keep the assisted
  path; remove `credentials` from the gmail entry to switch.
- Gmail gets an `ignore` setting (plain-text kinds of email never to add).
- `todo.py integrations` shows the mode a project actually runs (`agent` / `connector` for Gmail
  without a credential file); `candidates gmail` explains that it runs through the connector there.

## 0.7.0 — 2026-11-30

- **Waiting items stay out of the way until their chase date.** Every waiting item has one (its
  due date): `wait --until D`, default today + 5 days. Waiting rows are always at the bottom of the
  table, so `/todo:next` never picks them. When the date arrives, `order` (and every sync) moves the
  item back to Open with a detail saying what it waited on, and it comes up as overdue. `order` and
  `sync` report these as `resurfaced`.
- `/todo:next`: an item back from waiting with still no update and nothing to do is put back to
  waiting (+5 days) without being shown.
- **`snooze ID [--days N]`** delays an item: pushes its due date N days (default 5).
- `show_waiting_first` is gone (ignored if present): waiting rows always come last.

## 0.6.0 — 2026-11-30

- **Custom integrations:** a project plugs in its own tool (an internal app, a private API) with a
  module that lives in the project: `todo.py connect <name> --custom <path>`. It's listed, synced
  and merged like a built-in one. Format: `docs/integrations.md` → Custom integrations.
- `todo.py integrations` has a **Type** column (built-in / custom).
- Built-in integrations are public services only: the one integration for an internal tool was
  removed; a project that used it runs it as a custom integration (same id, so its items keep
  matching).

## 0.5.0 — 2026-11-26

- `/todo:list` (and the sync `/todo:next` runs) now **verifies items against their sources**: email
  and Slack threads, cards, issues, PRs, links in the details, and waiting items. Items the source
  shows as done are closed on the list with the evidence as a detail; moved-forward and waiting
  items get a note; the closing line says what changed. Sources themselves are never changed
  without a go. Steps in `references/verify.md`.
- A `Check: …` detail on an item tells the verify step how to check it.

## 0.4.0 — 2026-11-25

- The table's `#` column is the row number (1, 2, 3… in the list's order; sub-items 2.1, 2.2…), not
  the item id. `todo.py row N` finds the item at row N of the last table shown; `/todo:next` and
  `/todo:new` use row numbers. Item ids stay internal and stable.
- `/todo:next` with no argument takes row 1 and never skips a row.

## 0.3.0 — 2026-11-25

- New integration **Phone form** (capture, agent mode): add to-dos from a phone on a private
  claude.ai page (`pages/phone-form.html`); `/todo:list` and `/todo:next` import them, save the list,
  then clear them from the page.
- One form per Claude account: the session's login decides which is read, and each is switched on and off
  separately (`disconnect phone-form [--account EMAIL]`).
- `todo.py ingest phone-form <folder>` reads the saved entries, only for an account whose form is on.
- `/todo:next` with no id now also saves the list after syncing.

## 0.2.2 — 2026-11-24

- `/todo:connect` status shows the **account** each enabled integration is logged in to, and marks
  credentials the source refuses as `rejected`. The Kind and Available columns are gone.
- Integrations show their full name (the id stays the same). Commands accept either.
- **Fixed:** Gmail's default search found nothing in accounts without inbox tabs (`category:primary`),
  and more than 40 new emails lost the oldest ones. It now reads the inbox and every page.
- **Fixed:** the Slack steps now page through results, skip your own messages, include the day of
  the last check, and check the workspace first.

## 0.2.1 — 2026-11-24

- Titles may contain bold and italics (`**A → **B** ✓**`, `**X *(note)***`): the title runs to the
  last `**` on the line. Found migrating a long-lived list.

## 0.2.0 — 2026-11-24

- Integrations: **Linear** (mirror) and **Slack** (capture, agent mode) join Trello and Gmail,
  plus a mirror for an internal tool (removed in 0.6.0).
- **Trello** (mirror): cards from chosen boards/lists; UTC due dates become local dates.
- **Gmail** (capture) and the new **assisted** mode: `todo.py candidates` fetches, the agent judges,
  `todo.py ingest` merges.
- Sub-items nest to any depth (`#7.5.1`).
- `report_done_drift` setting for mirrors (an integration can default it to off).
- `ignore` setting for agent-collected sources (plain-text kinds of asks never to add).
- Docs: full README, integrations reference, development guide.

## 0.1.0 — 2026-11-24

- Core CLI `scripts/todo.py`: list format v1 (Open / Waiting / Done, stable ids, priority, due,
  pin, waiting note, source), default ordering, plain-text rules, integration registry and merge.
- Skills: `/todo:list`, `/todo:next`, `/todo:new`, `/todo:connect`, `/todo:rules`.
