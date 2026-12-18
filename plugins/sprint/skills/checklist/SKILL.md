---
description: Show the living checklist of the sprint item this session works on (or one given by id) — open entries by default with ⚠️ flagged ones first, or every entry with "all" — plus its counts. Use when the person runs /sprint:checklist, asks "what's left on this ticket", "show the checklist", "what's pending", or "show everything on the checklist".
argument-hint: "[all] [<ID>]"
allowed-tools: Bash Read
---

# sprint:checklist — what's left on this item

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json`
→ suggest `/sprint:connect`. Stop.

1. **Which item:** an `<ID>` argument wins. Otherwise the one this session works on:
   `SPRINT which --session ${CLAUDE_SESSION_ID}`, or the item this
   conversation already worked on. None → `SPRINT sessions --json`: one in progress → that one;
   several → ask which (numbered list). Then `SPRINT bind <ID> --session ${CLAUDE_SESSION_ID}`.
2. **Pull** the project holding the logs if its rules say to, so other sessions' updates are in.
3. `SPRINT check reconcile <ID> --offline`: when it lists strong candidates, add one line above the
   view: "⚠️ N entries look finished but are open: `check reconcile` to tick them" (don't tick
   them here: this skill is read-only).
4. `SPRINT checklist <ID>` (open entries) or `SPRINT checklist <ID> --all` when the argument is
   `all`. Its output is Markdown: print it exactly as it comes, nothing added inside, no table
   around it, nothing removed.
5. Close with one line: `➡️` the first open entry (a ⚠️ one if any), or `✅` when every entry is
   closed and the item can be finished.

Read-only. Rules for adding and ticking entries: [checklist.md](../../references/checklist.md).
