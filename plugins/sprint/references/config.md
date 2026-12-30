# Project settings (`.sprint.json`)

Every per-project setting lives in `.sprint.json` at the root of the project that holds the sprint
folder. Different companies and teams use different tools, workflows and strategies: all of that is
set here, never in the plugin. `/sprint:connect` fills it in; each section also has its own command.
A section that's missing uses its defaults (or, for optional features, leaves them off).

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`

| Section | What it sets | Default | Change it with |
|---|---|---|---|
| `connector`, `settings` | The tool (Jira, Linear) and its required settings (site, project, board / workspace, team) | — (required) | `SPRINT init <connector> --set key=value` |
| `dir` | The sprints folder | `sprints` | `init --dir` |
| `repos` | Where work repos are cloned | `~/Coding` | `init --repos` |
| `worktree`, `branch` | Path and branch templates (`{repo}`, `{id}`, `{slug}`); a repo's own rules win | `~/Coding/worktrees/{repo}-{id}`, `{id}/{slug}` | `init --worktree`, `--branch` |
| `statuses` | The team's status names: `in_progress` (where `/sprint:start` moves an item), `on_stage` (where it goes once on staging, ready for QA) | unset: found from the tool the first time | `SPRINT statuses --in-progress "<name>" --on-stage "<name>"` |
| `pull_requests` | `stack` (one stacked PR per phase), `max_lines`, `max_files` | `true`, 400, 15 | `SPRINT pr-config` |
| `review` | `level` for `/code-review`, `rules`: company rule files every review checks against | `high`, none | `SPRINT review-config` |
| `environments` | Per repo: `setup` and `teardown` commands for a worktree's local environment | none: the repo's own docs | edit the file |
| `priorities` | `order`: priority names, highest first; `unset_as`: where an item without a priority sorts in `/sprint:list` (one of the names, in board order with those) | the tool's names (Jira: Highest…Lowest; Linear: Urgent…Low); unset items last | `SPRINT priority-config --order A,B,… --unset-as Medium` |
| `points` | The story-points strategy (below) | off | `SPRINT points-config` |

## `points` — story points

Off unless the section is there. On, every new item gets two entries: **2.1000.1** story points
estimated (under the plan approval, so `/sprint:approve` asks for it) and **5.1005.1** story points
reviewed (under the last entry). Both need the person's answer: a value or an explicit "skip"; they
never pass silently.

```json
"points": {
  "enabled": true,
  "estimate_field": "customfield_10016",
  "actual_field": "customfield_10020",
  "overwrite_estimate": false,
  "scale": [1, 2, 3, 5, 8, 13, 21],
  "meanings": {"1": "trivial", "2": "small", "3": "a few hours", "5": "about a day",
               "8": "a couple of days", "13": "most of a week", "21": "too big: split it"},
  "split_from": 21,
  "guidance": "Points measure complexity, not hours. Estimate the work as the team does it today."
}
```

| Key | Meaning |
|---|---|
| `enabled` | On or off. `points-config --disable` also marks the open points entries of active items n/a |
| `estimate_field` | The tool field for the estimate (Jira: a custom field id; Linear: `estimate`) |
| `actual_field` | The field for the final value; empty → one-field mode |
| `overwrite_estimate` | One-field mode only: the final value replaces the estimate (default: the estimate is kept) |
| `scale` | The allowed values; anything else is refused |
| `meanings` | What each value means for this team, shown when suggesting |
| `split_from` | From this value on, the suggestion also proposes splitting the item |
| `guidance` | Free text the suggestion follows (how to count AI help, what to include…) |

**How it runs:** after the plan is written, read the item's current points from the tool and suggest
a value with a one-line reason from the plan, the scale, the meanings and the guidance, also when a
value is already set (keep it or change it). The person accepts, changes or says skip:
`SPRINT points <ID> estimate <value>|skip [--reason "<why>"]`. It answers with the field to write
(`write`); write it to the tool then (the person's answer is the go). Before the last entry, compare
the work done with the estimate and suggest the final value the same way: `SPRINT points <ID> final
<value>|skip`; `write` is the actual field, the estimate field when `overwrite_estimate` is on, or
nothing (the estimate is kept).
