---
description: Check every installed Claude Code plugin against its marketplace right now (skips the 24-hour cache) and show which ones are behind, with the update commands. Use when the person runs /plugin-watch:check or asks "are my plugins up to date?", "any plugin updates?".
allowed-tools: Bash
---

# plugin-watch:check — are my plugins up to date?

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/watch.py" --check`.
2. Show one table: Plugin · Installed · Latest · Status (✅ current, ⬆️ update available, ❔ latest
   unknown — the marketplace couldn't be read).
3. Close with the commands for the ones behind, one per line in a code block:
   `/plugin marketplace update <marketplace>` then `/plugin update <plugin>@<marketplace>`, and
   "restart the session after updating". Nothing behind → "All plugins are current."

Never run `/plugin` commands yourself; the person runs them.
