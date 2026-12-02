---
description: File a plugin request — when an installed plugin falls short (a bug, a missing feature, friction), write it up as a request file in this project instead of changing the plugin, so it can be built where the plugins are developed. Use when the person runs /plugin-watch:request, says "make a plugin request", "the todo plugin should…", "ask for this in the plugin", or when a plugin's behaviour gets in the way and the fix belongs in the plugin.
argument-hint: "<plugin> <what's needed>"
allowed-tools: Bash Read Edit
---

# plugin-watch:request — ask for a plugin change

`REQ = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plugin_requests.py" -C <project root>` (the session's
primary working directory unless the person named another project).

**Never change the plugin itself from here** (its cache, its repo or a local copy): the request is
how the change gets made. Requests go to `requests_dir` in `.plugin-watch.json` (default
`plugin-requests/`).

1. **Which plugin and version:** from the message, or the plugin whose behaviour is in question.
   The installed version comes from `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/watch.py" --check`.
2. **Write it up**, from the conversation, without asking for what you already know:
   - **Problem:** what happened, in this project's own terms; the file stays in this project.
   - **Expected:** what the plugin should do instead.
   - **Repro:** the smallest steps or data that show it.
   - **Public summary:** the same need in 2–5 lines **with neutral values only**: no company,
     client, product or people names, no real ids, URLs, titles or ticket text. Use placeholders
     (`acme`, `PROJ-1`, "Sam"). This is the only part that may reach a public plugin repo.
3. `REQ new --plugin <name> --title "<short need>" --installed <version> --problem "…" --expected "…"
   --repro "…" --public "…"`. Longer text: create it with the short fields, then edit the file's
   sections (keep the field table and headings).
4. Save it as the project's git rules say (some commit and push their own files right away).

Close with one line: the request id and file, then `✅` (the person's plugin-development project
picks it up at its next session start).
