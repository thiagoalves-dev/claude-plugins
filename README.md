# claude-plugins

[Claude Code](https://claude.com/claude-code) plugins by Thiago Alves, published as the marketplace
**`thiago`**.

## Plugins

| Plugin | Version | What it does | Docs |
|---|---|---|---|
| [`todo`](plugins/todo) | 0.12.0 | One to-do list per project. Pulls items in from Trello, Gmail, iCloud, Zoho, Linear, Slack and a phone form, plus your own custom integrations, enabled per project | [README](plugins/todo/README.md) · [integrations](plugins/todo/docs/integrations.md) · [development](plugins/todo/docs/development.md) · [changelog](plugins/todo/CHANGELOG.md) |
| [`plugin-watch`](plugins/plugin-watch) | 0.2.0 | Tells you at session start when an installed plugin is behind its marketplace, and carries plugin requests from the projects that use the plugins to the one that builds them | [README](plugins/plugin-watch/README.md) · [changelog](plugins/plugin-watch/CHANGELOG.md) |
| [`sprint`](plugins/sprint) | 0.11.0 | Sprint work from Jira (Linear next). One logged Markdown file per ticket or issue with requirements, standards and a living checklist (kept in context by a hook), work split into phases with one stacked PR each, worktrees per repo from the approved plan, cleaned up after merge, plus generated STATUS.md and INDEX.md, so any session can resume and nothing is left behind | [README](plugins/sprint/README.md) · [development](plugins/sprint/docs/development.md) · [changelog](plugins/sprint/CHANGELOG.md) |
| [`meeting-notes`](plugins/meeting-notes) | 0.1.0 | Imports meeting notes from Google Drive, Gmail and Slack into one Markdown file per meeting, merged across sources, with an INDEX.md to search them | [README](plugins/meeting-notes/README.md) · [development](plugins/meeting-notes/docs/development.md) · [changelog](plugins/meeting-notes/CHANGELOG.md) |
| [`weekly-planning`](plugins/weekly-planning) | 0.4.0 | Plans a week from your calendars, to-do list and Trello, following your project's own planning instructions, brings up a few old Trello backlog cards to decide on, and creates the work blocks after your go | [README](plugins/weekly-planning/README.md) · [development](plugins/weekly-planning/docs/development.md) · [changelog](plugins/weekly-planning/CHANGELOG.md) |

## Install

```
/plugin marketplace add thiagoalves-dev/claude-plugins
/plugin install todo@thiago
/plugin install plugin-watch@thiago
/plugin install sprint@thiago
/plugin install meeting-notes@thiago
/plugin install weekly-planning@thiago
```

From a local clone (changes show up without pushing; run `/plugin marketplace update thiago`
after editing):

```
/plugin marketplace add <path to your clone>
/plugin install todo@thiago
```

Plugins are installed **user-level**, so they're available in every project. Each plugin decides
what to do per project from that project's own settings (for `todo`: a `.todo.json` at the
project root).

## Repository layout

```
CLAUDE.md                           contributing rules (read first: this repo is public)
.github/pull_request_template.md    the PR checklist
.claude-plugin/marketplace.json     the marketplace: name "thiago", one entry per plugin
plugins/
  <plugin>/
    .claude-plugin/plugin.json      name, version, description
    README.md                       user guide
    CHANGELOG.md                    what changed per version
    docs/                           reference + development docs
    skills/<skill>/SKILL.md         one folder per slash command (/<plugin>:<skill>)
    references/                     extra instructions skills point to
    scripts/                        code the skills run (stdlib Python, no installs)
    tests/                          unit tests
```

## Development

**This repo is public.** Contributing rules: [CLAUDE.md](CLAUDE.md).

```
python3 -m unittest discover -s plugins/todo/tests      # tests
python3 -m unittest discover -s plugins/sprint/tests
python3 -m unittest discover -s plugins/meeting-notes/tests
python3 -m unittest discover -s plugins/weekly-planning/tests
claude plugin validate .                                # marketplace manifest
claude plugin validate plugins/todo                     # one plugin
```

Conventions:

- **Scripts use the Python 3.9+ standard library only.** Nothing to install on a new machine.
- **Skills call scripts through `${CLAUDE_PLUGIN_ROOT}`** and pass the project with `-C <dir>`, so
  a skill works from any working directory.
- **No secrets in the repo.** Credentials stay in each project (gitignored env files); plugins read
  them from the path the project's settings name.
- **Built-in integrations are public services.** Private or company-internal tools are custom
  integrations that live in the project using them.
- **Bump the version** in both `plugins/<plugin>/.claude-plugin/plugin.json` and
  `.claude-plugin/marketplace.json`, and add a `CHANGELOG.md` entry, for every change you ship.

## Adding a plugin

1. Create `plugins/<name>/` with `.claude-plugin/plugin.json` and at least one
   `skills/<skill>/SKILL.md`.
2. Add an entry to `.claude-plugin/marketplace.json`.
3. Write its `README.md` and `CHANGELOG.md`, add it to the table above, run `claude plugin validate`.
