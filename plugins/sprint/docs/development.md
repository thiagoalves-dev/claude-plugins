# Development

## Architecture

```
skills/*/SKILL.md              what the agent does per command
references/logging.md          when and how every step is logged (all skills)
references/checklist.md        the checklist, requirements and standards rules (all skills)
references/config.md           every .sprint.json setting in one place (points, priorities included)
references/review.md           how every code and security review runs and is recorded
hooks/hooks.json               UserPromptSubmit + SessionStart(compact|resume) → `sprint.py hook`
references/sync.md             bring the sprint folder up to date with the tool
references/connectors/<name>.md   how to check, connect and read one tool through its session connector
scripts/sprint.py              the CLI (argparse); the only writer of item files and STATUS.md
scripts/sprintlib/
  connectors.py                REGISTRY: one Connector per tool (nouns, settings, link template, id pattern)
  item.py                      Item, parse() and render() for item format v1
  checklist.py                 the Checklist section: ids, defaults, add/close rules, approval gate,
                               counts, waiting entries, record-like text, the Markdown view
  drift.py                     open entries that look finished (check reconcile, log, hook)
  repos.py                     the Repos section (one row per work repo), freshness against the base
  project.py                   .sprint.json, sprint folders, item lookup, session bindings, worktree planning
  status.py                    STATUS.md, INDEX.md and the sessions table
tests/test_sprint.py           unit tests
```

### Design rules

- **Deterministic work lives in code; judgment lives in skills.** File formats, STATUS.md, links,
  the sessions view and worktree paths are Python (tested). Reading the tool, choosing the repo and
  writing summaries is the agent's job.
- **The CLI is the only writer of the field table, the Checklist, STATUS.md and INDEX.md.** The
  agent may edit an item's other sections (Summary, Requirements, Standards, Plan) directly.
- **The approval is the person's.** `approve` is the only path to tick 2.1000, and
  `/sprint:approve` has `disable-model-invocation: true`, so the agent can't run the skill.
- **A review tick is checked by code**: a note and a commit per repo are required, reviews are never
  n/a, final reviews must name every repo's current HEAD, and `reviews` finds the stale ones. Which
  skills ran is the agent's report in the note.
- **Size checks are code** (`size`: numstat from the merge base plus untracked files); splitting the
  work into phases is the agent's judgment, approved by the person.
- **The hook never breaks a session.** `sprint.py hook` prints nothing when there is no project, no
  bound item, the item is closed, or anything fails. A session is bound by `/sprint:start`,
  `/sprint:status` and `/sprint:checklist` (`bind`, with `${CLAUDE_SESSION_ID}`), or by working
  inside an item's worktree.
- **The tool is read through the session's connector**, never with stored tokens. Writes to the tool,
  the work repo or GitHub happen only on the person's go.
- **Standard library only**, Python 3.9+. `from __future__ import annotations` in every module.

## Adding a connector

1. Add a `Connector(...)` to `REGISTRY` in `scripts/sprintlib/connectors.py`: name, label, the
   tool's noun and plural for an item, its word for a sprint, the session connector's name,
   settings (name → meaning), required settings, link template and id pattern.
2. Write `references/connectors/<name>.md`: Is it connected? (including how to connect it),
   Settings choices, Reads (active sprint, my items, one item) with the field mapping, Writes.
3. Add a test in `tests/test_sprint.py` (nouns and link), the README table, and the CHANGELOG.

```
python3 -m unittest discover -s plugins/sprint/tests
claude plugin validate plugins/sprint
```
