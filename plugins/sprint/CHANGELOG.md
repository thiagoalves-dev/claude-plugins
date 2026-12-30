# Changelog

## 0.11.0 — 2026-12-30

- **`/sprint:list`**: the person's not-started items in the current sprint, read live from the tool
  ("not started" is the tool's to-do category, whatever the status is called), in one table ordered
  by priority with the board's order inside each: #, priority, linked id, type, a short plain title,
  and points when configured. `/sprint:list start 3` (or `/sprint:start 3`) starts row 3.
- `sprint.py queue` sorts and prints the list (rows as JSON on stdin) and keeps it for
  `sprint.py queue-row N`.
- **`priorities`** in `.sprint.json` (`sprint.py priority-config`): the priority order (the tool's
  by default) and where items without a priority sort (`--unset-as Medium`; default: last). They
  still show "Not set".

## 0.10.0 — 2026-12-30

- **Story points, with each project's own strategy.** A `points` section in `.sprint.json`
  (`sprint.py points-config`): on/off, the estimate field and an optional actual field, the scale,
  what each value means, free-text guidance and the value from which to suggest splitting. Without
  it nothing changes.
  - New items get 2.1000.1 "story points estimated" (under the plan approval: `approve` is refused
    until it's answered) and 5.1005.1 "story points reviewed" (under the last entry).
  - After the plan, the agent suggests a value with a one-line reason, even when one is set; the
    person accepts, changes or says skip, never silently. Before the end, the same for the final
    value.
  - `sprint.py points <ID> estimate|final <value>|skip [--reason]` records the answer, ticks the
    entry and says which tool field to write: the estimate field; for the final value the actual
    field, the estimate field with `overwrite_estimate`, or nothing (the estimate is kept). Jira
    custom fields and Linear's single estimate are covered in the connector files.
  - `points-config --disable` turns it off and marks the open points entries of active items n/a.
- **[references/config.md](references/config.md)**: every per-project setting in one place, with its
  default and the command that changes it.

## 0.9.0 — 2026-12-30

- **The requirements are reviewed before anything merges.** New order of the end of an item (new
  items; existing checklists keep their numbering):
  - 4. Testing: 4.1000 requirements reviewed (a gap goes into its phase; reviewed again after the
    fix) · 4.1001 final code review · 4.1002 final security review · 4.1003 final comment cleanup ·
    4.1004 full build and suite · 4.1005 local browser / manual tests (on the person's go).
  - 5. Closing: 5.1000 PR approvals requested · 5.1001 every PR merged · 5.1002 browser tests on
    staging (on the person's go; findings go to a Testing phase via `check finding --from 5.1002`) ·
    5.1003 item moved to the on-stage / ready-for-QA status with a comment mentioning the reporter
    (Jira and Linear) · 5.1004 worktrees, branches and environments removed · 5.1005 work
    documented in the project's files, and the person told whether the session can be closed
    (always last).
  - The CLI refuses 5.1000 while any section 4 entry is open.
- **The on-stage note to the reporter is approved first**: the agent shows the exact draft and posts
  it only after the person's approval. The status moves and the requirements comments stay
  automatic.
- **`statuses.on_stage`**: the team's on-stage / ready-for-QA status, `sprint.py statuses
  --on-stage "<name>"`, found once from the tool (`/sprint:connect` or the first time it's needed).

## 0.8.1 — 2026-12-30

- **`/sprint:start` stops only for real red flags**: an id that isn't found, an item assigned to
  someone else, or one already finished (Jira category `done`; Linear `completed`/`canceled`). A
  status like Draft, Backlog or Triage is no longer questioned: it's "not started", moved to in
  progress without asking, whatever the team calls it. Unassigned items start normally.

## 0.8.0 — 2026-12-18

- **The checklist stays true.** Finished work no longer piles up as open entries:
  - `check add` and `check finding` take `--done [--evidence <sha|PR|command>]` to add a result
    recorded after the fact already ticked; `check done` takes `--evidence` too.
  - Open text that reads as finished work ("Merged…", "Decided:", "Round 2 verified:", "…passed")
    is refused, pointing to `--done` or `sprint log`; `--open` overrides.
  - Adding a copy of a phase's own step ("Built: …" next to "Built") warns: tick the step instead.
  - New `check reconcile <ID> [--apply N,…|all] [--offline]`: open entries that look finished, with
    the evidence (record-like text, a merged PR, an existing commit, a recorded decision, a phase
    step with a done copy, an opened or merged PR for the phase, a group whose steps are closed).
    `--apply` ticks them with their evidence and closes the groups and phases left complete; review
    steps are only reported.
  - `log` refuses while such entries are open (`--ack-open` overrides), and the hook adds a
    "⚠️ N checklist entries look finished but are open" line on every prompt, after a summary too.
  - `check wait <ID> <N> --on <who>` / `check unwait`: an entry waiting on someone else (PR review,
    CI, a person) counts apart from the work left; a phase reads "done, waiting on PR review".
  - Rule in `references/checklist.md`: after every commit, push, PR action, merge, test run or
    review, tick what it closed before anything else.
- **Each phase ends with its PR merged**: a new last step, 3.N.3.4 "PR merged (closes the phase)";
  `check reconcile` ticks it when a PR named in the phase is merged.
- **A new `/sprint:checklist` view**, in Markdown: a progress bar, ⚠️ entries first, one block per
  section with its counts, one line per phase with its progress (the current phase lists its open
  steps as "Testing › Code review run…", later phases stay one line). `all` shows everything nested.

## 0.7.0 — 2026-12-17

- **Every code and security review runs the review skills, checked against the rules.** Each phase's
  code and security review and the final ones run, in order: the repo's own review tools (a bot
  review is extra input, never a replacement), `/code-review` at the configured level (default
  high) and `/security-review`, plus a check of the diff against the repo's rule files, the company
  rule files, the item's Standards and Requirements and best practices. New
  [references/review.md](references/review.md).
- **`review` settings** in `.sprint.json` (`level`, `rules`: company policy files), via
  `sprint.py review-config`; `/sprint:connect` asks for them. `sprint.py review-context` lists
  everything a review checks against (each repo's HEAD and rule files, company rules, Standards,
  Requirements).
- **A review tick records how it ran**: `check done … --note "<skills, level, rules, findings>"
  --commit <repo>=<sha>` is required, and reviews can't be marked n/a.
- **Final reviews run on the latest commit**: 4.1000 and 4.1001 need every repo's current HEAD,
  never inherit a phase review, and go stale when a later commit lands (`sprint.py reviews
  [--reopen]`, shown by `/sprint:status` and the hook).

## 0.6.0 — 2026-12-17

- **`/sprint:start` moves the item to in progress first**, without asking, when it hasn't started in
  the tool (Jira status category `new`; Linear state type `triage`/`backlog`/`unstarted`). Items
  already started, in review or done are left alone; a "not ready" state (Draft, Blocked) is asked
  about first.
- **The team's own status name**: `statuses.in_progress` in `.sprint.json` (`sprint.py statuses
  --in-progress "<name>"`), found from the tool's workflow at `/sprint:connect` or the first start
  (asked once when several fit), never guessed.

## 0.5.0 — 2026-12-10

- **`/sprint:approve`** — only the person runs it (`disable-model-invocation`). It ticks 2.1000
  (`sprint.py approve`, the only way), creates the phases, then the worktrees. Before it, phases
  can't be created and the hook tells the agent not to build.
- **`/sprint:start` stops at the plan**: no worktree before approval. The plan's phases name their
  repo (`check phase … --repo`); stacking is per repo.
- **One worktree per repo**: `## Repos` in the item file (`sprint.py repo add|list|drop`), all on the
  item's branch, each from a fresh base. New default 2.1001: worktrees created and environments set
  up.
- **Local environments** per repo in `.sprint.json` `environments` (`setup` / `teardown`, with
  `{id}`, `{repo}`, `{worktree}`, `{branch}`, `{base}`); `sprint.py env` prints them filled.
- **Freshness**: `sprint.py fresh` reports how far each worktree is behind its base; run before each
  phase's tests and PR, with a rebase entry when behind.
- **Cleanup is the last entry** (5.1002): after the last PR merges, on the person's go, teardown,
  worktree and branch removed once clean and pushed. Sync records merges (`update --merged`);
  STATUS.md and sessions flag merged items whose worktree still exists.

## 0.4.0 — 2026-12-10

- **Phases and stacked PRs.** Section 3 is now **Phases**. The plan (2.1000) splits the work into
  phases: one thing each, reviewable and mergeable on its own, within the PR size limits.
  `sprint.py check phase <ID> "<title>"` adds `3.N Phase N` with three groups: Building (built),
  Testing (automated tests, code review, **security review, mandatory**) and Closing (comment
  cleanup and tests again, size check + stacked PR on the previous phase's branch via `gh`, PR
  review comments resolved). A small item is one phase. Findings inside a phase are fixes in its
  Building, tied to the step that found them.
- **Global Testing** (section 4): final code review, final security review, final comment cleanup,
  full build and test suite on the top of the stack, browser / manual tests only on the person's
  go. Its findings go into a phase called Testing (`sprint.py check finding <ID> "<fix>" --from 4.N`), created
  when needed. Closing is requirements review and tool status.
- **PR settings** in `.sprint.json` (`pull_requests`: `stack`, `max_lines` 400, `max_files` 15),
  shown and changed with `sprint.py pr-config`, asked at `/sprint:connect`.
- **`sprint.py size --base <ref>`**: lines and files changed against the limits.
- `/sprint:checklist`, STATUS.md and the hook show one line per phase; the hook also states the PR
  and findings rules. `gh` (signed in) is now required.

## 0.3.0 — 2026-12-10

- **A living checklist per item.** New items get a `## Checklist` with five sections
  (Understanding, Planning, Building, Testing, Closing), numeric ids (`3.2`, `1.3.1`, defaults that
  stay last at 1000+) and default entries. `sprint.py check add|done|na|reopen|edit|seed`; the agent
  adds every finding, failed run, review comment and decision that creates work, without asking.
  `(from N)` ties findings to the entry that raised them; that entry can't be ticked while they're
  open. Done is refused while entries are open (`--force` on the person's say-so).
- **`/sprint:checklist [all] [ID]`**: this session's item without an id; open entries (⚠️ first) or
  everything. `/sprint:status`, `/sprint:sessions` and STATUS.md show counts
  ("150 items · 120 done · 30 left · 80%").
- **Requirements and Standards sections**, written at `/sprint:start` (requirements also posted to
  the tool when they aren't all there). Off-requirement work becomes a ⚠️ entry; agreed changes are
  posted as "Requirement changed/added" comments.
- **Hook:** on every prompt (and after compaction or resume) the session's item adds its
  requirements, standards and open ⚠️ entries to the context. Sessions are bound with
  `sprint.py bind` (`sessions.json`) or by working inside the item's worktree.
- **`INDEX.md`**: every item in every sprint, newest first, with checklist counts.
  `/sprint:connect` offers a pointer to it in the project's instructions file.
- 0.2.0 item files keep working: the new sections are added empty, no checklist until
  `check seed`.

## 0.2.0 — 2026-12-03

- **Sync notices when an item stops being yours.** Tracked items now record their **Assignee**.
  When one is unassigned from you, reassigned or moved out of the sprint (even with no status
  change), sync logs it, sets a ⚠️ **Attention** flag with who changed it and when (from the item's
  history), reports it, and proposes Paused or Dropped on your go. Setting the item Paused, Dropped
  or Done clears the flag.
- New `sprint.py update <ID>`: the comparison sync used to do by hand, in code and tested.
- `STATUS.md` gets a "Needs attention" section; `/sprint:sessions` shows the flag.
- 0.1.0 item files get their Assignee on the first sync; one already assigned to someone else is
  flagged then.

## 0.1.0 — 2026-12-02

- First version. `/sprint:connect` (Jira and Linear connectors: checks the session connector and
  helps connect it, settings, test read, current sprint folder), `/sprint:status` (sync, this
  session's item, resume after a restart), `/sprint:sessions` (every item in progress across
  sessions, linked to the tool, with a short status), `/sprint:start <ID>` (fetch by id, file,
  repo conventions, worktree on the person's go).
- `scripts/sprint.py`: item files (format v1), dated log and decisions, generated STATUS.md,
  carry-over between sprints, worktree planning. Each tool's own words (tickets/sprints,
  issues/cycles) throughout.
