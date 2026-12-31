#!/usr/bin/env python3
"""todo — one to-do list per project. Run from anywhere inside the project.

  init --file PATH                 set up .todo.json and an empty list
  list [--json] [--all]            the list as a table (or JSON); --all includes Done
  show ID                          one item as JSON
  row N                            the item at row N of the last table shown (1, 2, 2.1…), as JSON
  add --title T [--priority P] [--due D] [--booked D] [--detail X]... [--parent ID] [--pin]
      [--source S] [--waiting W]   add an item; prints its id
  set ID [--title T] [--priority P|none] [--due D|none] [--booked D|none] [--pin|--unpin] [--detail X]...
                                   --booked: the work has a slot on that date (a calendar block);
                                   `next` passes over the item until then
  done ID | reopen ID | drop ID
  wait ID --reason R [--until D]   move to Waiting until a chase date (default: today + 5 days)
  unwait ID                        back to Open
  snooze ID [--days N]             push the due date N days (default 5) from today or the due date
  order                            resurface waiting items whose chase date arrived, apply the
                                   default order and save
  reorder ID [ID...]               put these ids first (agent applies project rules this way)
  check                            validate the list file
  rules [add TEXT | remove N]      plain-text ordering rules in .todo.json
  integrations [--json]            supported integrations and their status here
  connect NAME [--type BUILTIN] [--credentials PATH]... [--set KEY=VALUE]...
                                   --type: another account of a built-in (e.g. a second mailbox);
                                   several --credentials files are merged, later ones win
  disconnect NAME [--account EMAIL]
  auth zoho --client PATH --out PATH [--no-browser]
                                   one-time Zoho Mail login for one mailbox: writes its refresh token
  sync [NAME]                      run enabled script integrations and merge
  candidates NAME                  fetch candidates for an assisted integration (no merge;
                                   not when it runs through the session's connector)
  ingest NAME FILE                 merge items an agent collected (agent/assisted integrations);
                                   phone-form takes the folder of saved entries
  state NAME [KEY VALUE]           read / write sync state (e.g. last_checked)
  refresh [--json]                 everything before picking an item, in one call: script syncs,
                                   assisted candidates saved to a file, order, save, row numbers;
                                   prints a few short lines (what's left for the agent to collect)
  next [N]                         row N of the list as it is now, as a short text block; without N,
                                   the first open row not booked for a later date

Global: -C DIR runs as if started in DIR; -q prints one short line instead of JSON. Dates are YYYY-MM-DD.
Priorities: high, medium, low. Output is JSON unless noted.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from todolib import integrations as integ  # noqa: E402
from todolib.model import PRIORITY_EMOJI, FormatError, Item  # noqa: E402
from todolib.ordering import CHASE_DAYS, chase_date, default_order, reorder  # noqa: E402
from todolib.project import NoProject, Project, today  # noqa: E402


QUIET = False
_VERBS = ("added", "updated", "done", "reopened", "dropped", "waiting", "snoozed", "open",
          "connected", "disconnected", "removed")


def brief(obj) -> str:
    """One short line for -q: the verb and the item, or compact JSON cut short."""
    if isinstance(obj, dict):
        for k in _VERBS:
            if k in obj:
                v = obj[k]
                if isinstance(v, dict):
                    v = v.get("id", "")
                line = f"{k} #{v}" if k not in ("connected", "disconnected", "removed") else f"{k} {v}"
                for extra in ("chase", "due", "row"):
                    if obj.get(extra):
                        line += f" · {extra} {obj[extra]}"
                return line
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return text if len(text) <= 160 else text[:157] + "..."


def out(obj) -> None:
    if QUIET:
        print(brief(obj))
    else:
        print(json.dumps(obj, indent=2, ensure_ascii=False))


def fail(msg: str, code: int = 1):
    print(json.dumps({"error": msg}, ensure_ascii=False), file=sys.stderr)
    sys.exit(code)


def parse_date(v: str):
    if v is None:
        return None
    if v.lower() == "none":
        return "none"
    try:
        return dt.date.fromisoformat(v).isoformat()
    except ValueError:
        fail(f"bad date {v!r}: use YYYY-MM-DD or none")


def parse_priority(v: str):
    if v is None:
        return None
    v = v.lower()
    if v not in ("high", "medium", "low", "none"):
        fail(f"bad priority {v!r}: use high, medium, low or none")
    return v


def need(todo, item_id):
    it = todo.find(item_id)
    if it is None:
        fail(f"no item #{item_id.lstrip('#')}")
    return it


# ---------- table ----------

def fmt_due(due, t):
    if not due:
        return ""
    d = dt.date.fromisoformat(due)
    s = d.strftime("%m-%d") if d.year == t.year else due
    return f"⚠️ {s}" if d <= t else s


def fmt_day(day, t):
    d = dt.date.fromisoformat(day)
    return d.strftime("%m-%d") if d.year == t.year else day


def booked_later(it, t):
    """The item's work has a slot after today, so `next` passes over it until that day."""
    return bool(it.booked) and dt.date.fromisoformat(it.booked) > t


