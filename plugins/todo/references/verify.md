# Verifying items against their sources

The person shouldn't have to remember what is done. On every `/todo:list` (and the sync that
`/todo:next` runs), check the items that can be checked, close the ones that are clearly done, and
say what changed. Read-only everywhere except the list itself.

## Which items

From `TODO list --json` (open and waiting items), check an item when any of these hold:

- it has a `source` that `TODO sync` doesn't already settle: capture sources (`gmail:…`,
  `slack:…`, `phone-form:…`), and any mirror item `sync` reported as `drift`;
- it's **waiting** (`status: waiting`): the thing it waits on may have arrived;
- a detail says how to check it (e.g. `Check: search Gmail for …`), or holds a link to a page,
  thread, issue or PR.

Skip the rest: an item with nothing to check stays as it is. Check each item once per run, cheapest
look first (one search or one read), and stop at the first clear answer.

## How to check

| Where | What counts as an update |
|---|---|
| Gmail (the integration's credentials, or the project's own Gmail tool) | A reply in the thread, or a new email from the same sender or company about the same thing (confirmation, approval, "updated", "shipped", "received") |
| Slack | A reply in the thread or DM since the ask, by the person or the asker, that settles it ("done", "sent", "merged", a link to the result) |
| Trello, Linear, custom mirrors, GitHub | The card, issue or PR state (Done / closed / merged), or a comment that settles it |
| A link in the details | What the page says now |
| The project's own instructions | Anything they name for that kind of item (calendar, logs, documents) |

Use whichever tool the session has for that source; if none can reach it, skip the item silently.

## What to do with the answer

| Finding | Action |
|---|---|
| Clearly done (the source says so) | `TODO -q set <id> --detail "Done <date>: <evidence, one line>"`, then `TODO -q done <id>`. Report it. Never touch the source itself (closing a card or issue still needs the person's go, from `/todo:next`) |
| Moved forward but not done | `TODO -q set <id> --detail "<date>: <what changed>"`. Report it |
| Waiting, and what it waited on arrived | `TODO unwait <id>` with a detail saying what arrived. Report it |
| Waiting, nothing yet, chase date not reached | Say nothing: it stays at the bottom |
| Back from waiting (`order` resurfaced it on its chase date), nothing yet | Leave it Open as the chase; `/todo:next` decides whether to chase or wait again (+5 days). Report it: "#7 is due for a chase" |
| Unclear | Leave it. Mention it only if it looks done ("#4 may be done: <why>") |
| Nothing new | Say nothing |

Private items (the project's rules may say which) are reported by row number only outside the chat.

## Report

In the closing line of `/todo:list`, after the sync summary: `Checked: closed "Hercules insurance"
(IMCovered confirmed); #6 moved forward (reply from X); #9 may be done`. Closed items are named by a
short title (they leave the table); the rest by the row number in the table just shown. Nothing
changed → leave the part out.
