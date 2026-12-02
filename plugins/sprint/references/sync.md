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
   in the current folder (tracked even when the tool doesn't assign it to the person). For each one:
   - no file → `SPRINT add <ID> …` (mapping in the connector file);
   - file exists → `SPRINT set <ID> --field "Tool status=<status>"` when it changed (also Type and
     Priority), and add a log line only when the status changed ("Jira status: Open → In Progress").
   Items in the folder that left the sprint or were reassigned: log it and mention it; never delete.
4. Follow the project's git rules for the sprint folder (logging.md, Then save).

Report changes in one line ("1 new ticket: PROJ-1; PROJ-2 moved to In Progress in Jira").
