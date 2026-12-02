# claude-plugins — contributing rules

> **⚠️ THIS REPO IS PUBLIC.** Every file, commit, commit email, branch name, PR title, PR body and
> PR comment can be read by anyone, and stays readable even after a later commit removes it (GitHub
> keeps every PR's commits). Check everything you write here against the rules below **before**
> committing.

Read this file before any change, from any project or session (a personal assistant, a work
assistant, a fresh clone). The plugin internals are in each plugin's `docs/development.md`.

## 1. Nothing from a real company, client or person

The plugins are generic. Nothing that identifies where they're used goes in, not even as an
example:

1. No company, client or product names; no internal tool names, URLs or hostnames
   (e.g. `<company>.atlassian.net`).
2. No real ids: Jira project keys, board ids, ticket numbers, Linear team keys, Trello board ids,
   Slack channel or user ids.
3. No real titles, sprint names, ticket text, meeting topics, people's names or emails.
4. No customer data, ever.

**Examples and test fixtures use neutral placeholders only:** `acme` / `acme.atlassian.net`,
project `PROJ`, team `ENG`, board `12`, "Sprint 42", people "Sam" and "Alex", made-up titles
("Fix the login timeout"). When you copy a real case into a test, rewrite every value.

## 2. Commits

1. Author email: your GitHub **noreply** address (`<id>+<user>@users.noreply.github.com`), set
   for this repo with `git config user.email …`. Never a work email or a machine-generated one
   (`user@Host.local`). Check with `git log --format='%ae' origin/main..` before pushing.
2. Branch names, commit messages and PR text follow rule 1 too.
3. `main` is protected: every change goes through a PR with an approval.

## 3. Before opening a PR

1. Tests pass: `python3 -m unittest discover -s plugins/<name>/tests`.
2. `claude plugin validate .` passes.
3. A behaviour change bumps the version in the plugin's `plugin.json`, `.claude-plugin/marketplace.json`
   and the root `README.md`, with a `CHANGELOG.md` entry.
4. Docs updated: the plugin's README, `docs/`, `references/` and skills that the change makes stale.
5. **Public check** — search the diff for anything rule 1 forbids:
   `git diff origin/main... | grep -inE '<your company>|<your client>|atlassian\.net|@'` with your own
   terms, and read every example and fixture by eye.
