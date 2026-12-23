---
description: Set up this project's to-do list and connect or disconnect its integrations (Trello, Gmail, iCloud, Zoho, Linear, Slack, the phone form, plus the project's own custom integrations) — show what's supported and enabled, walk through credentials and settings, run a test call. Use when the person runs /todo:connect, asks to "connect Trello to my to-do", "stop pulling from Slack", or a todo command says the project has no .todo.json.
argument-hint: "[<integration> | disconnect <integration>]"
allowed-tools: Bash Read Write Edit AskUserQuestion
---

# todo:connect — integrations for this project

`TODO = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/todo.py" -C <project root>` (the session's primary
working directory unless the person named another project).

An integration feeds this project's list only when it is **enabled here and its credentials are
present**. Account-wide connectors (claude.ai Slack, Gmail, Linear) being available in the
session does not mean they belong to this project's list.

## No list yet

If `TODO list` says there's no `.todo.json`: ask where the list file should live (suggest
`todo.md` at the root, or the project's existing to-do file — if one exists in another format,
say it needs a one-time migration and offer to do it), then `TODO init --file <path>`.

## No argument — status

Print `TODO integrations` with exactly its columns (Integration, Type, Enabled, Credentials, Account)
and stop with one line on what can be connected. For an enabled row whose account is
`(session connector)` (e.g. Slack), look up the connected user with one read-only call and show the
email instead (no email available → `username @ workspace`); if it can't be read, say "not connected in this session". `rejected` means the
credentials are there but the source refused them: say which file to renew. Built-in integrations are public services; a private or internal tool is added as a custom
integration (below), never improvised.

## `connect <name>`

`<name>` is the integration's id or the name in the table.

1. `TODO integrations --json` → the row for `<name>`: `credential_keys`, `settings`, `mode`.
   `implemented: false` → it's listed but not built yet; stop.
2. **Credentials** (script mode): find where this project keeps credentials (its integrations or
   env folder, its docs). If a file there already has the keys, use its path. If not, tell the
   person exactly which keys to put in which file; never ask them to paste secrets into the chat,
   never print secret values, never write credentials into `.todo.json`.
3. **Settings:** ask for each setting in `settings` (one AskUserQuestion call, with choices read
   from the tool where possible — e.g. list the Trello boards and lists).
4. `TODO connect <name> --credentials <path> --set key=<json or text> …`. It runs a test call and
   enables the integration only if credentials are present.
5. **Agent mode** (e.g. Slack): no credential file; verify the connector with one read-only call,
   then `TODO connect <name> --set …`.
   **gmail:** use the session's Gmail connector unless the person asks for a credential file. Verify
   it with one read-only search (`in:inbox`, one result) and check the account is the one the
   project's rules allow; then `TODO connect gmail --set …` with no `--credentials`. Its row then
   shows `mode: agent`, `credentials: connector`. A credential file instead → steps 2–4 (assisted).
   **icloud:** an app-specific password (account.apple.com → Sign-In and Security → App-Specific
   Passwords), never the Apple ID password. Keys `ICLOUD_ADDRESS` (the mail address) and
   `ICLOUD_APP_PASSWORD`, plus `ICLOUD_USER` only when the IMAP login differs. Steps 2–4.
   **zoho:** the free plan has no IMAP, so it uses the REST API. Once per project: an API client at
   api-console.zoho.com (Server-based application, redirect `http://localhost:8765/callback`) with
   `ZOHO_CLIENT_ID` and `ZOHO_CLIENT_SECRET` in a client env file. Then, per mailbox, the person runs
   `! python3 ${CLAUDE_PLUGIN_ROOT}/scripts/todo.py auth zoho --client <client file> --out <mailbox
   file>` logged in to Zoho in the browser as that mailbox (it opens the login and writes
   `ZOHO_REFRESH_TOKEN` and `ZOHO_ACCOUNTS_SERVER`). Connect with both files:
   `--credentials <client file> --credentials <mailbox file>`.
   **phone-form:** one form per Claude account; this connects the account the session is on. Check
   `claude auth status`, and that the project's rules allow that account here; if they don't, stop.
   Its form was connected here before → `TODO connect phone-form` switches it back on. The account
   already has a To-do Inbox page → use its link. No page yet → publish
   `${CLAUDE_PLUGIN_ROOT}/pages/phone-form.html` with the Artifact tool, `icon: checklist`,
   `capabilities: {"db": {"rules": [{"path": "", "read": "owner", "write": "owner"}]}}`, and check it
   with one `ArtifactData` list of `entries`. Then `TODO connect phone-form --set url=<link>`
   and give the person the link to open on their phone.
6. Run `TODO sync <name>` once and report what it added (assisted mailboxes: `TODO refresh`, then
   judge as in `references/agent-sync.md`).

## Another account of the same integration (a second mailbox, a second Trello login)

Gmail, iCloud, Zoho, Trello and Linear can run more than once. Name the entry `<type>-<account>`
(e.g. `zoho-sales`) and add `--type <type>` to the `TODO connect` call; the rest is the same steps
with that account's own credentials. Its row shows as `Zoho (sales)`, its items carry
`zoho-sales:<id>`, and it keeps its own `last_checked`.

## `connect <name> --custom <path>` (the project's own integration)

For a tool that isn't built in (an internal app): the module lives in the project (e.g.
`integrations/todo/<name>.py`) with a `SPEC` dict and `account`/`test`/`fetch` — format in
`${CLAUDE_PLUGIN_ROOT}/docs/integrations.md` → Custom integrations. If the person wants one written,
write it there, never in the plugin. Then follow steps 2–4 and 6 above, adding
`--custom <path>` to the `TODO connect` call.

## `disconnect <name>` (or "stop pulling from X")

`TODO disconnect <name>` — keeps settings and credentials; items already on the list stay.
`phone-form`: switches off only the form of the account this session is on (`--account <email>` for
another one); the other accounts' forms stay on.

## After any change

Follow the project's git rules for `.todo.json` (never commit credential files). Confirm in one line.
