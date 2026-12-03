# Changelog

## 0.1.0 — 2026-12-03

- First version: `/meeting-notes:import` reads Google Drive, Gmail and Slack through the session's
  connectors and writes one Markdown file per meeting (front matter + Summary, Decisions, Action
  items, Transcript, Notes), deduped by source id and merged across sources, with a generated
  `INDEX.md`. Optional link to your own meeting files and hand-off of action items to `todo`.
