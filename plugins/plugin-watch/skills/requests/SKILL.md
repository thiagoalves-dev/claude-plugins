---
description: List the plugin requests filed from other projects (and this one), read one in full, and close them with the version that shipped the change. Use when the person runs /plugin-watch:requests, asks "any plugin requests?", "what did the other assistant ask for?", picks a request to build, or a session-start line mentions open plugin requests.
argument-hint: "[<id> | done <id> <version>]"
allowed-tools: Bash Read AskUserQuestion
---

# plugin-watch:requests — the requests inbox

`REQ = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plugin_requests.py" -C <project root>`. The sources are
`request_sources` in this project's `.plugin-watch.json` (GitHub folders read with `gh api`, or local
folders); this project's own `requests_dir` is always included.

## No argument — the list

`REQ list` and print its table exactly. Any `warning:` line (a source that couldn't be read) goes
under the table. Close with `➡️` the oldest open request, or `✅ No open plugin requests.`

## `<id>` — one request

`REQ show <id>` and show it: title, plugin and installed version, then Problem, Expected, Repro.
When work starts on it, build from the **Public summary**: anything that lands in a public plugin
repo (code, fixtures, docs, commit messages, PR text) uses only its neutral values, never the
Problem or Repro wording, which may name the requesting project's company, people or data.

## `done <id> <version>`

After the change is merged and the version is published: `REQ done <id> --version "<plugin> <version>"`
(`--status wontfix` with a short reason in the conversation when it won't be built). This writes the
status back to the request's source, so the requesting project sees it; its session start then
shows the plugin update through `plugin-watch`'s update notice.
