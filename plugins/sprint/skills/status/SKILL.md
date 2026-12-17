---
description: Overview of the current sprint and of the item this session works on — sync with the tool (Jira, Linear…), show where things stopped and the next step, and resume work after a restart. Use when the person runs /sprint:status, says "let's continue my sprint", "where were we", "resume", or opens a sprint session.
argument-hint: "[<ID>]"
allowed-tools: Bash Read Write Edit Grep Glob AskUserQuestion
---

# sprint:status — this session's work, and how to resume it

`SPRINT = python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sprint.py" -C <project root>`. No `.sprint.json`
→ say so and suggest `/sprint:connect`. Stop.

1. **Pull** the project holding the logs if its rules say to (e.g. `git pull`), so another
   machine's or session's updates are in.
2. **Sync** with the tool: [sync.md](../../references/sync.md).
3. **This session's item:**
   - an `<ID>` argument, an item this session already worked on in this conversation, or the one
     it is bound to (`SPRINT which --session ${CLAUDE_SESSION_ID}`) → that one;
   - otherwise the items in progress (`SPRINT sessions --json`): none → the next Not started item in
     the agreed order is the proposal; one → that one; several → ask which one this session takes
     (numbered list with each one's where it stopped), unless the person already said.
   Then `SPRINT bind <ID> --session ${CLAUDE_SESSION_ID}`, so the `sprint` hook keeps its
   requirements and standards in the context.
4. **Read it in full:** `SPRINT show <ID>` (Requirements, Standards, Plan, Checklist, Decisions,
   the whole Log). If it has a worktree,
   run `git -C <worktree> status --short` and `git -C <worktree> log --oneline -5`, and compare with
   the log: work done after the last log line (uncommitted changes, new commits) is logged now as
   "Found on resume: …", never lost.
5. **Show** — in this order, short:
   - items with a ⚠️ Attention flag first (`## Needs attention` in `SPRINT sprint`): each with its
     flag and the proposal to set it Paused or Dropped, on the person's go; then this item's open
     ⚠️ checklist entries;
   - bold first line: the item (link, title) and its status, local and in the tool;
   - where it stopped and the next step, from the file (plus anything found in step 4);
   - the repos (`SPRINT repo list <ID>`) and how far each worktree is behind its base
     (`SPRINT fresh <ID>`), one line each; behind → propose the rebase entry;
   - final reviews made stale by a later commit (`SPRINT reviews <ID> --reopen` reopens them and
     says which) → they run again before anything else in section 4;
   - the plan not approved yet (2.1000 open) → say so and ask the person to run `/sprint:approve`;
   - the checklist as counts only, one line: "150 items · 120 done · 30 left · 80%"
     (`SPRINT checklist <ID> --json` → `summary`); the entries are `/sprint:checklist`'s job;
   - the sprint: `SPRINT sprint` table rows that matter (other open items, order), and open questions;
   - one closing line: `➡️ <next step>` or `❓ <the question that is the person's>`.

From here on, every step on this item is logged as [logging.md](../../references/logging.md) says,
and the checklist kept as [checklist.md](../../references/checklist.md) says.
