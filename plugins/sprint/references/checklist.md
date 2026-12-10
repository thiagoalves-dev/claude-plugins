# The checklist, requirements and standards

Every item has a living checklist in its file (`## Checklist`), next to its `## Requirements` and
`## Standards`. Together they make sure nothing is left behind and nothing gets built that wasn't
asked for. These rules apply in every skill, every step, without being asked.

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`

## Shape

Five sections, numeric ids, never renumbered:

| Section | Defaults (created by `SPRINT add`, or `SPRINT check seed` for an older file) |
|---|---|
| 1. Understanding | 1.1 read the item, its attachments and linked artifacts · 1.2 write down the requirements, in the file and the tool · 1.3 read the PR policy, company policies and code standards |
| 2. Planning | 2.1000 plan approved by the person before building starts |
| 3. Building | — (fills up with the work and with review findings) |
| 4. Testing | 4.1000 local code review run, every finding added to Building and fixed · 4.1001 full test suite passes |
| 5. Closing | 5.1000 requirements reviewed · 5.1001 unneeded comments removed, tests run again · 5.1002 PRs created (if applicable) · 5.1003 tool status moved |

- New entries in a section get the next number below 1000 (`3.1`, `3.2`…), so the 1000+ defaults
  stay last. Sub-entries only when needed: `SPRINT check add <ID> 1.3 "<text>"` → `1.3.1`.
- States: open, done (verified), n/a (doesn't apply; counts as done).
- The CLI is the only writer of `## Checklist`. Never edit it by hand.

## Adding: automatic, never asked

Add the entry the moment it exists and say it in one short line ("added 3.4"). Never ask whether
to add it. That covers:

- every decision that creates work, and every step a plan adds;
- every finding: code review (local, CI annotations, review bots, people), failed tests, failed
  automated runs, lint and type errors, anything broken found along the way;
- tests still to run, PR-policy steps (labels, template, required checks), follow-ups (publish a
  version, delete a branch, tell someone);
- anything missing to do an entry (a file not attached, a policy not found): a flagged sub-entry
  that asks the person, e.g. `SPRINT check add <ID> 1.3 "Couldn't find the PR policy: where is it?" --flag`.

```
SPRINT check add <ID> <section or entry> "<text>" [--flag] [--from <entry>]
SPRINT check done <ID> <entry>       # only once verified (test run, page checked, PR open…)
SPRINT check na <ID> <entry>         # doesn't apply here
SPRINT check reopen <ID> <entry>
SPRINT check edit <ID> <entry> "<text>"
```

- `--from <entry>` ties a new entry to the one that raised it: review findings from 4.1000 go into
  Building with `--from 4.1000`; problems found in the requirements review go with `--from 5.1000`.
  The source entry can't be ticked while any of those is open, so 4.1000 and 5.1000 close only
  when everything they found is fixed (and 5.1000 is reviewed once more after the fixes).
- An entry is ticked only when it's verified, never because the work was "probably" done.
- The item can't be set Done while entries are open; `--force` only when the person says to finish
  anyway.

## Requirements: always first

`## Requirements` is a numbered list of everything that defines the item: its description,
attachments, linked documents and artifacts, and every decision agreed since. It is the yardstick
for every step: coding, tests, reviews. The `sprint` hook puts it (with the Standards and open ⚠️
entries) into the context on every prompt of a session bound to the item, so it never drops out.

- **The tool must hold every requirement.** At start (1.2), anything that defines the item but isn't
  in its description (an attachment, a linked doc, a conversation) is posted to the tool: the
  description if it can be edited, otherwise a comment headed "Requirements". This write needs no
  extra go. The checklist itself is not posted.
- **Not a requirement → flag it.** Work that goes against a requirement, or isn't one of them
  (something the agent would add on its own, a "nice to have", an assumption), is never just built:
  it becomes a ⚠️ entry (`--flag`), shown first everywhere, and the work on it waits for the person.
- **Changing a requirement:** the proposal becomes a ⚠️ entry and an open question
  (`SPRINT question add`), naming who has to answer. It stays pending until every answer is in and
  the person decides. Then: `SPRINT decide`, update `## Requirements`, and post a comment to the
  tool headed **"Requirement changed:"** or **"Requirement added:"** (no extra go needed), close the
  ⚠️ entry and resolve the question. The item can't be Done while a change is pending.

## Standards: always on

`## Standards` holds the short rules from the work repo's PR policy, the company's policies and its
code standards, each with the file it came from (1.3, from the repo's CLAUDE.md / AGENTS.md, their
references and contributing docs). Apply them in every step; a step that would break one is a
⚠️ entry, not a shortcut.

## Viewing

- `/sprint:checklist` — this session's item, open entries (⚠️ first); `/sprint:checklist all` — every
  entry.
- `/sprint:status` and `/sprint:sessions` show counts only: "150 items · 120 done · 30 left · 80%".
- `INDEX.md` in the sprints folder lists every item ever, newest first, with its counts.
