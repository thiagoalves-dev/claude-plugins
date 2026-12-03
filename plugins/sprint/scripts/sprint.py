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
  log ID TEXT [--stopped S] [--next N] [--status S]
                                          dated line in the item's Log; updates where it stopped
  decide ID TEXT                          a decision: added to Decisions and to the Log
  status                                  rewrite and print the current sprint's STATUS.md
  sessions [--json]                       every item in progress, across all sprints
  worktree ID --repo R [--slug S]         planned repo path, worktree path and branch (creates nothing)
  render                                  rewrite STATUS.md of every sprint

Global: -C DIR runs as if started in DIR. Output is JSON unless noted. Every write rewrites the
STATUS.md of the item's sprint.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sprintlib import connectors  # noqa: E402
from sprintlib.item import CLOSED, EMPTY, FormatError, Item  # noqa: E402
from sprintlib.project import NoProject, NoSprint, Project, stamp  # noqa: E402
from sprintlib.status import render_status, session_rows, sessions_table, write_status  # noqa: E402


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


def apply_status(item: Item, status: str) -> None:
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
    item.append("Log", f"- {stamp()} — File created from {conn.label}.")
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
                apply_status(item, v)
            else:
                item.set(k, v)
    except FormatError as e:
        fail(str(e))
    save(proj, item)
    out({"ok": True, "fields": item.to_dict()["fields"]})


def cmd_log(proj, a):
    item = load(proj, a.id)
    try:
        if a.status:
            apply_status(item, a.status)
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
    out({"ok": True, "sprints": [d.name for d in proj.sprint_dirs()]})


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
    for opt in ("tool-status", "type", "priority", "assignee", "mine", "in-sprint", "by", "at"):
        s.add_argument(f"--{opt}")
    s = sub.add_parser("carry"); s.add_argument("id")
    s = sub.add_parser("show"); s.add_argument("id")
    s = sub.add_parser("set"); s.add_argument("id"); s.add_argument("--field", action="append", required=True)
    s = sub.add_parser("log"); s.add_argument("id"); s.add_argument("text", nargs="+")
    s.add_argument("--stopped"); s.add_argument("--next"); s.add_argument("--status")
    s = sub.add_parser("decide"); s.add_argument("id"); s.add_argument("text", nargs="+")
    sub.add_parser("status")
    s = sub.add_parser("sessions"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("worktree"); s.add_argument("id"); s.add_argument("--repo", required=True)
    s.add_argument("--slug")
    sub.add_parser("render")
    return p


COMMANDS = {
    "connectors": cmd_connectors, "init": cmd_init, "config": cmd_config,
    "sprint-new": cmd_sprint_new, "sprint": cmd_sprint, "order": cmd_order,
    "question": cmd_question, "add": cmd_add, "update": cmd_update, "carry": cmd_carry, "show": cmd_show,
    "set": cmd_set, "log": cmd_log, "decide": cmd_decide, "status": cmd_status,
    "sessions": cmd_sessions, "worktree": cmd_worktree, "render": cmd_render,
}


def main(argv=None) -> None:
    a = build_parser().parse_args(argv)
    if a.cmd in ("connectors", "init"):
        return COMMANDS[a.cmd](None, a)
    try:
        proj = Project.load(a.C)
        COMMANDS[a.cmd](proj, a)
    except (NoProject, NoSprint) as e:
        fail(str(e))


if __name__ == "__main__":
    main()
