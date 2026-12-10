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
| 2. Planning | 2.1000 plan split into phases (one thing each, within the PR size limits) and approved by the person |
| 3. Building | one group per phase (`SPRINT check phase`), see [Phases](#phases-one-stacked-pr-each) |
| 4. Testing | 4.1000 full test suite passes on the top of the stack |
| 5. Closing | 5.1000 requirements reviewed · 5.1001 every phase's PR open and stacked in order, review comments resolved · 5.1002 tool status moved |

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

- `--from <entry>` ties a new entry to the one that raised it: a code or security review finding in
  phase 2 goes under the phase with `--from 3.2.3` (or `3.2.4`), a PR review comment with
  `--from 3.2.7`, a problem found in the requirements review with `--from 5.1000`. The source entry
  can't be ticked while any of those is open, so a review step closes only when everything it found
  is fixed (and 5.1000 is reviewed once more after the fixes).
- An entry is ticked only when it's verified, never because the work was "probably" done.
- The item can't be set Done while entries are open; `--force` only when the person says to finish
  anyway.

## Phases: one stacked PR each

Phases exist only in Building; every other section is once per item. The plan (2.1000) splits the
work into phases: each does one thing, can be reviewed and merged on its own, and stays within the
size limits (`SPRINT pr-config`: about 400 lines changed and 15 files by default). A small item is
one phase. `SPRINT check phase <ID> "<title>"` adds `3.N Phase N: <title>` with fixed steps:

| Step | Entry |
|---|---|
| 3.N.1 | Built |
| 3.N.2 | Unneeded comments removed |
| 3.N.3 | Code review run; every finding fixed (findings: `--from 3.N.3`) |
| 3.N.4 | Security review run; every finding fixed (mandatory, never n/a; findings: `--from 3.N.4`) |
| 3.N.5 | Automated tests pass |
| 3.N.6 | Size checked against the limits; stacked PR opened |
| 3.N.7 | PR review comments resolved (each comment: `--from 3.N.7`) |

- **Branches:** phase 1 uses the item's branch and the repo's base; phase N branches from phase N−1
  (`<branch>-phase-N` unless the repo's rules name it otherwise) and its PR targets phase N−1's
  branch (`gh pr create --base <previous branch>`). With `stack: false` every phase's PR targets the
  repo's base instead. The PR is opened on the person's go, as every PR.
- **Size:** `SPRINT size --base <previous branch or origin/<base>> --path <worktree>` before 3.N.6.
  Over a limit → a ⚠️ entry under the phase: split it (a new phase) or keep it on the person's say-so.
- **The plan changes:** work that doesn't belong in the current phase becomes a new phase, said in
  one line; a phase never grows past the limits quietly.
- **Review comments** on any phase's PR go under that phase; when a lower PR changes or merges, the
  branches above it are rebased (said in the log).
- Reviews and tests use the repo's own commands and review tools (its CLAUDE.md / AGENTS.md); without
  any, the agent's code review and security review.
- **`gh` is required**: the GitHub CLI, signed in (`gh auth status`).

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

- `/sprint:checklist` — this session's item, open entries (⚠️ first) and one line per phase;
  `/sprint:checklist all` — every entry.
- `/sprint:status` and `/sprint:sessions` show counts only: "150 items · 120 done · 30 left · 80%".
- `INDEX.md` in the sprints folder lists every item ever, newest first, with its counts.
