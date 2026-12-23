# Integrations

Every integration the `todo` plugin supports. Each runs for a project only when that project's
`.todo.json` enables it **and** its credentials are present. Credentials live in an env file in the
project (gitignored); `.todo.json` holds only the file's path.

| Integration | Kind | Mode | Credentials | Settings |
|---|---|---|---|---|
| [Trello](#trello) | mirror | script | `TRELLO_API_KEY`, `TRELLO_TOKEN` | `boards`, `lists`, `done_lists` |
| [Gmail](#gmail) | capture | agent (connector) or assisted | — (the session's Gmail connector), or `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN` | `query`, `lookback_days`, `max`, `ignore` |
| [iCloud](#icloud) | capture | assisted | `ICLOUD_ADDRESS`, `ICLOUD_APP_PASSWORD` (+ optional `ICLOUD_USER`) | `lookback_days`, `max`, `ignore` |
| [Zoho](#zoho) | capture | assisted | `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REFRESH_TOKEN` (+ optional `ZOHO_ACCOUNTS_SERVER`) | `lookback_days`, `max`, `ignore` |
| [Linear](#linear) | mirror | script | `LINEAR_API_KEY` | `states`, `team`, `done_states` |
| [Slack](#slack) | capture | agent | — (the session's Slack connector) | `user_id`, `ignore` |
| [Phone form](#phone-form) | capture | agent | — (the session's Claude account) | `forms` |

Settings common to every integration: `enabled`, `credentials` (one env file, or a list of them
merged in order, later files winning), and for mirrors `report_done_drift` (default `true`; an
integration's spec can default it to `false`).

**More than one account.** Gmail, iCloud, Zoho, Trello and Linear can run once per account. Each
extra account is its own entry, named freely and marked with the built-in it's an account of:

```
todo.py connect zoho-sales --type zoho --credentials integrations/zoho.env --credentials integrations/zoho-sales.env
```

```json
"zoho-sales": {"type": "zoho", "enabled": true,
               "credentials": ["integrations/zoho.env", "integrations/zoho-sales.env"]}
```

It shows as **Zoho (sales)** (or its `label` setting), its items carry `zoho-sales:<id>`, and it has
its own state (`last_checked`). An extra Gmail account always uses a credential file.

---

## Trello

Mirrors cards from chosen boards.

| Setting | Meaning | Default |
|---|---|---|
| `boards` | Board ids to read | — (required) |
| `lists` | List names whose open cards are to-dos | To do, Todo, To Do, Doing, Review |
| `done_lists` | List names that mean done | Done |

- A card in `lists` is an open item; in `done_lists`, or with its due date marked complete, it's done.
  Other lists (e.g. Backlog) are ignored.
- Due dates are stored in UTC by Trello and converted to the local calendar date.
- Archived cards aren't fetched: an item whose card was archived is reported as drift.
- Item: card name as title, `[Trello · <board> · <list>]` and the card's short URL as details.
- Keys: https://trello.com/app-key (API key + a manually generated token).

## Gmail

Captures emails that ask for action. The agent decides which emails are real to-dos (bills,
documents to send, appointments, replies someone is waiting for, statuses that need action) and
rewrites the title as the action. Two ways to read Gmail:

- **Through the connector (agent mode)** — the default: `/todo:connect gmail` with no credential
  file. The agent reads Gmail through the session's Gmail connector (e.g. the claude.ai Gmail app);
  `/todo:connect gmail` verifies it with one read-only search. No OAuth client needed.
- **With a credential file (assisted mode):** `/todo:connect gmail --credentials <path>`. The script
  fetches candidates (`todo.py candidates gmail`) with an OAuth client and a refresh token.

| Setting | Meaning | Default |
|---|---|---|
| `query` | Gmail search for candidates | `in:inbox -category:promotions -category:social -from:me` |
| `lookback_days` | First run only: how far back to look | 3 |
| `max` | Assisted mode: max emails per run; more than that is an error, so nothing is skipped | 200 |
| `ignore` | Plain-text kinds of email never to add (optional list) | — |

- One candidate per thread; threads already on the list are skipped.
- State: `last_checked` (unix seconds), written by the agent after each ingest.
- Credentials (assisted mode only): an OAuth client plus a refresh token with the Gmail read-only
  scope. Remove `credentials` from the gmail entry in `.todo.json` to switch to the connector.

## Email inboxes in general

Gmail, iCloud and Zoho are judged the same way: the candidates are inbox emails newer than
`last_checked`, one per conversation, without your own messages or conversations already on the
list; the agent keeps only those that ask for action and rewrites the title as the action. Each item
gets a `[<Gmail|iCloud|Zoho> · <sender> · MM-DD]` detail line. Nothing in the mailbox changes:
nothing is marked read, moved, labelled or sent.

## iCloud

Captures emails that ask for action from an iCloud Mail inbox, over IMAP (`imap.mail.me.com`).

| Setting | Meaning | Default |
|---|---|---|
| `lookback_days` | First run only: how far back to look | 3 |
| `max` | Max emails per run; more than that is an error, so nothing is skipped | 200 |
| `ignore` | Plain-text kinds of email never to add (optional list) | — |

- Credentials: `ICLOUD_ADDRESS` (the mail address), `ICLOUD_APP_PASSWORD` (an app-specific password
  from account.apple.com → Sign-In and Security; never the Apple ID password). `ICLOUD_USER` only
  when the IMAP login isn't the address; `ICLOUD_IMAP_HOST` to override the host.
- The inbox is opened read-only and messages are read with `BODY.PEEK`, so nothing is marked read.
- One candidate per conversation (the thread's first `Message-ID` is the item id). iCloud Mail has
  no per-message web link, so `url` is the iCloud Mail page.
- State: `last_checked` (unix seconds), written by the agent after each ingest.

## Zoho

Captures emails that ask for action from a Zoho Mail inbox, through the Zoho Mail REST API (the free
plan has no IMAP).

| Setting | Meaning | Default |
|---|---|---|
| `lookback_days` | First run only: how far back to look | 3 |
| `max` | Max emails per run; more than that is an error, so nothing is skipped | 200 |
| `ignore` | Plain-text kinds of email never to add (optional list) | — |

- **API client, once:** api-console.zoho.com → Add Client → Server-based Applications, redirect URI
  `http://localhost:8765/callback`. Put `ZOHO_CLIENT_ID` and `ZOHO_CLIENT_SECRET` in a client env
  file (gitignored).
- **Per mailbox:** `todo.py auth zoho --client <client file> --out <mailbox file>` opens the Zoho
  login (be logged in as that mailbox) and writes `ZOHO_REFRESH_TOKEN` and `ZOHO_ACCOUNTS_SERVER`.
  Scopes asked: `ZohoMail.messages.READ`, `ZohoMail.accounts.READ`, `ZohoMail.folders.READ`.
- Connect with both files: `--credentials <client file> --credentials <mailbox file>`. A second
  mailbox is another account (`zoho-sales --type zoho`) sharing the client file.
- The region comes from `ZOHO_ACCOUNTS_SERVER` (`accounts.zoho.eu` → `mail.zoho.eu`).
- Access tokens are cached for their hour in the system temp folder (Zoho limits how often a refresh
  token can mint one). HTTP goes through `curl` when it's installed, because some system Pythons
  can't complete the TLS handshake with Zoho's mail servers.
- State: `last_checked` (unix seconds), written by the agent after each ingest.

## Linear

Mirrors issues assigned to the API key's user.

| Setting | Meaning | Default |
|---|---|---|
| `states` | Workflow state names whose issues are to-dos | — (required) |
| `team` | Team key to limit to | all teams |
| `done_states` | State names that mean done | Done, Shipped, Canceled, Cancelled, Duplicate |

- Open issues in `states` become items titled `<ID> <title>`; issues that reached a done state in the
  last 30 days close their items.
- Linear priority maps to the list's: Urgent/High → 🔴, Medium → 🟡, Low → 🟢.
- Key: Linear → Settings → Security & access → Personal API keys.

## Slack

Captures DMs and mentions that ask you for something. **Agent mode:** the agent reads Slack through
the session's Slack connector; there's no credential file. `/todo:connect slack` verifies the
connector with one read-only call.

| Setting | Meaning |
|---|---|
| `user_id` | Your Slack user id (for `<@id>` mentions and to skip your own messages) |
| `ignore` | Plain-text kinds of asks never to add, e.g. "asks to ship QA-passed issues" |

- Counts: asks for a decision, an answer, a review, work or a date. FYIs, thanks and bot posts don't.
- Never closes or edits an item because of a later message.
- State: `last_checked` (Slack ts).

## Phone form

Captures to-dos added away from the computer, on a private claude.ai page (**To-do Inbox**). Id:
`phone-form`. **Agent mode:** the page's database is read through the session's `ArtifactData` tool,
so only a session on the Claude account that owns the page can read it.

**One form per Claude account.** The session's login (`claude auth status`) decides which form is
used: a personal session reads the personal form, a corporate session the corporate one, never each
other's. An account with no form switched on in the project is skipped. `connect` and `disconnect`
act on the session's account only, so each form is switched on and off separately.

| Setting | Meaning |
|---|---|
| `forms` | One entry per account: `{"<email>": {"url": "<page link>", "enabled": true}}`. `connect` writes it |
| `enabled` | True while any account's form is on |

- The page's source is [pages/phone-form.html](../pages/phone-form.html); `/todo:connect phone-form`
  publishes it. Its access rules let only the owner read or write.
- Fields: what needs doing (required), priority, due date, notes. The page is write-only:
  it never shows saved entries, and the message after saving never names the item. Once an entry is picked up, the list is the only copy.
- Each entry is one document in the `entries` collection: `kind` (`todo`), `form_version` (`1`),
  `title`, `priority` (`high`/`medium`/`low`/null), `due` (`YYYY-MM-DD`/null), `notes`,
  `submitted_at` (UTC), `tz_offset_min`.
- `todo.py ingest phone-form <folder>` turns the saved entries into items: title as written, notes as
  details. One unreadable entry stops the run.
- Entries are deleted from the form only after the list is saved (and pushed, where the project
  pushes). An entry that stays on the form isn't added twice.

The step-by-step the agent follows for the email inboxes, Slack and the phone form is in
[references/agent-sync.md](../references/agent-sync.md).

## Custom integrations

Built-in integrations are public services only. For a tool of your own (an internal app, a
company's private API), write a **custom integration**: a module that lives in the project that
uses it, never in the plugin.

```python
# <project>/integrations/todo/team_board.py
SPEC = {
    "label": "Team Board",                      # the name the table shows
    "description": "Team Board to-dos you own",
    "kind": "mirror",                           # mirror | capture
    "mode": "script",                           # script | assisted
    "credential_keys": ["BOARD_URL", "BOARD_TOKEN"],
    "settings": {"owner": "whose to-dos to read"},
    "done_drift_default": True,                 # optional
}

def account(creds): ...          # the user the credentials belong to
def test(cfg, creds): ...        # one cheap read-only call
def fetch(cfg, creds, state): ...  # external items, shape below
```

Connect it once; the path is saved in `.todo.json`:

```
todo.py connect team-board --custom integrations/todo/team_board.py \
    --credentials integrations/board.env --set owner=me
```

```json
"team-board": {"custom": "integrations/todo/team_board.py", "enabled": true,
               "credentials": "integrations/board.env", "owner": "me"}
```

From then on it behaves like a built-in one: `/todo:connect` lists it (Type: **custom**), sync and
merge treat it the same, and items carry `team-board:<id>` as their source. Rules:

- Item shape and merge semantics are the same as built-in adapters ([development](development.md)).
- The id can't be a built-in integration's id.
- A custom module that's missing or broken is reported as a warning and left out; the others still
  run.
- Agent mode isn't supported for custom integrations yet.

