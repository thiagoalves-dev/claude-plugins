# Development

## Architecture

```
skills/*/SKILL.md          what the agent does for each command; every list change goes through the CLI
references/agent-sync.md   how the agent collects items for agent/assisted integrations
references/next-actions.md the actions after /todo:next, run in the main session
scripts/todo.py            the CLI (argparse); finds the project, loads the list, runs one command
scripts/todolib/
  model.py                 Item, TodoList, parse() and render() for list format v1
  project.py               .todo.json / .todo-state.json, project discovery, TODO_TODAY
  ordering.py              default order and reorder()
  integrations/
    __init__.py            REGISTRY (one Spec per integration), custom loading, extra accounts
                           (`"type"` entries), credentials, status, merge()
    trello.py              mirror · script
    gmail.py               capture · assisted
    icloud.py              capture · assisted (IMAP, read-only)
    zoho.py                capture · assisted (REST API through curl; `todo.py auth zoho` login)
    mailcommon.py          shared by the inboxes: first-run window, candidate shape
    linear.py              mirror · script
    phone_form.py          capture · agent; reads the folder of entries the agent saved
                           (slack is agent mode: no module, see references/agent-sync.md)
pages/phone-form.html      the To-do Inbox page, published as a claude.ai artifact
tests/test_todo.py         unit tests (model round-trip, CLI, merge semantics with a fake adapter)
```

A sync, end to end:

```
/todo:list ─► todo.py refresh (= sync + assisted candidates to a file + order + save + row numbers)
           ─► todo.py sync ──► for each enabled script integration with credentials:
                                 adapter.fetch(settings, credentials, state) → external items
                                 merge(list, name, kind, items)  (mirror vs capture rules)
           ─► agent/assisted integrations: agent collects (candidates / MCP) → todo.py ingest
           ─► todo.py order  → agent applies rules → todo.py reorder
           ─► todo.py list   → table
```

### Design rules

- **Long skills run in the background.** `/todo:list` and the check step of `/todo:next` are forked
  skills (`context: fork`, `background: true`): a subagent does the calls and the main session gets
  only the result. A forked skill can't ask the person anything and doesn't see the conversation, so
  its instructions must stand alone. Skills that ask (`new`, `rules`, `connect`) stay inline, and so
  do `/todo:next`'s actions (`references/next-actions.md`), which need the person's go.

- **Deterministic work lives in code; judgment lives in skills.** Parsing, ordering, merging and API
  calls are Python (tested). Deciding whether an email is a to-do, or applying a plain-text rule, is
  the agent's job.
- **The CLI is the only writer of the list.** Skills never edit the list file directly.
- **No write-back to sources from the CLI.** Closing a card or changing an issue is an
  action the agent proposes and runs only on the person's go. One exception: the phone form is an
  inbox, so the agent clears the entries it imported, after the list is saved.
- **Quiet by default in the session.** The person reads only the agent's last message, but every
  tool call shows in the transcript. `refresh` and `next` print short text, `-q` turns any change
  into one line, and the skills never open the list or state files (an opened file gets its diff
  shown on every change).
- **Standard library only**, Python 3.9+. `from __future__ import annotations` in every module.

### Merge semantics

For each external item (`{"id", "title", "due", "done", "priority", "details", "url"}`), matched to
list items by `source = "<integration>:<id>"`:

| Situation | mirror | capture |
|---|---|---|
| Not on the list, open in source | add | add |
| Not on the list, done in source | skip | skip |
| On the list, done in source, open here | close (✅ today) | nothing |
| On the list, title, due date or tag line (`[Trello · Board · List]`) changed in source | update | nothing |
| Done here, open in source | drift (if `report_done_drift`) | nothing |
| On the list, missing from source | drift | nothing |

## Adding an integration

Built-in integrations are **public services only**. A private or company-internal tool is a
[custom integration](integrations.md#custom-integrations) in the project that uses it, not a
plugin change.

1. **Spec:** add a `Spec(...)` to `REGISTRY` in `scripts/todolib/integrations/__init__.py`: name,
   kind (`mirror`/`capture`), mode (`script`/`assisted`/`agent`), description, credential keys,
   settings (name → meaning), `implemented=True`.
2. **Adapter** (script/assisted): create `scripts/todolib/integrations/<name>.py` (dashes become
   underscores) with three functions:
   - `account(creds) -> str` — the email (or username) the credentials belong to, shown by
     `todo.py integrations`.
   - `test(cfg, creds) -> dict` — one cheap read-only call; raise with a clear message on a missing
     setting.
   - `fetch(cfg, creds, state) -> list[dict]` — external items in the shape above. Mirrors return
     open items **and** recently closed ones (so items close). `state` is the integration's dict in
     `.todo-state.json`; script adapters may update it, assisted ones leave that to the agent.
3. **Agent mode:** no module unless there's parsing to test (`phone_form.py`); add a section to `references/agent-sync.md` with the exact steps.
4. **Docs:** add the integration to [integrations.md](integrations.md), the table in the
   [README](../README.md), and the [CHANGELOG](../CHANGELOG.md).
5. **Tests:** merge behaviour is covered generically by the fake adapter in `tests/test_todo.py`; add
   tests for any parsing the adapter does (e.g. date conversion).
6. Run a read-only live check against a real account before enabling it in a project.

## Tests and checks

```
python3 -m unittest discover -s plugins/todo/tests     # from the repo root
claude plugin validate plugins/todo
```

`TODO_TODAY=YYYY-MM-DD` fixes "today" for tests and for checking ordering by hand.

## Releasing

Bump `version` in `.claude-plugin/plugin.json` and in the repo's `.claude-plugin/marketplace.json`,
add a CHANGELOG entry, commit and push. Installed copies pick it up with
`/plugin marketplace update thiago`.
