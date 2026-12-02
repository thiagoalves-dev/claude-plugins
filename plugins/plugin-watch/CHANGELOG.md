# Changelog

## 0.2.0 — 2026-12-02

- **Plugin requests.** `/plugin-watch:request` files a request from the project that uses a plugin
  (Problem, Expected, Repro, and a neutral Public summary); `/plugin-watch:requests` lists them in
  the project that builds the plugins, from GitHub folders (`gh api`) or local ones, and closes them
  with the version that shipped the change, writing back to the source.
- A second `SessionStart` hook: one line when requests are open, only in a project with
  `request_sources`.

## 0.1.0 — 2026-11-30

- First version: `SessionStart` hook that reports installed plugins behind their marketplace (one
  line, with the `/plugin` commands), 24-hour cache for remote marketplaces, `/plugin-watch:check`
  for a full report.
