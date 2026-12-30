#!/usr/bin/env python3
"""sprint — sprint work, one Markdown file per item, logged so a session can resume anywhere.

  connectors [--json]                     supported tools (Jira, Linear…) and what each calls an item
  init CONNECTOR [--set KEY=VALUE]... [--dir D] [--repos D] [--worktree T] [--branch T]
                                          set up or change .sprint.json
  config                                  settings, connector and current sprint, as JSON
  sprint-new --name N --start D [--end D] [--goal G]
                                          new sprint folder (named by its start date)
  sprint [--json]                         the current sprint: meta and items
  order ID [ID...]                        agreed order of the current sprint's items
  question add TEXT | question resolve N  open questions of the current sprint
  add ID --title T [--url U] [--type T] [--priority P] [--tool-status S] [--repo R]
         [--summary TEXT]                 new item file in the current sprint
  update ID [--tool-status S] [--type T] [--priority P] [--assignee A] [--mine yes|no]
            [--in-sprint yes|no] [--by WHO] [--at WHEN]
                                          sync one tracked item: logs status and assignee changes,
                                          flags (Attention) when it's no longer the person's or
                                          left the sprint
  carry ID                                move an unfinished item into the current sprint
  show ID                                 one item as JSON
  set ID --field NAME=VALUE...            change fields (Local status, Worktree, Branch, PR…)
  log ID TEXT [--stopped S] [--next N] [--status S] [--ack-open]
                                          dated line in the item's Log; updates where it stopped.
                                          Refused while open entries look finished (check
                                          reconcile), unless --ack-open
  decide ID TEXT                          a decision: added to Decisions and to the Log
  status                                  rewrite and print the current sprint's STATUS.md
  sessions [--json]                       every item in progress, across all sprints
  worktree ID --repo R [--slug S]         planned repo path, worktree path and branch (creates nothing)
  render                                  rewrite STATUS.md of every sprint and INDEX.md

  check seed ID                           the default checklist (add does this for new items)
  check add ID UNDER TEXT [--flag] [--from N] [--done [--evidence E]] [--open]
                                          (options after the text) new entry under section UNDER
                                          (3) or entry UNDER (1.3); --flag marks it ⚠️, --from ties
                                          it to entry N; --done adds it ticked (a result recorded
                                          after the fact). Text that reads as finished work
                                          ("Merged…", "…passed") is refused open: --done, sprint
                                          log, or --open when it really is work still to do
  check phase ID TITLE [--repo R]         Phase N in Phases: 3.N.1 Building, 3.N.2 Testing (tests,
                                          code review, security review), 3.N.3 Closing (comment
                                          cleanup, size + stacked PR, review comments)
  check finding ID TEXT --from 4.N [--repo R] [--done [--evidence E]] [--open]
                                          a global Testing finding: a fix in the open "Testing" phase
                                          (of that repo; created when there is none)
  approve ID [--note TEXT]                the person approved the plan: ticks 2.1000 (the only way)
  repo add ID --repo R --base B [--slug S] [--worktree P] [--branch N]
  repo list ID | repo drop ID --repo R    the item's work repos (## Repos): worktree, branch, base
  fresh ID [--repo R] [--against REF] [--no-fetch]
                                          commits each worktree is behind its base (or REF)
  env ID setup|teardown [--repo R]        the project's local-environment commands per repo,
                                          placeholders filled (runs nothing)
  check reconcile ID [--apply N,...|all] [--offline]
                                          open entries that look finished (a record of done work,
                                          a merged PR, an existing commit, a recorded decision, a
                                          phase step with proof), numbered; --apply ticks them
  check wait ID N [--on WHO] | check unwait ID N
                                          an open entry waiting on someone else (PR review, CI, a
                                          person): counted apart from the work left
  check done ID N [--evidence E] [--note TEXT --commit REPO=SHA...] | check na ID N | check reopen ID N
  check edit ID N TEXT                    a review step (code / security, phase or final) is ticked
                                          only with --note (skills, level, rules, findings) and a
                                          --commit per repo reviewed; final reviews need every
                                          repo's current HEAD
  review-config [--level L] [--add-rule PATH] [--drop-rule PATH]
                                          /code-review level (default high) and company rule files
  review-context [ID]                     everything a review checks against: level, each repo's
                                          HEAD and rule files, company rules, Standards, Requirements
  reviews ID [--reopen]                   ticked final reviews made stale by a later commit
  size --base REF [--path DIR]            lines and files changed from REF's merge base to the
                                          working tree, against the PR size limits
  queue [--json] < ROWS.json               the not-started list: reads the person's not-started
                                          items of the current sprint (JSON list in board order:
                                          id, title, type, priority, points), sorts them by priority
                                          (board order inside one), prints the table and keeps it
                                          for `queue-row`
  queue-row N                             the item at row N of the last list
  priority-config [--order A,B,…|tool] [--unset-as NAME|last]
                                          show or change the priority order and where items
                                          without a priority sort
  points ID estimate|final VALUE|skip [--reason TEXT]
                                          the person's answer on story points: records it on the
                                          item, ticks the points entry and says which tool field to
                                          write (only with a points strategy in .sprint.json)
  points-config [--enable|--disable] [--estimate-field F] [--actual-field F|none]
                [--overwrite yes|no] [--scale 1,2,3,…] [--meaning N=TEXT]... [--split-from N|none]
                [--guidance TEXT]         show or change the story-points strategy; --disable marks
                                          the open points entries of active items n/a
  statuses [--in-progress NAME] [--on-stage NAME]
                                          show or set the tool's status names this project uses
                                          (in_progress: where /sprint:start moves an item; on_stage:
                                          where it goes once it's on staging, ready for QA)
  pr-config [--stack yes|no] [--max-lines N] [--max-files N]
                                          show or change the pull-request settings
  checklist [ID] [--all] [--json] [--session S] [--cwd D]
                                          the checklist, open entries only unless --all; with no
                                          ID, the item this session is bound to
  bind ID [--session S]                   this Claude Code session works on ID
  which [--session S] [--cwd D]           the item a session works on
                                          (--session defaults to $CLAUDE_CODE_SESSION_ID, --cwd to
                                          the current directory, matched against item worktrees)
  hook                                    Claude Code hook (stdin JSON): adds the bound item's
                                          requirements, standards and ⚠️ entries to the context

`set`/`log` refuse Local status=Done while the checklist has open entries, unless --force.

Global: -C DIR runs as if started in DIR. Output is JSON unless noted. Every write rewrites the
STATUS.md of the item's sprint.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sprintlib import connectors  # noqa: E402
from sprintlib import drift  # noqa: E402
from sprintlib import repos as repolib  # noqa: E402
from sprintlib.checklist import Checklist, ChecklistError, bar, record_word, render_view  # noqa: E402
from sprintlib.item import CLOSED, EMPTY, FormatError, Item  # noqa: E402
from sprintlib.project import REVIEW_LEVELS, NoProject, NoSprint, Project, stamp  # noqa: E402
from sprintlib.status import (render_status, session_rows, sessions_table, write_index,  # noqa: E402
                              write_status)


QUIET = CLOSED | {"Paused"}  # statuses that need no flag: the person already decided
UNASSIGNED = "Unassigned"


def out(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def fail(msg: str, code: int = 1):
    print(json.dumps({"error": msg}, ensure_ascii=False), file=sys.stderr)
    sys.exit(code)


def kv(pairs, sep="="):
    res = {}
    for p in pairs or []:
        if sep not in p:
            fail(f"expected NAME{sep}VALUE, got {p!r}")
        k, v = p.split(sep, 1)
        res[k.strip()] = v.strip()
    return res


def apply_status(item: Item, status: str, force: bool = False) -> None:
    if status == "Done" and not force:
        left = Checklist.parse(item.sections.get("Checklist", "")).open()
        if left:
            raise FormatError(f"{item.id} has {len(left)} open checklist entries ("
                              + ", ".join(e.key for e in left[:10]) + ("…" if len(left) > 10 else "")
                              + "); close them, or pass --force when the person says to finish anyway")
    item.set("Local status", status)
    if status == "In progress" and not item.get("Started"):
        item.set("Started", stamp()[:10])
    if status in CLOSED and not item.get("Finished"):
        item.set("Finished", stamp()[:10])
    if status in QUIET:
        item.set("Attention", "")  # the person decided: paused, dropped or done


def yes(v):
    return None if v is None else v.lower() in ("yes", "y", "true", "1")


def attention_for(item: Item, mine, in_sprint, by: str, at: str) -> str:
    """The flag an item needs now: no longer the person's, or out of the sprint. Keeps the
    existing text (with its who/when) while the reason stays the same."""
    if item.status in QUIET:
        return ""
    if mine is None and in_sprint is None:  # nothing read about it: leave the flag as it is
        return item.get("Attention")
    reasons = []
    if mine is False:
        who = item.get("Assignee")
        reasons.append(f"Reassigned to {who}" if who and who != UNASSIGNED else "Unassigned from you")
    if in_sprint is False:
        reasons.append("Moved out of the sprint")
    if not reasons:
        return ""
    base = "; ".join(reasons)
    current = item.get("Attention")
    if current.startswith(base):
        return current
    meta = (f" on {at}" if at else "") + (f" by {by}" if by else "")
    return f"{base}{meta}: pause or drop?"


def save(proj: Project, item: Item, sprint=None) -> Path:
    path = proj.save_item(item, sprint)
    write_status(proj, path.parent)
    return path


def cmd_connectors(proj, a):
    rows = []
    current = None
    try:
        current = Project.load(a.C).config["connector"]
    except (NoProject, KeyError):
        pass
    for c in connectors.REGISTRY.values():
        d = c.describe()
        d["configured"] = c.name == current
        rows.append(d)
    if a.json:
        return out(rows)
    print("| Connector | Calls items | Sprints are | Session connector | Settings | Here |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['label']} | {r['plural']} | {r['sprint_word']}s | {r['session_connector']} | "
              f"{', '.join(r['settings'])} | {'✅ configured' if r['configured'] else '—'} |")


def cmd_init(_, a):
    root = Path(a.C or ".").resolve()
    try:
        proj = Project.init(root, a.connector, kv(a.set), dir=a.dir, repos=a.repos,
                            worktree=a.worktree, branch=a.branch)
    except (KeyError, ValueError) as e:
        fail(str(e))
    out({"ok": True, "config": str(proj.config_path), **proj.config})


def cmd_config(proj, a):
    conn = proj.connector
    cfg = dict(proj.config)
    cfg["connector_info"] = conn.describe()
    try:
        cfg["current_sprint"] = str(proj.current_sprint())
    except NoSprint:
        cfg["current_sprint"] = None
    out(cfg)


def cmd_sprint_new(proj, a):
    try:
        d = proj.new_sprint(a.name, a.start, a.end or "", a.goal or "")
    except ValueError as e:
        fail(str(e))
    write_status(proj, d)
    out({"ok": True, "sprint": str(d)})


def cmd_sprint(proj, a):
    d = proj.current_sprint()
    meta = proj.meta(d)
    items = [it.to_dict() for it in proj.items(d)]
    if a.json:
        return out({"folder": str(d), "meta": meta, "items": items})
    print(render_status(proj, d), end="")


def cmd_order(proj, a):
    d = proj.current_sprint()
    meta = proj.meta(d)
    meta["order"] = list(a.ids) + [i for i in meta["order"] if i not in a.ids]
    proj.save_meta(d, meta)
    write_status(proj, d)
    out({"ok": True, "order": meta["order"]})


def cmd_question(proj, a):
    d = proj.current_sprint()
    meta = proj.meta(d)
    if a.action == "add":
        meta["questions"].append(" ".join(a.text))
    else:
        n = int(a.text[0]) - 1
        if not 0 <= n < len(meta["questions"]):
            fail(f"no question {n + 1}")
        meta["questions"].pop(n)
    proj.save_meta(d, meta)
    write_status(proj, d)
    out({"ok": True, "questions": meta["questions"]})


def cmd_add(proj, a):
    conn = proj.connector
    if not conn.valid_id(a.id):
        fail(f"{a.id!r} does not look like a {conn.label} {conn.noun} id")
    try:
        d, p = proj.find(a.id)
        fail(f"{a.id} already has a file: {p}" + ("" if d == proj.current_sprint() else
             " (an earlier sprint: use `carry` to move it here)"))
    except KeyError:
        pass
    d = proj.current_sprint()
    item = Item(id=a.id, title=a.title)
    item.set("Link", a.url or proj.url(a.id) or "")
    for field, val in (("Type", a.type), ("Priority", a.priority), ("Assignee", a.assignee),
                       ("Tool status", a.tool_status), ("Repo", a.repo)):
        if val:
            item.set(field, val)
    item.set("Local status", "Not started")
    if a.summary:
        item.sections["Summary"] = a.summary
    cl = Checklist()
    cl.seed(conn.noun, conn.label)
    if proj.points["enabled"]:
        cl.add_points()
    item.sections["Checklist"] = cl.render()
    item.append("Log", f"- {stamp()} — File created from {conn.label}, with the default checklist.")
    path = save(proj, item, d)
    meta = proj.meta(d)
    if a.id not in meta["order"]:
        meta["order"].append(a.id)
        proj.save_meta(d, meta)
        write_status(proj, d)
    out({"ok": True, "file": str(path)})


def cmd_update(proj, a):
    """Bring one tracked item up to date with what sync read from the tool."""
    conn = proj.connector
    item = load(proj, a.id)
    changes, by_at = [], (f" on {a.at}" if a.at else "") + (f" by {a.by}" if a.by else "")
    for field, val in (("Type", a.type), ("Priority", a.priority)):
        if val and val != item.get(field):
            changes.append(f"{field}: {item.get(field) or EMPTY} → {val}")
            item.set(field, val)
    if a.tool_status and a.tool_status != item.get("Tool status"):
        old = item.get("Tool status")
        item.set("Tool status", a.tool_status)
        if old:
            line = f"{conn.label} status: {old} → {a.tool_status}"
            changes.append(line)
            item.append("Log", f"- {stamp()} — {line}.")
    if a.assignee is not None:
        new = a.assignee or UNASSIGNED
        old = item.get("Assignee")
        item.set("Assignee", new)
        if old and old != new:
            line = f"Assignee: {old} → {new}{by_at}"
            changes.append(line)
            item.append("Log", f"- {stamp()} — {line}.")
    merged = yes(a.merged)
    if merged is not None and merged != bool(item.get("Merged")):
        item.set("Merged", stamp()[:10] if merged else "")
        line = "Every PR merged" if merged else "PRs no longer all merged"
        changes.append(line)
        item.append("Log", f"- {stamp()} — {line}.")
    in_sprint = yes(a.in_sprint)
    before = item.get("Attention")
    flag = attention_for(item, yes(a.mine), in_sprint, a.by or "", a.at or "")
    if flag != before:
        item.set("Attention", flag)
        if flag:
            changes.append(f"⚠️ {flag}")
            item.append("Log", f"- {stamp()} — ⚠️ {flag}")
        else:
            changes.append("Attention cleared")
            item.append("Log", f"- {stamp()} — Attention cleared (yours again and in the sprint).")
    save(proj, item)
    out({"ok": True, "id": a.id, "changes": changes, "attention": item.get("Attention")})


def cmd_carry(proj, a):
    cur = proj.current_sprint()
    try:
        d, p = proj.find(a.id)
    except KeyError as e:
        fail(str(e))
    if d == cur:
        fail(f"{a.id} is already in the current sprint")
    item = proj.load_item(a.id)
    if item.status in CLOSED:
        fail(f"{a.id} is {item.status}; nothing to carry")
    item.append("Log", f"- {stamp()} — Carried over from sprint {d.name}.")
    p.unlink()
    path = save(proj, item, cur)
    meta = proj.meta(cur)
    if a.id not in meta["order"]:
        meta["order"].append(a.id)
        proj.save_meta(cur, meta)
    write_status(proj, d)
    write_status(proj, cur)
    out({"ok": True, "file": str(path)})


def load(proj, item_id) -> Item:
    try:
        return proj.load_item(item_id)
    except KeyError as e:
        fail(str(e))


def cmd_show(proj, a):
    item = load(proj, a.id)
    d = item.to_dict()
    d["file"] = str(proj.find(a.id)[1])
    out(d)


def cmd_set(proj, a):
    item = load(proj, a.id)
    try:
        for k, v in kv(a.field).items():
            if k == "Local status":
                apply_status(item, v, a.force)
            else:
                item.set(k, v)
    except FormatError as e:
        fail(str(e))
    save(proj, item)
    out({"ok": True, "fields": item.to_dict()["fields"]})


def drift_candidates(item: Item, network: bool = True):
    cl = checklist_of(item)
    probe = drift.Probe(repolib.parse(item), network=network)
    return cl, drift.find(cl, item.sections.get("Decisions", ""), probe)


def cmd_log(proj, a):
    item = load(proj, a.id)
    if not a.ack_open:
        _, cands = drift_candidates(item)
        found = drift.strong(cands)
        if found:
            print(json.dumps({"error": f"{len(found)} open checklist entries look finished: tick what is "
                              "done before logging where you stopped (`check reconcile "
                              f"{item.id} --apply …`), or pass --ack-open if they really are still open",
                              "candidates": [c.to_dict(n) for n, c in enumerate(cands, 1) if c.strong]},
                             ensure_ascii=False, indent=2), file=sys.stderr)
            sys.exit(1)
    try:
        if a.status:
            apply_status(item, a.status, a.force)
        if a.stopped is not None:
            item.set("Where it stopped", a.stopped)
        if a.next is not None:
            item.set("Next step", a.next)
    except FormatError as e:
        fail(str(e))
    item.append("Log", f"- {stamp()} — {' '.join(a.text)}")
    save(proj, item)
    out({"ok": True, "logged": item.sections["Log"].splitlines()[-1]})


def cmd_decide(proj, a):
    item = load(proj, a.id)
    text = " ".join(a.text)
    item.append("Decisions", f"- {stamp()[:10]} — {text}")
    item.append("Log", f"- {stamp()} — Decision: {text}")
    save(proj, item)
    out({"ok": True})


def cmd_status(proj, a):
    d = proj.current_sprint()
    print(write_status(proj, d).read_text(), end="")


def cmd_sessions(proj, a):
    if a.json:
        return out(session_rows(proj))
    print(sessions_table(proj))


def cmd_worktree(proj, a):
    item = load(proj, a.id)
    out(proj.worktree_plan(item, a.repo, a.slug or ""))


def cmd_render(proj, a):
    for d in proj.sprint_dirs():
        write_status(proj, d)
    write_index(proj)
    out({"ok": True, "sprints": [d.name for d in proj.sprint_dirs()]})


def checklist_of(item: Item) -> Checklist:
    return Checklist.parse(item.sections.get("Checklist", ""))


RECORD_HELP = ("reads as finished work (“{w}”): add it already ticked with --done [--evidence <sha|PR|command>], "
               "or write it in the log (`sprint log`); pass --open only if it really is work still to do")


def guard_record(a, text: str) -> None:
    if a.done or a.open or a.flag:
        return
    w = record_word(text)
    if w:
        fail(f"“{text}” " + RECORD_HELP.format(w=w))


def cmd_reconcile(proj, a):
    item = load(proj, a.id)
    cl, cands = drift_candidates(item, network=not a.offline)
    if not a.apply:
        return out({"id": item.id, "summary": cl.summary(),
                    "candidates": [c.to_dict(n) for n, c in enumerate(cands, 1)]})
    try:
        picks = drift.parse_picks(a.apply, len(cands))
    except ValueError as e:
        fail(str(e))
    ticked, skipped = drift.apply(cl, cands, picks)
    if ticked:
        item.sections["Checklist"] = cl.render()
        item.append("Log", f"- {stamp()} — Checklist reconciled: ticked "
                    + ", ".join(k for k, _ in ticked) + ".")
        save(proj, item)
    out({"ok": True, "ticked": [{"id": k, "evidence": ev} for k, ev in ticked],
         "skipped": [{"id": k, "reason": r} for k, r in skipped], "summary": cl.summary()})


def cmd_check(proj, a):
    if a.action == "reconcile":
        return cmd_reconcile(proj, a)
    item = load(proj, a.id)
    cl = checklist_of(item)
    conn = proj.connector
    warning = ""
    try:
        if a.action == "seed":
            cl.seed(conn.noun, conn.label)
            line, res = "Default checklist created.", {"entries": len(cl.entries)}
        elif a.action == "add":
            if len(a.args) < 2:
                fail("check add needs UNDER and TEXT")
            text = " ".join(a.args[1:])
            guard_record(a, text)
            twin = None if a.done else cl.duplicate_of(a.args[0], text)
            e = cl.add(a.args[0], text, flag=a.flag, source=a.source, done=a.done, evidence=a.evidence or "")
            line = f"Checklist: added {e.key} {e.text}" + (" (ticked)" if a.done else "")
            res = {"entry": e.to_dict()}
            if twin:
                warning = (f"{e.key} repeats the phase's own step {twin.key} “{twin.plain}”: tick that one "
                           f"(`check done {item.id} {twin.key}`) and use `check edit` for detail instead")
        elif a.action == "phase":
            if not a.args:
                fail("check phase needs a TITLE")
            made = cl.add_phase(" ".join(a.args), a.repo or "")
            line = f"Checklist: added {made[0].key} {made[0].text} ({len(made) - 1} steps)"
            res = {"entry": made[0].to_dict(), "steps": [e.to_dict() for e in made[1:]]}
        elif a.action == "finding":
            if not a.args or not a.source:
                fail("check finding needs --from <section 4 entry> and TEXT")
            guard_record(a, " ".join(a.args))
            e, created = cl.add_testing_finding(" ".join(a.args), a.source, a.repo or "", done=a.done,
                                                evidence=a.evidence or "")
            line = (f"Checklist: added {e.key} {e.text}"
                    + (" (new Testing phase)" if created else ""))
            res = {"entry": e.to_dict(), "new_phase": created}
        elif a.action in ("done", "na", "reopen"):
            if len(a.args) != 1:
                fail(f"check {a.action} needs one entry number")
            if a.action == "reopen":
                e = cl.reopen(a.args[0])
            else:
                commits = kv(a.commit) if a.commit else {}
                target = cl.get(a.args[0])
                if a.action == "done" and target.final_review:
                    heads = current_heads(item)
                    wrong = [f"{r} is at {h[:12]}" for r, h in heads.items()
                             if not commits.get(r) or not (h.startswith(commits[r]) or commits[r].startswith(h))]
                    if wrong:
                        fail(f"{target.key} reviews the whole change on the latest commit of every repo: "
                             + "; ".join(wrong) + " — review that and pass it with --commit")
                e = cl.close(a.args[0], na=a.action == "na", note=a.note or "", commits=commits,
                             evidence=a.evidence or "")
            verb = {"done": "ticked", "na": "marked n/a", "reopen": "reopened"}[a.action]
            line, res = f"Checklist: {verb} {e.key} {e.text}", {"entry": e.to_dict()}
        elif a.action in ("wait", "unwait"):
            if len(a.args) != 1:
                fail(f"check {a.action} needs one entry number")
            e = cl.wait(a.args[0], a.on or "PR review") if a.action == "wait" else cl.unwait(a.args[0])
            line = (f"Checklist: {e.key} waiting on {e.waiting_on}" if a.action == "wait"
                    else f"Checklist: {e.key} no longer waiting")
            res = {"entry": e.to_dict()}
        else:  # edit
            if len(a.args) < 2:
                fail("check edit needs N and TEXT")
            e = cl.edit(a.args[0], " ".join(a.args[1:]))
            line, res = f"Checklist: {e.key} now reads: {e.text}", {"entry": e.to_dict()}
    except ChecklistError as err:
        fail(str(err))
    item.sections["Checklist"] = cl.render()
    item.append("Log", f"- {stamp()} — {line}")
    save(proj, item)
    if warning:
        res["warning"] = warning
    out({"ok": True, **res, "progress": cl.progress(), "summary": cl.summary()})


def session_id(given):
    """The Claude Code session: --session, else the env var Claude Code sets for its commands."""
    return given or os.environ.get("CLAUDE_CODE_SESSION_ID") or None


def resolve(proj, item_id, session=None, cwd=None) -> str:
    found = item_id or proj.bound(session_id(session), cwd or os.getcwd())
    if not found:
        fail("no item given and this session isn't bound to one: pass the id, or run "
             "/sprint:start or /sprint:status first")
    return found


def cmd_checklist(proj, a):
    item = load(proj, resolve(proj, a.id, a.session, a.cwd))
    cl = checklist_of(item)
    rows = cl.view(everything=a.all)
    if a.json:
        return out({"id": item.id, "title": item.title, "progress": cl.progress(),
                    "summary": cl.summary(), "phases": cl.phase_line(),
                    "entries": [e.to_dict() for e in rows]})
    if not cl:
        print(f"**{item.id} — {item.title}**\n\nNo checklist yet (`check seed` creates the default one).")
        return
    pr = cl.progress()
    wait = f" · ⏳ {pr['waiting']} waiting" if pr["waiting"] else ""
    print(f"**{item.id} — {item.title}**")
    print("")
    print(f"`{bar(pr['done'], pr['total'], 20)}` **{pr['percent']}%** · {pr['done']} of {pr['total']} done · "
          f"{pr['open']} left{wait}")
    print("")
    if not cl.open():
        print("✅ Every entry is closed.")
        if not a.all:
            return
        print("")
    print("\n".join(render_view(cl, everything=a.all)))


def git_size(path: str, base: str) -> dict:
    import subprocess
    def git(*args):
        r = subprocess.run(["git", "-C", path, *args], capture_output=True, text=True)
        if r.returncode:
            fail(f"git {' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
        return r.stdout
    mb = git("merge-base", base, "HEAD").strip()
    lines = files = 0
    for row in git("diff", "--numstat", mb).splitlines():
        add, rem, _ = row.split("\t", 2)
        files += 1
        lines += (int(add) if add.isdigit() else 0) + (int(rem) if rem.isdigit() else 0)
    untracked = [f for f in git("ls-files", "--others", "--exclude-standard").splitlines() if f]
    for f in untracked:
        files += 1
        try:
            lines += sum(1 for _ in open(Path(path) / f, errors="ignore"))
        except OSError:
            pass
    return {"base": base, "merge_base": mb, "lines": lines, "files": files}


def cmd_size(proj, a):
    res = git_size(a.path or os.getcwd(), a.base)
    lim = proj.pull_requests
    over = []
    if res["lines"] > lim["max_lines"]:
        over.append(f"{res['lines']} lines > {lim['max_lines']}")
    if res["files"] > lim["max_files"]:
        over.append(f"{res['files']} files > {lim['max_files']}")
    out({**res, "max_lines": lim["max_lines"], "max_files": lim["max_files"],
         "within_limits": not over, "over": over})


def current_heads(item: Item) -> dict:
    """{repo: HEAD sha} for every repo of the item whose worktree is on disk."""
    return {r.repo: h for r in repolib.parse(item) for h in [repolib.head(r)] if h}


RULE_FILES = ("CLAUDE.md", "AGENTS.md", "CONTRIBUTING.md", ".github/pull_request_template.md")


def cmd_review_config(proj, a):
    cur = dict(proj.config.get("review") or {})
    if a.level is not None:
        if a.level not in REVIEW_LEVELS:
            fail(f"level must be one of: {', '.join(REVIEW_LEVELS)}")
        cur["level"] = a.level
    rules = list(cur.get("rules") or [])
    for r in a.add_rule or []:
        if r not in rules:
            rules.append(r)
    for r in a.drop_rule or []:
        if r not in rules:
            fail(f"{r} isn't in the review rules")
        rules.remove(r)
    if a.add_rule or a.drop_rule:
        cur["rules"] = rules
    if cur != (proj.config.get("review") or {}):
        proj.config["review"] = cur
        proj.save_config()
    out(proj.review)


def cmd_review_context(proj, a):
    item = load(proj, resolve(proj, a.id))
    cfg = proj.review
    repos_out = []
    for r in repolib.parse(item):
        p = r.path()
        files = [str(p / f) for f in RULE_FILES if p and (p / f).is_file()]
        if p and (p / ".ai").is_dir():
            files += sorted(str(f) for f in (p / ".ai").rglob("*.md"))
        repos_out.append({"repo": r.repo, "worktree": str(p) if p else "", "base": r.base,
                          "head": repolib.head(r), "rule_files": files})
    company = []
    for r in cfg["rules"]:
        path = Path(os.path.expanduser(r))
        path = path if path.is_absolute() else proj.root / path
        company.append({"path": str(path), "exists": path.is_file()})
    out({"id": item.id, "file": str(proj.find(item.id)[1]), "level": cfg["level"],
         "skills": [f"/code-review {cfg['level']}", "/security-review"],
         "repos": repos_out, "company_rules": company,
         "standards": item.sections.get("Standards", "").strip(),
         "requirements": item.sections.get("Requirements", "").strip()})


def cmd_reviews(proj, a):
    item = load(proj, a.id)
    cl = checklist_of(item)
    stale = cl.stale_reviews(current_heads(item))
    if a.reopen and stale:
        for e in stale:
            cl.reopen(e.key)
            item.append("Log", f"- {stamp()} — Checklist: reopened {e.key} (a commit landed after the review).")
        item.sections["Checklist"] = cl.render()
        save(proj, item)
    out({"stale": [e.key for e in stale], "reopened": bool(a.reopen and stale)})


def points_write(proj, kind: str, value: str) -> dict:
    """Which tool field the answer goes to: {'field': …, 'value': …}, or {} when nothing is written."""
    cfg = proj.points
    if value == "skip":
        return {}
    if kind == "estimate":
        return {"field": cfg["estimate_field"], "value": value} if cfg["estimate_field"] else {}
    if cfg["actual_field"]:
        return {"field": cfg["actual_field"], "value": value}
    if cfg["overwrite_estimate"] and cfg["estimate_field"]:
        return {"field": cfg["estimate_field"], "value": value}
    return {}


def cmd_points(proj, a):
    cfg = proj.points
    if not cfg["enabled"]:
        fail("this project has no story-points strategy (`points-config --enable`, see references/config.md)")
    item = load(proj, a.id)
    value = a.value.strip().lower()
    if value != "skip":
        try:
            num = int(value)
        except ValueError:
            fail(f"{a.value!r} isn't a number or 'skip'")
        if cfg["scale"] and num not in cfg["scale"]:
            fail(f"{num} isn't on the scale: {', '.join(str(x) for x in cfg['scale'])}")
        value = str(num)
    cl = checklist_of(item)
    e = cl.points_entry(a.kind)
    if e is None:
        cl.add_points()
        e = cl.points_entry(a.kind)
    reason = " ".join((a.reason or "").split())
    field = "Points" if a.kind == "estimate" else "Final points"
    item.set(field, "skipped" if value == "skip" else value)
    evidence = "skipped by the person" if value == "skip" else f"{value}" + (f": {reason}" if reason else "")
    if e is not None and not e.closed:
        try:
            cl.close(e.key, evidence=evidence)
        except ChecklistError as err:
            fail(str(err))
        item.sections["Checklist"] = cl.render()
    write = points_write(proj, a.kind, value)
    what = "skipped" if value == "skip" else value
    item.append("Log", f"- {stamp()} — Story points ({a.kind}): {what}" + (f" — {reason}" if reason else "")
                + (f"; checklist: ticked {e.key}" if e is not None else "") + ".")
    save(proj, item)
    out({"ok": True, "id": item.id, "kind": a.kind, "value": what, "write": write,
         "kept_estimate": a.kind == "final" and value != "skip" and not write,
         "entry": e.to_dict() if e is not None else None})


def cmd_points_config(proj, a):
    raw = dict(proj.config.get("points") or {})
    before = dict(raw)
    if a.enable:
        raw["enabled"] = True
    if a.disable:
        raw["enabled"] = False
    if a.estimate_field is not None:
        raw["estimate_field"] = a.estimate_field.strip()
    if a.actual_field is not None:
        raw["actual_field"] = "" if a.actual_field.strip().lower() in ("", "none") else a.actual_field.strip()
    if a.overwrite is not None:
        raw["overwrite_estimate"] = bool(yes(a.overwrite))
    if a.scale is not None:
        try:
            raw["scale"] = [int(x) for x in a.scale.replace(" ", "").split(",") if x]
        except ValueError:
            fail("--scale takes numbers separated by commas, e.g. 1,2,3,5,8")
    for k, v in kv(a.meaning).items():
        raw.setdefault("meanings", {})[k] = v
    if a.split_from is not None:
        raw["split_from"] = None if a.split_from.lower() == "none" else int(a.split_from)
    if a.guidance is not None:
        raw["guidance"] = " ".join(a.guidance.split())
    if raw != before:
        proj.config["points"] = raw
        proj.save_config()
    marked = []
    if a.disable:
        for sprint, it in proj.all_items():
            if it.status in CLOSED:
                continue
            cl = checklist_of(it)
            changed = False
            for kind in ("estimate", "final"):
                e = cl.points_entry(kind)
                if e is not None and not e.closed:
                    cl.close(e.key, na=True)
                    marked.append(f"{it.id} {e.key}")
                    changed = True
            if changed:
                it.sections["Checklist"] = cl.render()
                it.append("Log", f"- {stamp()} — Story points turned off for the project: open points "
                          "entries marked n/a.")
                save(proj, it, sprint)
    out({**proj.points, "marked_na": marked})


QUEUE_FILE = ".last-list.json"
UNSET = "Not set"


def sort_queue(rows, order, unset_as):
    """Priority first (highest first; an unknown name after the known ones), board order inside."""
    rank = {name.lower(): i for i, name in enumerate(order)}
    unset_rank = rank.get((unset_as or "").lower(), len(order) + 1)

    def key(pair):
        i, r = pair
        p = (r.get("priority") or "").strip()
        if not p or p.lower() in ("none", "no priority", UNSET.lower()):
            return (unset_rank, i)  # sorts as `unset_as`, in board order with those
        return (rank.get(p.lower(), len(order)), i)
    return [r for _, r in sorted(enumerate(rows), key=key)]


def cmd_queue(proj, a):
    try:
        rows = json.loads(sys.stdin.read() or "[]")
    except json.JSONDecodeError as e:
        fail(f"queue reads a JSON list on stdin: {e}")
    if not isinstance(rows, list) or any(not isinstance(r, dict) or not r.get("id") for r in rows):
        fail("queue reads a JSON list of objects, each with at least an id")
    pr = proj.priorities
    rows = sort_queue(rows, pr["order"], pr["unset_as"])
    for n, r in enumerate(rows, 1):
        r["n"] = n
        r["priority"] = (r.get("priority") or "").strip() or UNSET
        if r["priority"].lower() in ("none", "no priority"):
            r["priority"] = UNSET
        r.setdefault("url", proj.url(r["id"]) or "")
    (proj.sprints_dir / QUEUE_FILE).write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
    if a.json:
        return out(rows)
    conn = proj.connector
    if not rows:
        print(f"No not-started {conn.plural} of yours in the current {conn.sprint_word}.")
        return
    points = proj.points["enabled"]
    head = "| # | Priority | " + conn.noun.capitalize() + " | Type | What it is |" + (" Points |" if points else "")
    print(head)
    print("|---|---|---|---|---|" + ("---|" if points else ""))
    for r in rows:
        link = f"[{r['id']}]({r['url']})" if r.get("url") else r["id"]
        title = str(r.get("title", "")).replace("|", "\\|")
        cells = [str(r["n"]), r["priority"], link, str(r.get("type") or "—"), title]
        if points:
            cells.append(str(r.get("points") or "—"))
        print("| " + " | ".join(cells) + " |")


def cmd_queue_row(proj, a):
    f = proj.sprints_dir / QUEUE_FILE
    if not f.exists():
        fail("no list yet: run /sprint:list first")
    rows = json.loads(f.read_text())
    if not 1 <= a.n <= len(rows):
        fail(f"no row {a.n} in the last list (1–{len(rows)})")
    out(rows[a.n - 1])


def cmd_priority_config(proj, a):
    raw = dict(proj.config.get("priorities") or {})
    before = dict(raw)
    if a.order is not None:
        if a.order.strip().lower() == "tool":
            raw.pop("order", None)
        else:
            raw["order"] = [x.strip() for x in a.order.split(",") if x.strip()]
    if a.unset_as is not None:
        val = a.unset_as.strip()
        order = raw.get("order") or list(proj.connector.priorities)
        if val.lower() in ("", "last"):
            raw.pop("unset_as", None)
        elif val.lower() not in [o.lower() for o in order]:
            fail(f"{val!r} isn't one of the priorities: {', '.join(order)}")
        else:
            raw["unset_as"] = next(o for o in order if o.lower() == val.lower())
    if raw != before:
        if raw:
            proj.config["priorities"] = raw
        else:
            proj.config.pop("priorities", None)
        proj.save_config()
    out(proj.priorities)


def cmd_statuses(proj, a):
    cur = dict(proj.config.get("statuses") or {})
    changed = False
    for key, val in (("in_progress", a.in_progress), ("on_stage", a.on_stage)):
        if val is None:
            continue
        name = " ".join(val.split())
        if not name:
            fail(f"--{key.replace('_', '-')} needs a status name")
        cur[key] = name
        changed = True
    if changed:
        proj.config["statuses"] = cur
        proj.save_config()
    out(cur)


def cmd_pr_config(proj, a):
    cur = dict(proj.config.get("pull_requests") or {})
    if a.stack is not None:
        cur["stack"] = bool(yes(a.stack))
    for k, v in (("max_lines", a.max_lines), ("max_files", a.max_files)):
        if v is not None:
            if v < 1:
                fail(f"{k} must be at least 1")
            cur[k] = v
    if cur != (proj.config.get("pull_requests") or {}):
        proj.config["pull_requests"] = cur
        proj.save_config()
    out(proj.pull_requests)


def cmd_approve(proj, a):
    item = load(proj, a.id)
    cl = checklist_of(item)
    pe = cl.points_entry("estimate")
    if pe and not pe.closed:
        fail(f"story points aren't answered yet ({pe.key}): suggest a value and ask the person, then "
             f"`points {item.id} estimate <value>` or `points {item.id} estimate skip`, and approve again")
    try:
        e = cl.close("2.1000", approval=True)
    except ChecklistError as err:
        fail(str(err))
    item.sections["Checklist"] = cl.render()
    text = "Plan approved by the person (/sprint:approve)" + (f": {a.note}" if a.note else "")
    item.append("Decisions", f"- {stamp()[:10]} — {text}")
    item.append("Log", f"- {stamp()} — Decision: {text}. Checklist: ticked {e.key}.")
    save(proj, item)
    out({"ok": True, "entry": e.to_dict(), "summary": cl.summary()})


def cmd_repo(proj, a):
    item = load(proj, a.id)
    rows = repolib.parse(item)
    if a.action == "list":
        return out([r.to_dict() for r in rows])
    if not a.repo:
        fail(f"repo {a.action} needs --repo")
    if a.action == "drop":
        if not any(r.repo == a.repo for r in rows):
            fail(f"{a.id} has no repo {a.repo}")
        rows = [r for r in rows if r.repo != a.repo]
        line = f"Repo {a.repo} removed from the item."
    else:
        if not a.base:
            fail("repo add needs --base (the repo's base branch, e.g. main)")
        plan = proj.worktree_plan(item, a.repo, a.slug or "")
        same = next((r.branch for r in rows if r.branch), "")  # one branch name across repos
        new = repolib.Repo(a.repo, a.worktree or plan["worktree"], a.branch or same or plan["branch"], a.base)
        rows = repolib.upsert(rows, new)
        line = f"Repo {new.repo}: worktree {new.worktree}, branch {new.branch}, base {new.base}."
    try:
        repolib.save(item, rows)
    except FormatError as e:
        fail(str(e))
    item.append("Log", f"- {stamp()} — {line}")
    save(proj, item)
    out({"ok": True, "repos": [r.to_dict() for r in rows],
         "repo_paths": {r.repo: proj.worktree_plan(item, r.repo)["repo_path"] for r in rows}})


def cmd_fresh(proj, a):
    item = load(proj, a.id)
    rows = [r for r in repolib.parse(item) if not a.repo or r.repo == a.repo]
    if not rows:
        fail(f"{a.id} has no repo" + (f" {a.repo}" if a.repo else "") + " (repo add)")
    out([repolib.freshness(r, a.against or "", fetch=not a.no_fetch) for r in rows])


def cmd_env(proj, a):
    item = load(proj, a.id)
    rows = [r for r in repolib.parse(item) if not a.repo or r.repo == a.repo]
    res = []
    for r in rows:
        vals = {"id": item.id, "repo": r.repo, "worktree": os.path.expanduser(r.worktree),
                "branch": r.branch, "base": r.base}
        try:
            res.append({"repo": r.repo, "commands": proj.env_commands(r.repo, a.kind, vals)})
        except ValueError as e:
            fail(str(e))
    out(res)


def cmd_bind(proj, a):
    load(proj, a.id)
    sid = session_id(a.session)
    if not sid:
        fail("no session id: pass --session")
    proj.bind(sid, a.id)
    out({"ok": True, "session": sid, "id": a.id})


def cmd_which(proj, a):
    out({"id": proj.bound(session_id(a.session), a.cwd or os.getcwd())})


HOOK_LIMIT = 2500  # characters per section in the hook's block


def clip(text: str, path: str) -> str:
    text = text.strip()
    return text if len(text) <= HOOK_LIMIT else text[:HOOK_LIMIT].rstrip() + f"\n… (the rest in {path})"


def guard_block(proj: Project, item: Item) -> str:
    conn = proj.connector
    path = str(proj.find(item.id)[1])
    cl = checklist_of(item)
    req = item.sections.get("Requirements", "").strip()
    std = item.sections.get("Standards", "").strip()
    lines = [f"sprint: this session works on {item.id} — {item.title} (checklist: {cl.summary()}; file {path})."]
    lines += ["", "Requirements — top priority in every step (coding, tests, reviews). Anything that goes "
              "against them or isn't one of them: add it as a ⚠️ checklist entry and ask before building it.",
              clip(req, path) if req else f"(none written yet: checklist 1.2 — write them, in the file and in {conn.label})"]
    lines += ["", "Standards — PR policy, company policies, code standards; apply them all the time.",
              clip(std, path) if std else "(none written yet: checklist 1.3)"]
    if not cl.approved():
        lines += ["", "The plan is NOT approved: don't build (no worktrees, no code). Show the plan and ask "
                  "the person to run /sprint:approve; only they can."]
    rows = repolib.parse(item)
    if rows:
        lines += ["", "Repos: " + "; ".join(f"{r.repo} → {r.worktree or '—'} (branch {r.branch or '—'}, "
                                             f"base {r.base or '—'})" for r in rows)]
    pr = proj.pull_requests
    if pr["stack"]:
        lines += ["", f"Pull requests: one stacked PR per phase (each on the previous phase's branch in "
                  "the same repo), "
                  f"one thing each, about {pr['max_lines']} lines and {pr['max_files']} files at most; "
                  "each phase gets automated tests, code review, security review and comment cleanup "
                  "before its PR."]
    else:
        lines += ["", "Pull requests: each phase gets automated tests, code review, security review and "
                  "comment cleanup before its PR."]
    rv = proj.review
    lines += [f"Reviews (every code and security review, phase or final): the repo's own review tools, then "
              f"/code-review {rv['level']} and /security-review, plus a check of the diff against the repo's "
              "rule files, the company rules, the Standards, the Requirements and best practices "
              "(`sprint.py review-context`). Each finding is a sub-entry; tick with --note and --commit."]
    try:
        stale = cl.stale_reviews(current_heads(item))
    except Exception:  # noqa: BLE001
        stale = []
    if stale:
        lines += ["⚠️ Final reviews made stale by a later commit, run them again: "
                  + ", ".join(e.key for e in stale) + " (`sprint.py reviews <ID> --reopen`)."]
    lines += ["Findings inside a phase go into that phase; findings from the global Testing (section 4) "
              "go into a phase called Testing (`check finding`). Browser / manual tests run only on the "
              "person's go."]
    if cl.phase_line():
        lines += [f"Phases: {cl.phase_line()}"]
    try:
        drifted = drift.strong(drift_candidates(item, network=False)[1])
    except Exception:  # noqa: BLE001
        drifted = []
    if drifted:
        lines += ["", f"⚠️ {len(drifted)} checklist entries look finished but are open ("
                  + ", ".join(c.entry.key for c in drifted[:8]) + ("…" if len(drifted) > 8 else "")
                  + f"): run `check reconcile {item.id}` and tick what is done before anything else."]
    pts = proj.points
    if pts["enabled"]:
        for kind, when in (("estimate", "before the plan is approved"), ("final", "before the item closes")):
            e = cl.points_entry(kind)
            testing_done = all(x.closed for x in cl.entries if x.id[0] == 4)
            if e is not None and not e.closed and (kind == "estimate" or testing_done):
                lines += ["", f"Story points ({e.key}, {when}): suggest a value from the project's scale "
                          f"({', '.join(str(x) for x in pts['scale']) or 'any'}) with a one-line reason "
                          "(`points-config` has the meanings and guidance); the person accepts, changes or "
                          f"says skip: `points {item.id} {kind} <value>|skip`. Never skipped silently."]
                break
    flagged = cl.flagged()
    if flagged:
        lines += ["", "Open ⚠️ checklist entries (deal with these first):"]
        lines += [f"- {e.key} {e.text}" for e in flagged]
    cli = f'python3 "{Path(__file__).resolve()}" -C "{proj.root}"'
    lines += ["", "Checklist: every finding, failed run, review comment and decision that creates work goes "
              f"on it right away, without asking (`{cli} check add {item.id} <section or entry> \"<text>\"`); "
              "tick an entry only once verified. After every commit, push, PR action, merge, test run or "
              "review, tick what it closed before doing anything else. A record of finished work is never "
              "an open entry: `check add … --done --evidence <sha|PR>`, or `log`. Never add a copy of a "
              "phase's own step (\"Built: …\"): tick the step. Waiting on someone (PR review, CI): "
              "`check wait`."]
    return "\n".join(lines)


def cmd_hook(_, a):
    """Never fails the prompt: any problem → no output."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
        cwd = data.get("cwd") or os.getcwd()
        proj = Project.load(a.C or cwd)
        item_id = proj.bound(data.get("session_id"), cwd)
        item = proj.find_item(item_id) if item_id else None
        if not item or item.status in CLOSED:
            return
        event = data.get("hook_event_name") or "UserPromptSubmit"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                                                 "additionalContext": guard_block(proj, item)}},
                         ensure_ascii=False))
    except Exception:  # noqa: BLE001 — a hook must never break the session
        return


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sprint.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-C", metavar="DIR", default=None)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("connectors"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("init"); s.add_argument("connector"); s.add_argument("--set", action="append")
    for opt in ("dir", "repos", "worktree", "branch"):
        s.add_argument(f"--{opt}")
    sub.add_parser("config")
    s = sub.add_parser("sprint-new"); s.add_argument("--name", required=True)
    s.add_argument("--start", required=True); s.add_argument("--end"); s.add_argument("--goal")
    s = sub.add_parser("sprint"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("order"); s.add_argument("ids", nargs="+")
    s = sub.add_parser("question"); s.add_argument("action", choices=["add", "resolve"])
    s.add_argument("text", nargs="+")
    s = sub.add_parser("add"); s.add_argument("id"); s.add_argument("--title", required=True)
    for opt in ("url", "type", "priority", "tool-status", "repo", "summary", "assignee"):
        s.add_argument(f"--{opt}")
    s = sub.add_parser("update"); s.add_argument("id")
    for opt in ("tool-status", "type", "priority", "assignee", "mine", "in-sprint", "by", "at", "merged"):
        s.add_argument(f"--{opt}")
    s = sub.add_parser("carry"); s.add_argument("id")
    s = sub.add_parser("show"); s.add_argument("id")
    s = sub.add_parser("set"); s.add_argument("id"); s.add_argument("--field", action="append", required=True)
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("log"); s.add_argument("id"); s.add_argument("text", nargs="+")
    s.add_argument("--stopped"); s.add_argument("--next"); s.add_argument("--status")
    s.add_argument("--force", action="store_true"); s.add_argument("--ack-open", action="store_true")
    s = sub.add_parser("decide"); s.add_argument("id"); s.add_argument("text", nargs="+")
    sub.add_parser("status")
    s = sub.add_parser("sessions"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("worktree"); s.add_argument("id"); s.add_argument("--repo", required=True)
    s.add_argument("--slug")
    sub.add_parser("render")
    s = sub.add_parser("check"); s.add_argument("action", choices=["seed", "add", "phase", "finding", "done", "na", "reopen",
                                                                   "edit", "reconcile", "wait", "unwait"])
    s.add_argument("id"); s.add_argument("args", nargs="*")
    s.add_argument("--flag", action="store_true"); s.add_argument("--from", dest="source")
    s.add_argument("--repo"); s.add_argument("--note"); s.add_argument("--commit", action="append")
    s.add_argument("--done", action="store_true"); s.add_argument("--open", action="store_true")
    s.add_argument("--evidence"); s.add_argument("--apply"); s.add_argument("--offline", action="store_true")
    s.add_argument("--on")
    s = sub.add_parser("review-config"); s.add_argument("--level")
    s.add_argument("--add-rule", action="append"); s.add_argument("--drop-rule", action="append")
    s = sub.add_parser("review-context"); s.add_argument("id", nargs="?")
    s = sub.add_parser("reviews"); s.add_argument("id"); s.add_argument("--reopen", action="store_true")
    s = sub.add_parser("approve"); s.add_argument("id"); s.add_argument("--note")
    s = sub.add_parser("repo"); s.add_argument("action", choices=["add", "list", "drop"]); s.add_argument("id")
    for opt in ("repo", "base", "slug", "worktree", "branch"):
        s.add_argument(f"--{opt}")
    s = sub.add_parser("fresh"); s.add_argument("id"); s.add_argument("--repo"); s.add_argument("--against")
    s.add_argument("--no-fetch", action="store_true")
    s = sub.add_parser("env"); s.add_argument("id"); s.add_argument("kind", choices=["setup", "teardown"])
    s.add_argument("--repo")
    s = sub.add_parser("checklist"); s.add_argument("id", nargs="?")
    s.add_argument("--all", action="store_true"); s.add_argument("--json", action="store_true")
    s.add_argument("--session"); s.add_argument("--cwd")
    s = sub.add_parser("bind"); s.add_argument("id"); s.add_argument("--session")
    s = sub.add_parser("which"); s.add_argument("--session"); s.add_argument("--cwd")
    sub.add_parser("hook")
    s = sub.add_parser("size"); s.add_argument("--base", required=True); s.add_argument("--path")
    s = sub.add_parser("statuses"); s.add_argument("--in-progress"); s.add_argument("--on-stage")
    s = sub.add_parser("queue"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("queue-row"); s.add_argument("n", type=int)
    s = sub.add_parser("priority-config"); s.add_argument("--order"); s.add_argument("--unset-as")
    s = sub.add_parser("points"); s.add_argument("id"); s.add_argument("kind", choices=["estimate", "final"])
    s.add_argument("value"); s.add_argument("--reason")
    s = sub.add_parser("points-config"); g = s.add_mutually_exclusive_group()
    g.add_argument("--enable", action="store_true"); g.add_argument("--disable", action="store_true")
    for opt in ("estimate-field", "actual-field", "overwrite", "scale", "split-from", "guidance"):
        s.add_argument(f"--{opt}")
    s.add_argument("--meaning", action="append")
    s = sub.add_parser("pr-config"); s.add_argument("--stack")
    s.add_argument("--max-lines", type=int); s.add_argument("--max-files", type=int)
    return p


COMMANDS = {
    "connectors": cmd_connectors, "init": cmd_init, "config": cmd_config,
    "sprint-new": cmd_sprint_new, "sprint": cmd_sprint, "order": cmd_order,
    "question": cmd_question, "add": cmd_add, "update": cmd_update, "carry": cmd_carry, "show": cmd_show,
    "set": cmd_set, "log": cmd_log, "decide": cmd_decide, "status": cmd_status,
    "sessions": cmd_sessions, "worktree": cmd_worktree, "render": cmd_render,
    "check": cmd_check, "checklist": cmd_checklist, "bind": cmd_bind, "which": cmd_which,
    "hook": cmd_hook, "size": cmd_size, "pr-config": cmd_pr_config, "statuses": cmd_statuses,
    "review-config": cmd_review_config, "review-context": cmd_review_context, "reviews": cmd_reviews,
    "approve": cmd_approve, "points": cmd_points, "queue": cmd_queue, "queue-row": cmd_queue_row,
    "priority-config": cmd_priority_config, "points-config": cmd_points_config, "repo": cmd_repo, "fresh": cmd_fresh, "env": cmd_env,
}


def main(argv=None) -> None:
    a = build_parser().parse_args(argv)
    if a.cmd in ("connectors", "init", "hook"):
        return COMMANDS[a.cmd](None, a)
    try:
        proj = Project.load(a.C)
        COMMANDS[a.cmd](proj, a)
    except (NoProject, NoSprint) as e:
        fail(str(e))


if __name__ == "__main__":
    main()
