# plugin-watch

Tells you when an installed Claude Code plugin is behind its marketplace, so every assistant (in any
project, on any machine) runs the current version of its plugins.

## What it does

- **At session start** (a `SessionStart` hook, run by Claude Code itself): reads the plugins
  installed on this machine and compares each with the latest version in its marketplace. If any
  is behind, you see one line, and the assistant repeats it at the top of its first reply:

  ```
  Plugin updates available: todo@thiago 0.6.0 → 0.7.0. Run /plugin marketplace update thiago ·
  /plugin update todo@thiago, then restart the session.
  ```

  Nothing behind → silent. Any error → silent (it never gets in the way of a session).
- **`/plugin-watch:check`**: a full report right now (skips the cache), one row per plugin.

It never updates anything itself: you run the `/plugin` commands.

## How it finds the latest version

| Marketplace source | Read from |
|---|---|
| Local directory | The folder on disk (always current) |
| GitHub (`owner/repo`, or a github.com git URL) | `raw.githubusercontent.com`, then `gh api` (private repos), then Claude Code's local copy |
| Other git hosts | Claude Code's local copy |

The version is the marketplace entry's `version`, else the plugin's own `.claude-plugin/plugin.json`.
A plugin installed before it had a version (Claude Code records a git sha) counts as behind once
the marketplace names a release. Remote lookups are cached for **24 hours** per machine
(`<config dir>/plugin-watch/cache.json`), so a session start costs at most one request per
marketplace per day. The config dir is `$CLAUDE_CONFIG_DIR`, else `~/.claude`.

## Install

```
/plugin install plugin-watch@thiago
```

Then restart the session. Pair it with auto-update for the marketplace (`/plugin` → Marketplaces →
Enable auto-update): plugin-watch then only speaks up when an update didn't land.

## Development

`python3 -m unittest discover plugins/plugin-watch/tests` (standard library only, no network).
For plugin authors: **bump the version on every change** (plugin.json and the marketplace entry);
plugin-watch, like Claude Code's own updater, compares versions.