def first_row(todo, view, t):
    """The first top-level row to work on: open and not booked for a later date.
    Returns (label, item, [items passed over because they're booked])."""
    passed = []
    for label, item_id in view.items():
        if "." in label:
            continue
        it = todo.find(item_id)
        if it.status != "open":
            break  # waiting rows come last
        if booked_later(it, t):
            passed.append(it)
            continue
        return label, it, passed
    return None, None, passed


def table(todo, cfg, include_done=False):
    """The table, and the row numbers it shows: {"1": <item id>, "2.1": …}. Rows are numbered in
    display order; item ids stay internal."""
    t = today()
    rows, view = [], {}
    opened = [i for i in todo.items if i.status == "open"]
    waiting = [i for i in todo.items if i.status == "waiting"]
    groups = [opened, waiting]  # waiting rows always last: nothing to do until their chase date
    if include_done:
        groups.append([i for i in todo.items if i.status == "done"])
    n = 0
    for group in groups:
        for it in group:
            n += 1
            title = it.title
            if it.status == "waiting":
                title = f"⏳ {title}" + (f" — {it.waiting}" if it.waiting else "")
            if it.status == "done":
                title = f"✅ {title}"
            if it.pinned:
                title = f"📌 {title}"
            if it.booked and it.status == "open":
                title += f" · 🗓️ {fmt_day(it.booked, t)}"
            src = integ.source_label(it.source)
            view[str(n)] = it.id
            rows.append((str(n), PRIORITY_EMOJI.get(it.priority, ""), fmt_due(it.due, t), title, src))
            def subs(node, depth, label):
                k = 0
                for c in node.children:
                    if c.done and not include_done:
                        continue
                    k += 1
                    cl = f"{label}.{k}"
                    view[cl] = c.id
                    ct = ("✅ " if c.done else "") + "  " * (depth - 1) + "↳ " + c.title
                    csrc = integ.source_label(c.source)
                    rows.append((cl, PRIORITY_EMOJI.get(c.priority, ""), fmt_due(c.due, t), ct, csrc))
                    subs(c, depth + 1, cl)
            subs(it, 1, str(n))
    if not rows:
        return "_The list is empty._", view
    lines = ["| # | P | Due | Item | From |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append("| " + " | ".join(x.replace("|", "\\|") for x in r) + " |")
    return "\n".join(lines), view


def row_of(todo, cfg, item_id):
    """The row number an item would show at in the table now."""
    return next((r for r, i in table(todo, cfg)[1].items() if i == item_id), None)


# ---------- commands ----------

def cmd_init(a):
    proj = Project.init(Path.cwd(), a.file)
    out({"root": str(proj.root), "config": str(proj.config_path), "file": str(proj.list_path)})


def cmd_list(a, proj, todo):
    if a.json:
        items = [i.to_dict() for i in todo.items if a.all or i.status != "done"]
        out({"today": today().isoformat(), "rules": proj.config["rules"], "items": items})
    else:
        text, view = table(todo, proj.config, a.all)
        # Remember what was shown, so "row 3" means the third row of this table until the next one.
        state = proj.state()
        state["view"] = view
        proj.save_state(state)
        print(text)


def cmd_row(a, proj, todo):
    label = a.n.lstrip("#")
    item_id = proj.state().get("view", {}).get(label)
    if item_id is None:
        fail(f"no row {label} in the last table shown; run `list` first")
    it = todo.find(item_id)
    if it is None:
        fail(f"row {label} was item {item_id}, which isn't on the list any more")
    d = it.to_dict()
    parent = todo.parent_of(it.id)
    d["parent"] = parent.id if parent else None
    d["row"] = label
    out(d)


def cmd_show(a, proj, todo):
    it = need(todo, a.id)
    d = it.to_dict()
    parent = todo.parent_of(it.id)
    d["parent"] = parent.id if parent else None
    out(d)


def cmd_add(a, proj, todo):
    pr, due, booked = parse_priority(a.priority), parse_date(a.due), parse_date(a.booked)
    if a.source and todo.find_source(a.source):
        fail(f"source {a.source} is already item #{todo.find_source(a.source).id}")
    parent = need(todo, a.parent) if a.parent else None
    it = Item(id=todo.next_id(parent), title=a.title.strip(),
              priority=None if pr in (None, "none") else pr,
              due=None if due in (None, "none") else due,
              booked=None if booked in (None, "none") else booked,
              pinned=a.pin, source=a.source, details=a.detail or [])
    if a.waiting and parent is None:
        it.status, it.waiting = "waiting", a.waiting
        if not it.due or it.due <= today().isoformat():
            it.due = chase_date(today())
    if parent is not None:
        parent.children.append(it)
    else:
        todo.items.append(it)
        if not a.no_order:
            default_order(todo, today())
    proj.save_list(todo)
    out({"added": it.id, "row": row_of(todo, proj.config, it.id), "item": it.to_dict()})


def cmd_set(a, proj, todo):
    it = need(todo, a.id)
    if a.title:
        it.title = a.title.strip()
    pr = parse_priority(a.priority)
    if pr:
        it.priority = None if pr == "none" else pr
    due = parse_date(a.due)
    if due:
        it.due = None if due == "none" else due
    booked = parse_date(a.booked)
    if booked:
        it.booked = None if booked == "none" else booked
    if a.pin:
        it.pinned = True
    if a.unpin:
        it.pinned = False
    if a.detail:
        it.details += a.detail
    proj.save_list(todo)
    out({"updated": it.id, "item": it.to_dict()})


def cmd_done(a, proj, todo):
    it = need(todo, a.id)
    it.completed = today().isoformat()
    if todo.parent_of(it.id):
        it.checked, it.status = True, "done"
    else:
        it.status, it.pinned, it.waiting = "done", False, None
        default_order(todo, today())
    proj.save_list(todo)
    out({"done": it.id, "source": it.source,
         "note": "source not changed; writing back needs a go" if it.source else None})


def cmd_reopen(a, proj, todo):
    it = need(todo, a.id)
    it.checked, it.status, it.completed = False, "open", None
    proj.save_list(todo)
    out({"reopened": it.id})


def cmd_drop(a, proj, todo):
    it = need(todo, a.id)
    parent = todo.parent_of(it.id)
    if parent:
        parent.children = [c for c in parent.children if c.id != it.id]
    else:
        todo.items = [i for i in todo.items if i.id != it.id]
    proj.save_list(todo)
    out({"dropped": it.to_dict()})


def cmd_wait(a, proj, todo):
    it = need(todo, a.id)
    if todo.parent_of(it.id):
        fail("only top-level items can wait")
    until = parse_date(a.until)
    if until in (None, "none"):
        until = it.due if it.due and it.due > today().isoformat() else chase_date(today())
    elif until <= today().isoformat():
        fail("--until must be after today (it's the date to chase)")
    it.status, it.waiting, it.due = "waiting", a.reason, until
    default_order(todo, today())
    proj.save_list(todo)
    out({"waiting": it.id, "on": a.reason, "chase": until})


def cmd_snooze(a, proj, todo):
    it = need(todo, a.id)
    if a.days < 1:
        fail("--days must be 1 or more")
    base = max(today(), dt.date.fromisoformat(it.due)) if it.due else today()
    it.due = (base + dt.timedelta(days=a.days)).isoformat()
    if not todo.parent_of(it.id):
        default_order(todo, today())
    proj.save_list(todo)
    out({"snoozed": it.id, "due": it.due, "status": it.status})


def cmd_unwait(a, proj, todo):
    it = need(todo, a.id)
    it.status, it.waiting = "open", None
    default_order(todo, today())
    proj.save_list(todo)
    out({"open": it.id})


def cmd_order(a, proj, todo):
    back = default_order(todo, today())
    proj.save_list(todo)
    out({"ordered": [i.id for i in todo.items if i.status != "done"], "resurfaced": back})


def cmd_reorder(a, proj, todo):
    missing = reorder(todo, a.ids)
    if missing:
        fail(f"not found: {', '.join('#' + m for m in missing)}")
    proj.save_list(todo)
    out({"ordered": [i.id for i in todo.items if i.status != "done"]})


def cmd_check(a, proj, todo):
    out({"ok": True, "items": len(todo.items), "file": str(proj.list_path)})


def cmd_rules(a, proj, todo):
    rules = proj.config["rules"]
    if a.action == "add":
        if not a.value:
            fail("rules add needs the rule text")
        rules.append(" ".join(a.value))
        proj.save_config()
    elif a.action == "remove":
        try:
            n = int(a.value[0])
            removed = rules.pop(n - 1)
        except (IndexError, ValueError):
            fail("rules remove needs a rule number from `rules`")
        proj.save_config()
        out({"removed": removed, "rules": rules})
        return
    out({"rules": [{"n": i + 1, "rule": r} for i, r in enumerate(rules)]})


def cmd_integrations(a, proj, todo):
    rows = [integ.status(s, proj.root, proj.integration(n)) for n, s in integ.REGISTRY.items()]
    if a.json:
        for r in rows:
            if r["name"] == "phone-form" and r["enabled"]:
                form = integ.adapter(r["name"])
                r["session_account"] = form.session_account()
                r["session_form"] = form.session_form(proj.integration(r["name"]), r["session_account"])
        out(rows)
        return
    integ.add_accounts(rows, proj.root, {n: proj.integration(n) for n in integ.REGISTRY})
    print("| Integration | Type | Enabled | Credentials | Account |")
    print("|---|---|---|---|---|")
    for r in rows:
        kind = "custom" if r["custom"] else (f"{r['type']} account" if r["type"] else "built-in")
        print(f"| {r['label']} | {kind} | {'yes' if r['enabled'] else 'no'} | {r['credentials']} | {r['account']} |")


def cmd_connect(a, proj, todo):
    if a.custom:
        try:
            integ.load_custom_module(a.name, proj.root, a.custom)
        except Exception as e:
            fail(str(e))
        proj.config["integrations"].setdefault(a.name, {})["custom"] = a.custom
    elif a.type:
        a.type = integ.resolve(a.type)
        try:
            integ.add_account(a.name, a.type)
        except ValueError as e:
            fail(str(e))
        proj.config["integrations"].setdefault(a.name, {})["type"] = a.type
    spec = integ.REGISTRY.get(a.name)
    if spec is None:
        fail(f"unsupported integration {a.name!r}; supported: {', '.join(integ.REGISTRY)} "
             f"(an internal tool can be added as a custom integration: --custom PATH)")
    if not spec.implemented:
        fail(f"{a.name} is listed but not built yet in this plugin version")
    if a.name == "phone-form":
        return _connect_form(a, proj)
    cfg = proj.config["integrations"].setdefault(a.name, {})
    if a.credentials:
        cfg["credentials"] = a.credentials[0] if len(a.credentials) == 1 else a.credentials
    for kv in a.set or []:
        if "=" not in kv:
            fail(f"--set needs KEY=VALUE, got {kv!r}")
        k, v = kv.split("=", 1)
        try:
            cfg[k] = json.loads(v)
        except json.JSONDecodeError:
            cfg[k] = v
    mode = integ.mode_for(spec, cfg)
    if mode != "agent" and spec.credential_keys and integ.credentials(spec, proj.root, cfg) is None:
        proj.save_config()
        fail(f"credentials missing: put {', '.join(spec.credential_keys)} in an env file "
             f"and pass --credentials PATH (relative to {proj.root})")
    test = None
    if mode in ("script", "assisted"):
        mod = integ.adapter(a.name)
        test = mod.test(cfg, integ.credentials(spec, proj.root, cfg) or {})
    cfg["enabled"] = True
    proj.save_config()
    out({"connected": a.name, "test": test, "settings": cfg})


def cmd_auth(a):
    """One-time login for an integration that needs a browser OAuth flow (Zoho Mail)."""
    client = integ.read_env(Path(a.client))
    missing = [k for k in ("ZOHO_CLIENT_ID", "ZOHO_CLIENT_SECRET") if not client.get(k)]
    if missing:
        fail(f"{a.client}: missing {', '.join(missing)}")
    try:
        lines = integ.adapter("zoho").authorize(client, open_browser=not a.no_browser)
    except Exception as e:
        fail(f"zoho login failed: {e}")
    out_path = Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("".join(f"{k}={v}\n" for k, v in lines.items()))
    out({"saved": str(out_path), "keys": sorted(lines)})


def _connect_form(a, proj):
    """Switch on the form of the account this session is on (one form per Claude account)."""
    sets = dict(kv.split("=", 1) for kv in a.set or [] if "=" in kv)
    if a.credentials or set(sets) - {"url"} or len(sets) != len(a.set or []):
        fail("phone-form takes only --set url=<link>: it always connects the account this session is on")
    form, account = integ.adapter(a.name), _session_account(a.name)
    cfg = proj.config["integrations"].setdefault(a.name, {})
    try:
        form.connect(cfg, account, sets.get("url"))
    except ValueError as e:
        fail(str(e))
    proj.save_config()
    out({"connected": a.name, "account": account, "settings": cfg})


def _session_account(name):
    account = integ.adapter(name).session_account()
    if not account:
        fail("can't tell which Claude account this session is on (`claude auth status`)")
    return account


def cmd_disconnect(a, proj, todo):
    cfg = proj.config["integrations"].get(a.name)
    if not cfg:
        fail(f"{a.name} isn't set up here")
    if a.account and a.name != "phone-form":
        fail("--account is only for phone-form")
    if a.name == "phone-form":
        account = (a.account or _session_account(a.name)).strip().lower()
        try:
            integ.adapter(a.name).disconnect(cfg, account)
        except ValueError as e:
            fail(str(e))
        proj.save_config()
        out({"disconnected": a.name, "account": account, "note": "link kept; other accounts' forms unchanged"})
        return
    cfg["enabled"] = False
    proj.save_config()
    out({"disconnected": a.name, "note": "settings and credentials kept"})


def _runnable(proj, name=None):
    for n, spec in integ.REGISTRY.items():
        if name and n != name:
            continue
        cfg = proj.integration(n)
        if not cfg.get("enabled"):
            continue
        yield n, spec, cfg


def _sync_scripts(proj, todo, state, name=None, report_agent=True):
    results, skipped = [], []
    for n, spec, cfg in _runnable(proj, name):
        mode = integ.mode_for(spec, cfg)
        if mode != "script":
            if report_agent:
                skipped.append({"integration": n, "why": f"{mode} mode: the skill collects and runs ingest"})
            continue
        if not spec.implemented:
            skipped.append({"integration": n, "why": "not built yet"})
            continue
        creds = integ.credentials(spec, proj.root, cfg)
        if creds is None:
            skipped.append({"integration": n, "why": "credentials missing"})
            continue
        mod = integ.adapter(n)
        st = state.setdefault(n, {})
        try:
            external = mod.fetch(cfg, creds, st)
        except Exception as e:  # report and keep going with the others
            skipped.append({"integration": n, "why": f"fetch failed: {e}"})
            continue
        results.append(integ.merge(todo, n, spec.kind, external, today().isoformat(),
                                   {"report_done_drift": spec.done_drift_default, **cfg}))
    return results, skipped


def cmd_sync(a, proj, todo):
    state = proj.state()
    results, skipped = _sync_scripts(proj, todo, state, a.name)
    back = default_order(todo, today())
    proj.save_list(todo)
    proj.save_state(state)
    out({"synced": results, "skipped": skipped, "resurfaced": back})


def cmd_candidates(a, proj, todo):
    spec = integ.REGISTRY.get(a.name)
    if spec is None or spec.mode != "assisted":
        fail(f"{a.name} has no candidates step (only assisted integrations do)")
    cfg = proj.integration(a.name)
    if integ.mode_for(spec, cfg) == "agent":
        fail(f"{a.name} runs through the session's connector here (no credential file): "
             f"collect with the connector, then `ingest` (references/agent-sync.md)")
    if not cfg.get("enabled"):
        fail(f"{a.name} isn't enabled here")
    creds = integ.credentials(spec, proj.root, cfg)
    if creds is None:
        fail(f"{a.name}: credentials missing")
    out(_candidates(proj, todo, a.name, cfg, creds))


def _candidates(proj, todo, name, cfg, creds):
    items = integ.adapter(name).fetch(cfg, creds, dict(proj.state().get(name, {})))
    known = [i for i in items if todo.find_source(f"{name}:{i['id']}")]
    return {"integration": name, "candidates": [i for i in items if i not in known],
            "already_on_list": [i["id"] for i in known],
            "newest": max((i.get("ts", 0) for i in items), default=None)}


def cmd_ingest(a, proj, todo):
    spec = integ.REGISTRY.get(a.name)
    if spec is None:
        fail(f"unsupported integration {a.name!r}")
    if not proj.integration(a.name).get("enabled"):
        fail(f"{a.name} isn't enabled here")
    if a.name == "phone-form":
        account = _session_account(a.name)
        if not integ.adapter(a.name).session_form(proj.integration(a.name), account):
            fail(f"nothing ingested: {account} has no form switched on here")
    path = Path(a.file)
    if path.is_dir():
        if a.name != "phone-form":
            fail(f"{a.name}: ingest takes a JSON file, not a folder")
        try:
            external = integ.adapter(a.name).read_folder(path)
        except ValueError as e:
            fail(f"nothing ingested: {e}")
    else:
        external = json.loads(path.read_text())
    if not isinstance(external, list):
        fail("ingest file must hold a JSON list of items")
    res = integ.merge(todo, a.name, spec.kind, external, today().isoformat(),
                      {"report_done_drift": spec.done_drift_default, **proj.integration(a.name)})
    default_order(todo, today())
    proj.save_list(todo)
    out(res)


def _work_dir(proj) -> Path:
    """Where refresh leaves files for the agent: outside the project, so nothing shows up in git."""
    key = hashlib.sha1(str(proj.root).encode()).hexdigest()[:10]
    d = Path(tempfile.gettempdir()) / f"todo-{key}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def cmd_refresh(a, proj, todo):
    state = proj.state()
    results, skipped = _sync_scripts(proj, todo, state, report_agent=False)
    collect = []  # what's left for the agent, one entry per integration
    for n, spec, cfg in _runnable(proj):
        mode = integ.mode_for(spec, cfg)
        if mode == "assisted":
            creds = integ.credentials(spec, proj.root, cfg)
            if creds is None:
                skipped.append({"integration": n, "why": "credentials missing"})
                continue
            try:
                found = _candidates(proj, todo, n, cfg, creds)
            except Exception as e:
                skipped.append({"integration": n, "why": f"fetch failed: {e}"})
                continue
            entry = {"integration": n, "mode": mode, "count": len(found["candidates"]), "newest": found["newest"]}
            if found["candidates"]:
                path = _work_dir(proj) / f"{n}-candidates.json"
                path.write_text(json.dumps(found, indent=2, ensure_ascii=False))
                entry["file"] = str(path)
            collect.append(entry)
        elif mode == "agent":
            entry = {"integration": n, "mode": mode}
            if n == "phone-form":
                form = integ.adapter(n)
                f = form.session_form(cfg, form.session_account())
                if not f:
                    continue  # this account has no form here: nothing to read
                entry["url"] = f["url"]
            collect.append(entry)
    back = default_order(todo, today())
    proj.save_list(todo)
    _, view = table(todo, proj.config)
    state["view"] = view
    proj.save_state(state)
    first = todo.find(view["1"]) if "1" in view else None
    label, pick, passed = first_row(todo, view, today())
    res = {"synced": results, "skipped": skipped, "collect": collect, "resurfaced": back,
           "row1": ({"id": first.id, "title": first.title, "status": first.status} if first else None),
           "next": ({"row": label, "id": pick.id, "title": pick.title} if pick else None),
           "booked": [{"id": i.id, "title": i.title, "booked": i.booked} for i in passed]}
    if a.json:
        out(res)
        return
    print("\n".join(_refresh_lines(res)))


def _refresh_lines(res):
    parts = []
    for r in res["synced"]:
        bits = [f"{len(r.get(k) or [])} {k}" for k in ("added", "updated", "closed") if r.get(k)]
        parts.append(f"{r['integration']}: " + (", ".join(bits) if bits else "no change"))
    head = "refreshed · " + (" · ".join(parts) if parts else "no script integrations")
    if res["resurfaced"]:
        head += f" · back from waiting: {', '.join('#' + i for i in res['resurfaced'])}"
    lines = [head]
    for r in res["synced"]:
        for d in r.get("drift") or []:
            lines.append(f"drift: #{d['id']} ({r['integration']}): {d['why']}")
    for s in res["skipped"]:
        lines.append(f"skipped {s['integration']}: {s['why']}")
    for c in res["collect"]:
        if c["mode"] == "assisted":
            lines.append(f"{c['integration']}: {c['count']} to judge" + (f" → {c['file']}" if c.get("file") else "")
                         + (f" · newest {c['newest']}" if c.get("newest") else ""))
        elif c.get("url"):
            lines.append(f"{c['integration']}: read {c['url']}")
        else:
            lines.append(f"{c['integration']}: collect (references/agent-sync.md)")
    r1, nx = res["row1"], res["next"]
    if r1 is None:
        lines.append("row 1: the list is empty")
    elif r1["status"] == "waiting":
        lines.append("row 1: nothing open (every item is waiting)")
    else:
        lines.append(f"row 1: {r1['title']} (id {r1['id']})")
    if res["booked"]:
        lines.append("booked for later, passed over: "
                     + ", ".join(f"{b['title']} (id {b['id']}, {b['booked']})" for b in res["booked"]))
        lines.append(f"next: row {nx['row']}: {nx['title']} (id {nx['id']})" if nx
                     else "next: nothing open before its booked date")
    return lines


def cmd_next(a, proj, todo):
    """Row N of the list as it is now, short. Records the row numbers like `list` does."""
    _, view = table(todo, proj.config)
    state = proj.state()
    state["view"] = view
    proj.save_state(state)
    t = today()
    note = []
    if a.n:
        label = a.n.lstrip("#")
        item_id = view.get(label)
        if item_id is None:
            print("the list is empty" if not view else f"no row {label}")
            return
        it = todo.find(item_id)
    else:
        if not view:
            print("the list is empty")
            return
        label, it, passed = first_row(todo, view, t)
        if passed:
            note = ["passed over, booked for later: "
                    + ", ".join(f"{p.title} ({p.booked})" for p in passed)]
        if it is None:
            print(note[0] if passed else "nothing open: every item is waiting")
            if passed:
                print("nothing open before its booked date")
            return
    head = [f"#{label}", PRIORITY_EMOJI.get(it.priority, "") or "no priority",
            f"due {fmt_due(it.due, t)}" if it.due else "no due date", f"id {it.id}"]
    if it.status != "open":
        head.append(it.status + (f" — {it.waiting}" if it.waiting else ""))
    if it.booked:
        head.append(f"booked {fmt_day(it.booked, t)}")
    lines = [" · ".join(head), it.title]
    if it.source:
        lines.append(f"source: {it.source}")
    parent = todo.parent_of(it.id)
    if parent:
        lines.append(f"sub-item of #{parent.id} {parent.title}")
    lines += [f"- {d}" for d in it.details]
    open_kids = [c for c in it.children if not c.done]
    lines += [f"  ↳ {c.title} (id {c.id})" for c in open_kids]
    print("\n".join(lines + note))


def cmd_state(a, proj, todo):
    state = proj.state()
    st = state.setdefault(a.name, {})
    if a.key is not None:
        if a.value is None:
            fail("state NAME KEY VALUE")
        st[a.key] = a.value
        proj.save_state(state)
    out({a.name: st})


def main(argv=None):
    p = argparse.ArgumentParser(prog="todo", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-C", dest="chdir", help="run as if started in this directory (the project)")
    p.add_argument("-q", dest="quiet", action="store_true", help="print one short line instead of JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init"); s.add_argument("--file", default="todo.md")
    s = sub.add_parser("list"); s.add_argument("--json", action="store_true"); s.add_argument("--all", action="store_true")
    s = sub.add_parser("show"); s.add_argument("id")
    sub.add_parser("row").add_argument("n")
    s = sub.add_parser("add")
    s.add_argument("--title", required=True); s.add_argument("--priority"); s.add_argument("--due"); s.add_argument("--booked")
    s.add_argument("--detail", action="append"); s.add_argument("--parent"); s.add_argument("--pin", action="store_true")
    s.add_argument("--source"); s.add_argument("--waiting"); s.add_argument("--no-order", action="store_true")
    s = sub.add_parser("set"); s.add_argument("id")
    s.add_argument("--title"); s.add_argument("--priority"); s.add_argument("--due"); s.add_argument("--booked")
    s.add_argument("--pin", action="store_true"); s.add_argument("--unpin", action="store_true"); s.add_argument("--detail", action="append")
    for name in ("done", "reopen", "drop", "unwait"):
        sub.add_parser(name).add_argument("id")
    s = sub.add_parser("wait"); s.add_argument("id"); s.add_argument("--reason", required=True); s.add_argument("--until")
    s = sub.add_parser("snooze"); s.add_argument("id"); s.add_argument("--days", type=int, default=CHASE_DAYS)
    sub.add_parser("order")
    s = sub.add_parser("reorder"); s.add_argument("ids", nargs="+")
    sub.add_parser("check")
    s = sub.add_parser("rules"); s.add_argument("action", nargs="?", choices=["add", "remove"]); s.add_argument("value", nargs="*")
    s = sub.add_parser("integrations"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("connect"); s.add_argument("name"); s.add_argument("--credentials", action="append"); s.add_argument("--set", action="append")
    s.add_argument("--type", help="the built-in integration this entry is another account of")
    s.add_argument("--custom", help="path (relative to the project root) of a custom integration module")
    s = sub.add_parser("disconnect"); s.add_argument("name"); s.add_argument("--account")
    s = sub.add_parser("auth"); s.add_argument("name", choices=["zoho"])
    s.add_argument("--client", required=True, help="env file with ZOHO_CLIENT_ID and ZOHO_CLIENT_SECRET")
    s.add_argument("--out", required=True, help="env file to write the mailbox's refresh token to")
    s.add_argument("--no-browser", action="store_true", help="print the login link instead of opening it")
    s = sub.add_parser("sync"); s.add_argument("name", nargs="?")
    sub.add_parser("candidates").add_argument("name")
    s = sub.add_parser("ingest"); s.add_argument("name"); s.add_argument("file")
    s = sub.add_parser("state"); s.add_argument("name"); s.add_argument("key", nargs="?"); s.add_argument("value", nargs="?")
    s = sub.add_parser("refresh"); s.add_argument("--json", action="store_true")
    sub.add_parser("next").add_argument("n", nargs="?")

    a = p.parse_args(argv)
    global QUIET
    QUIET = a.quiet
    if a.chdir:
        os.chdir(a.chdir)
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "auth":
        return cmd_auth(a)
    try:
        proj = Project.load()
        todo = proj.load_list()
    except NoProject as e:
        fail(str(e), 2)
    except FormatError as e:
        fail(f"list file format: {e}", 3)
    for problem in (integ.load_custom(proj.root, proj.config["integrations"])
                    + integ.load_accounts(proj.config["integrations"])):
        print(json.dumps({"warning": problem}), file=sys.stderr)
    if getattr(a, "name", None):
        a.name = integ.resolve(a.name)
    globals()[f"cmd_{a.cmd}"](a, proj, todo)


if __name__ == "__main__":
    main()
