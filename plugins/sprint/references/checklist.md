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
| 2. Planning | 2.1000 plan split into phases (one thing each, within the PR size limits) and approved by the person · 2.1001 worktrees created (one per repo in the plan) and their local environments set up |
| With story points on ([config.md](config.md)) | 2.1000.1 story points estimated (approval waits for it) · 5.1005.1 story points reviewed (the last entry waits for it) |
| 3. Phases | one group per phase (`SPRINT check phase`), see [Phases](#phases-one-stacked-pr-each) |
| 4. Testing (global) | 4.1000 requirements reviewed (before anything merges) · 4.1001 final code review · 4.1002 final security review · 4.1003 final comment cleanup · 4.1004 full build and full test suite on the top of the stack · 4.1005 local browser / manual tests, only on the person's go |
| 5. Closing | 5.1000 PR approvals requested · 5.1001 every PR merged · 5.1002 browser tests on staging, only on the person's go · 5.1003 tool status moved to on stage / ready for QA, with a comment mentioning the reporter · 5.1004 worktrees, branches and local environments removed · 5.1005 work documented, the person told whether the session can be closed (always the very last entry) |

**Order of the end:** the requirements review (4.1000) runs first, before the final reviews and long
before anything merges or reaches staging; a gap it finds goes into the phase it belongs to, and
4.1000 is reviewed again after the fix. Closing starts only when section 4 is closed: the CLI
refuses 5.1000 while any section 4 entry is open.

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

- `--from <entry>` ties a new entry to the one that raised it: a security finding in phase 2 is
  `SPRINT check add <ID> 3.2.1 "<fix>" --from 3.2.2.3`, a problem found in the requirements review
  `--from 4.1000` (into the phase it belongs to, or `check finding` when it's a test result). The source entry
  can't be ticked while any of those is open, so a review step closes only when everything it found
  is fixed (and 4.1000 is reviewed once more after the fixes).
- An entry is ticked only when it's verified, never because the work was "probably" done.
- The item can't be set Done while entries are open; `--force` only when the person says to finish
  anyway.

## Keeping it true: tick what each action closed

The checklist is the resume point: finished work that shows as open hides the real open items.

- **After every commit, push, PR action, merge, test run or review, tick what it closed before doing
  anything else.** Then add what it found.
- **A record of finished work is never an open entry.** A result written after the fact ("Merged by
  Sam (#42)", "Decided: option 2", "85 tests pass") is added ticked with its proof:
  `SPRINT check add <ID> <under> "<text>" --done --evidence "<sha | PR | command>"`, or goes in the
  log (`SPRINT log`). The CLI refuses open text that reads as finished work; `--open` only when it
  really is work still to do.
- **Never copy a phase's own step.** "Built: widget runner" next to 3.N.1.1 "Built" is a duplicate:
  tick the step (`check done … --evidence`), and put the detail in the log. The CLI warns.
- **`SPRINT check reconcile <ID>`** lists open entries that look finished, numbered, with the
  evidence: text that reads as done, a PR it names that is merged (or open, for "PR opened"), a
  commit it names that exists, a decision already in `## Decisions`, a phase step with a closed
  descriptive copy, a group whose steps are all closed. Check each, then
  `--apply <n,…|all>` ticks them (with the evidence) and closes the groups and phases left complete.
  Review steps are listed but never ticked this way: they need `check done --note --commit`.
- **`SPRINT log` refuses while strong candidates are open** (`--ack-open` only when they really are
  still open), and the hook adds a "⚠️ N entries look finished but are open" line on every prompt,
  so the check survives a context summary. After a summary, re-read the checklist before going on.
- **Waiting on someone else** (a PR review, CI, a person): `SPRINT check wait <ID> <entry> --on "PR
  review"` (`check unwait` undoes it). It stays open but counts apart from the work left: a phase
  reads "done, waiting on PR review".

## Approval: nothing is built before it

2.1000 is ticked only by `SPRINT approve`, which only `/sprint:approve` runs, and only the person can
run that command. Until then: no worktree, branch, environment or code, and phases can't be created
(the CLI refuses). Show the plan and ask the person to run `/sprint:approve`; never tick it another
way. After approval, `/sprint:approve` creates the phases, then the worktrees (2.1001).

## Repos and worktrees

- One worktree per repo named in the plan, all on the item's branch, each from a fresh
  `origin/<base>`, listed in `## Repos` (`SPRINT repo add|list|drop`). Created on the person's go.
- Each repo's local environment comes from the project's `.sprint.json` `environments`
  (`SPRINT env <ID> setup|teardown --repo <repo>` prints the commands with `{id}`, `{repo}`,
  `{worktree}`, `{branch}`, `{base}` filled); without any, from the repo's own setup docs.
- **Freshness:** before each phase's tests (3.N.2.1) and before its PR (3.N.3.2), run
  `SPRINT fresh <ID> --repo <repo>` (against `origin/<base>`, or `--against <previous phase branch>`
  for a stacked phase). Behind → say how many commits and add
  `SPRINT check add <ID> 3.N.1 "Rebase <repo> on <base> (<n> behind)"` before going on.

## Closing, in order (section 5)

1. **5.1000 PR approvals requested**: each phase's PR is ready (3.N.3 done or waiting on review);
   ask the reviewers the repo's way (request review on GitHub, the team's channel). Only after
   section 4 is closed.
2. **5.1001 every PR merged**: the person merges, or the repo's process does; the agent merges only
   on the person's go, bottom of the stack first. Sync records it (`update --merged yes`).
3. **5.1002 browser tests on staging**, only on the person's go: say what will be tested, drive what
   can be driven, list what's left for the person as sub-entries. A failure → a fix in a Testing
   phase (`SPRINT check finding <ID> "<fix>" --from 5.1002 --repo <repo>`), with its own reviews
   and PR; 5.1002 runs again once it's merged.
4. **5.1003 on stage / ready for QA**: move the item to the saved `statuses.on_stage` (found once
   from the tool, "On-stage status" in the connector file, saved with `SPRINT statuses --on-stage`)
   (no extra go once 5.1002 passed). Then draft the comment mentioning the reporter in the tool's own
   syntax ("@<reporter> this is on stage and ready for QA."), show it to the person and post it
   **only after they approve it**, edited as they say. A tool without that status → say so; the
   comment still waits for the approval.
5. **5.1004 cleanup**, after every PR merged:
   1. For each repo: the worktree has no uncommitted changes (`git status --short`) and nothing
      unpushed (`git log @{u}..`). Anything left → a ⚠️ entry, stop.
   2. Show the full list in one question and wait for the person's permission: each repo's teardown
      commands (`SPRINT env <ID> teardown`), `git worktree remove <worktree>`, and the local branch
      (`git branch -d <branch>`; the remote branch only if the merge didn't delete it).
   3. On the go, run them; one sub-entry per repo under 5.1004, ticked when verified gone; then
      `SPRINT repo drop` each repo and tick 5.1004.
6. **5.1005.1 story points reviewed** (only with a points strategy, [config.md](config.md)): compare
   the work done with the estimate, suggest the final value with a one-line reason and ask: accept,
   change or skip. `SPRINT points <ID> final <value>|skip --reason "<why>"`, then write the returned
   field. Never skipped silently.
7. **5.1005 documented, session can close** (always the very last entry): the item file is complete
   (Requirements, Decisions, Log with where it stopped), and whatever the project keeps beyond it is
   updated (its log, people, knowledge or notes files, per its own rules). Then tell the person in
   one line whether this session can be closed, or what still holds it open. The item can be Done
   after that.

## Phases: one stacked PR each

Phases live in section 3; Understanding, Planning, the global Testing and Closing are once per
item. The plan (2.1000) splits the work into phases: each does one thing, can be reviewed and merged
on its own, and stays within the size limits (`SPRINT pr-config`: about 400 lines changed and 15
files by default). A small item is one phase. `SPRINT check phase <ID> "<title>"` adds
`3.N Phase N: <title>` with three groups and their fixed steps:

| Group | Steps |
|---|---|
| 3.N.1 Building | 3.N.1.1 built |
| 3.N.2 Testing | 3.N.2.1 automated tests pass · 3.N.2.2 code review · 3.N.2.3 security review (mandatory, never n/a) |
| 3.N.3 Closing | 3.N.3.1 unneeded comments removed, tests run again · 3.N.3.2 size check, stacked PR opened · 3.N.3.3 PR review comments resolved · 3.N.3.4 PR merged (the last step: it closes the phase) |

- **Findings inside a phase stay in that phase:** each becomes a fix in its Building, tied to the step
  that found it: `SPRINT check add <ID> 3.N.1 "<fix>" --from 3.N.2.3`. A PR review comment:
  `--from 3.N.3.3`. The step can't be ticked until its fixes are done.
- **A phase closes only when its PR is merged** (3.N.3.4): the person merges it (or the repo's
  process does); sync or `check reconcile` ticks it once `gh` shows it merged. Until then it can wait
  (`check wait … --on "merge"`).
- **Findings from the global Testing (section 4)** go into a phase called **Testing**:
  `SPRINT check finding <ID> "<fix>" --from 4.1004 --repo <repo>` adds the fix to the open Testing phase, creating
  it (with its own tests, reviews and stacked PR) when there is none. The section 4 entry stays open
  until its fixes are done, then is run again.
- **Browser / manual tests (4.1005 local, 5.1002 staging) run only on the person's go.** Ask first, saying what will be
  tested; then the agent drives what it can (headless browser, API calls) and lists what's left for
  the person as sub-entries (`4.1005.1`…).

- **Branches:** each phase names its repo (`check phase … --repo <repo>`). The first phase in a repo
  uses the item's branch and that repo's base; a later phase in the same repo branches from the
  previous phase in that repo (`<branch>-phase-N` unless the repo's rules name it otherwise) and its
  PR targets that branch (`gh pr create --base <previous branch>`). With `stack: false` every phase's PR targets the
  repo's base instead. The PR is opened on the person's go, as every PR.
- **Size:** `SPRINT size --base <previous branch or origin/<base>> --path <worktree>` before 3.N.3.2.
  Over a limit → a ⚠️ entry under the phase: split it (a new phase) or keep it on the person's say-so.
- **The plan changes:** work that doesn't belong in the current phase becomes a new phase, said in
  one line; a phase never grows past the limits quietly.
- When a lower PR changes or merges, the branches above it are rebased (said in the log).
- Tests use the repo's own commands. **Every code and security review** (3.N.2.2, 3.N.2.3, 4.1001,
  4.1002) follows [review.md](review.md): the repo's review tools, `/code-review` (default level high)
  and `/security-review`, plus a check against the repo's rules, the company rules, the Standards,
  the Requirements and best practices; ticked with a record of how it ran. Reviews are never n/a.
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

- `/sprint:checklist` — this session's item: a progress bar, ⚠️ entries first, then one block per
  section with its counts and open entries; each phase is one line with its progress, the current
  phase lists its open steps ("Testing › Code review run…"), later ones stay one line.
  `/sprint:checklist all` — every entry, nested.
- `/sprint:status` and `/sprint:sessions` show counts only: "150 items · 120 done · 30 left · 80%".
- `INDEX.md` in the sprints folder lists every item ever, newest first, with its counts.
