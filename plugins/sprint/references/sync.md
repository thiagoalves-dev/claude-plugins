# Sync — bring the sprint folder up to date with the tool

Read-only towards the tool. `SPRINT` as in [logging.md](logging.md); `<connector>` is
`SPRINT config` → `connector`; the reads are in `connectors/<connector>.md`.

1. **Connection:** check it as that file says. Not connected → stop and send the person to
   `/sprint:connect`.
2. **Current sprint:** read the board's (team's) active sprint (cycle). If no folder under the
   sprint dir has its start date as name: `SPRINT sprint-new --name <name> --start <start> --end <end>
   [--goal <goal>]`, then `SPRINT carry <ID>` for every item of the previous folder that is not Done
   or Dropped and still open in the tool.
3. **Items:** read the person's items in the active sprint, and every item that already has a file
   in the current folder (tracked even when the tool doesn't assign it to the person), with each
   one's **assignee** and whether it is **still in the active sprint** (the reads are in the
   connector file). For each one:
   - no file → `SPRINT add <ID> … --assignee <name>` (mapping in the connector file);
   - file exists → `SPRINT update <ID> --tool-status <status> --type <type> --priority <priority>
     --assignee <name or empty> --mine yes|no --in-sprint yes|no`. `--mine` is whether the item is
     assigned to the person (the connected account, or the `filter` setting's idea of "mine").
     The CLI compares, logs status and assignee changes, and sets the item's **Attention** flag when
     it is no longer the person's or left the sprint; it returns the `changes`.
   - Items with PRs (the `PR` field and the PRs named in the phases): `gh pr view <url> --json state`
     for each; add `--merged yes` to the `update` when every one is merged (`no` otherwise). A merged
     item whose worktree still exists is flagged in STATUS.md and sessions: propose the cleanup
     (checklist 5.1002).
   - When `changes` shows a new assignee or a ⚠️ flag, read who changed it and when from the item's
     history (the connector file, "Who changed it") and run `update` again with `--by <who>
     --at <YYYY-MM-DD HH:MM>`, so the flag names them.
   Never delete an item file, and never change its local status because of a sync.
4. Follow the project's git rules for the sprint folder (logging.md, Then save).

Report changes in one line ("1 new ticket: PROJ-1; PROJ-2 moved to In Progress in Jira; ⚠️ PROJ-3
unassigned from you on 12-02 by Sam"). For every ⚠️ item, propose **Paused** or **Dropped** and set
it (`SPRINT set <ID> --field "Local status=…"`) only on the person's go; that clears the flag.
