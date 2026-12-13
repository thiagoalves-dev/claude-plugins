#!/usr/bin/env python3
"""weekly-planning — plan a week from the calendar, the to-do list and Trello.

The agent reads the calendar through the session's connector and talks to the person; this CLI does
everything deterministic: settings and the project's planning instructions, week dates and windows,
free gaps and work blocks, the overlap check, the to-do list and Trello cards for the week.

  config [--show]                     settings as JSON (writes .weekly-planning.json with defaults
                                      if missing; defaults come from .todo.json where it helps)
  set KEY VALUE                       change one setting (VALUE is JSON, or a plain string)
  instructions                        list the project's planning instructions (numbered)
  instructions add TEXT               add one
  instructions remove N               remove instruction N
  weeks [--count N]                   the next N weeks to choose from (default 4); week 1 = next week;
                                      on a Monday also this week (n 0)
  week [--start YYYY-MM-DD]           one week: days, workdays and their windows (default: next week)
  plan EVENTS.json --start D [--hours H] [--workdays mon,tue,…]
                                      free gaps per workday and the work blocks that fill the hours
  check BLOCKS.json EVENTS.json       blocks that overlap any event (must be empty before creating)
  grid EVENTS.json --start D [--blocks BLOCKS.json]
                                      the week as one Markdown table (days as columns, rows = real
                                      time ranges, one item per cell, new blocks in bold, a Total row)
  todo --start D                      open to-do items for that week (todo plugin), grouped
  trello --start D                    Trello cards due that week or overdue, on every list

Global: -C DIR runs as if started in DIR. Output is JSON. WEEKLY_PLANNING_TODAY overrides today.

EVENTS.json: [{"summary": "…", "calendar": "…", "start": "2026-12-07T09:00:00-06:00",
               "end": "…", "all_day": false, "transparent": false}]
  all_day events and transparent ("free") events never block time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CONFIG = ".weekly-planning.json"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DEFAULTS = {
    "work_hours_per_day": 7,            # pre-selected in /weekly-planning:run, changeable there
    "workdays": ["mon", "tue", "wed", "thu", "fri"],
    "day_window": {"start": "09:00", "end": "18:00"},
    "day_windows": {},                  # per-day overrides, e.g. {"fri": {"start": "10:00", "end": "19:00"}}
    "timezone": "",                     # IANA name; empty = the machine's local zone
    "calendars": "all",                 # "all" or a list of calendar names/ids to read
    "work_calendar": "",                # where work blocks are created (asked on first run if empty)
    "work_event_calendars": [],         # events on these calendars count toward the day's work hours
    "block_title": "Work",
    "min_block_minutes": 30,
    "sources": {"calendar": True, "todo": True, "trello": True},
    "trello": {"credentials": "", "boards": []},
    "instructions": [],                 # the project's own planning instructions, in order
    "grid_hours": {},                   # optional {"start", "end"} limits for the draft table (`grid`)
    "grid_groups": [],                  # titles shown as one item, e.g. [{"titles": ["Breakfast", "Reading"], "label": "Breakfast · Reading"}]
    "grid_hide": [],                    # event titles left out of the table (routine noise)
    "grid_rename": {},                  # long title -> short label in the table, e.g. {"Client project": "Client"}
    "grid_totals": [],                  # titles totalled in the Total row (default: block_title)
}


# ---------- basics ----------

def out(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def die(msg: str) -> None:
    out({"error": msg})
    sys.exit(1)


def today() -> dt.date:
    v = os.environ.get("WEEKLY_PLANNING_TODAY")
    return dt.date.fromisoformat(v) if v else dt.date.today()


def tz(cfg: dict):
    name = cfg.get("timezone") or ""
    if name:
        try:
            from zoneinfo import ZoneInfo
            return ZoneInfo(name)
        except Exception:
            die(f"unknown timezone {name!r}")
    return dt.datetime.now().astimezone().tzinfo


def load(root: Path) -> dict:
    p = root / CONFIG
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except ValueError as e:
        die(f"{CONFIG} is not valid JSON: {e}")


def save(root: Path, cfg: dict) -> None:
    (root / CONFIG).write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")


def merged(cfg: dict) -> dict:
    full = json.loads(json.dumps(DEFAULTS))
    for k, v in cfg.items():
        if isinstance(v, dict) and isinstance(full.get(k), dict):
            full[k].update(v)
        else:
            full[k] = v
    return full


def todo_defaults(root: Path) -> dict:
    """Trello settings borrowed from the todo plugin's .todo.json, when the project has one."""
    p = root / ".todo.json"
    try:
        t = json.loads(p.read_text())["integrations"]["trello"]
        return {"credentials": t.get("credentials", ""), "boards": list(t.get("boards", []))}
    except Exception:
        return {}


# ---------- weeks ----------

def monday(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def next_week_start() -> dt.date:
    return monday(today()) + dt.timedelta(days=7)


def parse_start(s: Optional[str]) -> dt.date:
    if not s:
        return next_week_start()
    try:
        d = dt.date.fromisoformat(s)
    except ValueError:
        die(f"bad date {s!r}, expected YYYY-MM-DD")
    return monday(d)


def hm(s: str) -> dt.time:
    h, m = s.split(":")
    return dt.time(int(h), int(m))


def window(cfg: dict, day: str) -> Tuple[str, str]:
    w = dict(cfg["day_window"])
    w.update(cfg.get("day_windows", {}).get(day, {}))
    return w["start"], w["end"]


def week_info(cfg: dict, start: dt.date, workdays: Optional[List[str]] = None) -> dict:
    workdays = workdays or cfg["workdays"]
    days = []
    for i in range(7):
        d = start + dt.timedelta(days=i)
        name = DAYS[i]
        row = {"date": d.isoformat(), "day": name, "workday": name in workdays}
        if row["workday"]:
            row["window"] = dict(zip(("start", "end"), window(cfg, name)))
        days.append(row)
    return {"start": start.isoformat(), "end": (start + dt.timedelta(days=6)).isoformat(),
            "is_next_week": start == next_week_start(), "days": days}


# ---------- gaps and blocks ----------

def parse_dt(s: str, zone) -> dt.datetime:
    v = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    if v.tzinfo is None:
        v = v.replace(tzinfo=zone)
    return v.astimezone(zone)


def busy(events: List[dict], zone) -> List[Tuple[dt.datetime, dt.datetime, dict]]:
    spans = []
    for e in events:
        if e.get("all_day") or e.get("transparent"):
            continue
        try:
            spans.append((parse_dt(e["start"], zone), parse_dt(e["end"], zone), e))
        except (KeyError, ValueError):
            continue
    return sorted(spans, key=lambda s: s[0])


def merge_spans(spans: List[Tuple[dt.datetime, dt.datetime]]) -> List[Tuple[dt.datetime, dt.datetime]]:
    res: List[List[dt.datetime]] = []
    for a, b in sorted(spans):
        if res and a <= res[-1][1]:
            res[-1][1] = max(res[-1][1], b)
        else:
            res.append([a, b])
    return [(a, b) for a, b in res]


def is_out_of_office(a: dt.datetime, b: dt.datetime, spans, work_cals) -> bool:
    """A work-calendar event that mostly overlaps one of the person's own events (a class, a doctor)
    is an out-of-office hold, not work time: at least half of it falls inside that event."""
    length = (b - a).total_seconds()
    return length > 0 and any(
        (min(b, y) - max(a, x)).total_seconds() >= length / 2 for x, y, e in spans
        if str(e.get("calendar", "")).lower() not in work_cals)


def iso(v: dt.datetime) -> str:
    return v.isoformat(timespec="minutes")


def plan_week(cfg: dict, events: List[dict], start: dt.date, hours: float,
              workdays: Optional[List[str]] = None) -> dict:
    zone = tz(cfg)
    spans = busy(events, zone)
    work_cals = {c.lower() for c in cfg.get("work_event_calendars", [])}
    min_block = dt.timedelta(minutes=int(cfg.get("min_block_minutes", 30)))
    info = week_info(cfg, start, workdays)
    days = []
    for row in info["days"]:
        if not row["workday"]:
            continue
        d = dt.date.fromisoformat(row["date"])
        ws = dt.datetime.combine(d, hm(row["window"]["start"]), zone)
        we = dt.datetime.combine(d, hm(row["window"]["end"]), zone)
        inside = [(max(a, ws), min(b, we), e) for a, b, e in spans if a < we and b > ws]
        taken = merge_spans([(a, b) for a, b, _ in inside])
        counted = merge_spans([(a, b) for a, b, e in inside
                               if str(e.get("calendar", "")).lower() in work_cals
                               and not is_out_of_office(a, b, inside, work_cals)])
        work_done = sum(((b - a) for a, b in counted), dt.timedelta())
        gaps, cur = [], ws
        for a, b in taken:
            if a > cur:
                gaps.append((cur, a))
            cur = max(cur, b)
        if cur < we:
            gaps.append((cur, we))
        need = max(dt.timedelta(hours=hours) - work_done, dt.timedelta())
        blocks = []
        for a, b in gaps:
            if need < min_block:
                break
            length = min(b - a, need)
            if length < min_block:
                continue
            blocks.append({"start": iso(a), "end": iso(a + length), "title": cfg["block_title"]})
            need -= length
        free = sum(((b - a) for a, b in gaps), dt.timedelta())
        days.append({
            "date": row["date"], "day": row["day"], "window": row["window"],
            "events": [{"summary": e.get("summary", ""), "calendar": e.get("calendar", ""),
                        "start": iso(a), "end": iso(b)} for a, b, e in inside],
            "work_from_events_h": round(work_done.total_seconds() / 3600, 2),
            "free_h": round(free.total_seconds() / 3600, 2),
            "gaps": [{"start": iso(a), "end": iso(b)} for a, b in gaps],
            "blocks": blocks,
            "planned_h": round((dt.timedelta(hours=hours) - need).total_seconds() / 3600, 2)
            if hours else 0,
            "short_h": round(need.total_seconds() / 3600, 2) if need >= min_block else 0,
        })
    return {"start": info["start"], "end": info["end"], "hours_per_day": hours,
            "timezone": str(zone), "days": days}


def grid(cfg: dict, events: List[dict], start: dt.date, blocks: Optional[List[dict]] = None) -> dict:
    """The draft as one Markdown table, one column per day (all 7). Rows are real time ranges: a new
    row starts only where something starts or ends on some day, consecutive identical rows merge, and
    rows where nothing is planned on any day are left out. One item per cell: titles in the same
    `grid_groups` entry show as one item, and adjacent pieces of one item join (e.g. "Go to gym" +
    "Gym" = "Gym"). Two different things at once show as "⚠️ A + B" (a conflict). New blocks are in
    bold. The Total row sums, per day, the hours of each `grid_totals` title; events on
    `work_event_calendars` count toward `block_title` (hidden ones too, unless at least half of one falls
    inside one of the person's own events: an out-of-office hold), and overlaps inside one title count once."""
    zone = tz(cfg)
    hide = {t.lower() for t in cfg.get("grid_hide", [])}
    ren = dict(cfg.get("grid_rename", {}) or {})
    for g in cfg.get("grid_groups", []) or []:
        for t in g.get("titles", []):
            ren[t] = g.get("label") or " · ".join(g.get("titles", []))
    work_cals = {c.lower() for c in cfg.get("work_event_calendars", [])}
    totals_for = list(cfg.get("grid_totals") or [cfg["block_title"]])
    raw = []   # (start, end, original title, shown label, new, on a work calendar)
    hidden_work = []   # (start, end) of hidden events on a work calendar: counted, not shown
    for a, b, e in busy(events, zone):
        title = (e.get("summary") or "").strip()
        on_work = str(e.get("calendar", "")).lower() in work_cals
        if not title:
            continue
        if title.lower() in hide:
            if on_work:  # hidden from the table, still counted in the Total row
                hidden_work.append((a, b))
            continue
        raw.append((a, b, title, ren.get(title, title), False, on_work))
    all_spans = busy(events, zone)
    hidden_work = [(a, b) for a, b in hidden_work if not is_out_of_office(a, b, all_spans, work_cals)]
    raw = [r if not (r[5] and is_out_of_office(r[0], r[1], all_spans, work_cals))
           else (r[0], r[1], r[2], r[3], r[4], False) for r in raw]
    for bl in blocks or []:
        t = bl.get("title") or cfg["block_title"]
        raw.append((parse_dt(bl["start"], zone), parse_dt(bl["end"], zone), t, ren.get(t, t), True, False))
    days = [start + dt.timedelta(days=i) for i in range(7)]
    # one item per label per day: join pieces that touch or overlap
    shown = []
    for d in days:
        for lab in sorted({r[3] for r in raw if r[0].date() == d}):
            pieces = sorted((r for r in raw if r[0].date() == d and r[3] == lab), key=lambda r: r[0])
            cur = None
            for a, b, _, _, new, _ in pieces:
                if cur and a <= cur[1]:
                    cur = [cur[0], max(cur[1], b), lab, cur[3] or new]
                else:
                    if cur:
                        shown.append(tuple(cur))
                    cur = [a, b, lab, new]
            if cur:
                shown.append(tuple(cur))
    lo, hi = cfg.get("grid_hours", {}).get("start"), cfg.get("grid_hours", {}).get("end")
    cuts = set()
    for a, b, _, _ in shown:
        for x in (a, b):
            cuts.add(x.time() if x.date() in days and (x.time() != dt.time(0) or x == b and x.date() == a.date()) else dt.time(0))
    cuts = sorted(c for c in cuts if (not lo or c >= hm(lo)) and (not hi or c <= hm(hi)))
    rows = []
    for t0, t1 in zip(cuts, cuts[1:]):
        cells = []
        for d in days:
            a = dt.datetime.combine(d, t0, zone); b = dt.datetime.combine(d, t1, zone)
            here = [x for x in sorted(shown, key=lambda x: x[0]) if x[0] < b and x[1] > a]
            fmt = lambda x: f"**{x[2]}**" if x[3] else x[2]
            cells.append("—" if not here else fmt(here[0]) if len(here) == 1
                         else "⚠️ " + " + ".join(fmt(x) for x in here))
        if all(c == "—" for c in cells):
            continue
        if rows and rows[-1][2] == cells and rows[-1][1] == t0:
            rows[-1][1] = t1
        else:
            rows.append([t0, t1, cells])
    total_cells, totals = [], []
    for d in days:
        day_tot = {}
        for name in totals_for:
            spans = [(a, b) for a, b, t, _, new, wk in raw
                     if a.date() == d and (t == name or (wk and name == cfg["block_title"]))]
            if name == cfg["block_title"]:
                spans += [(a, b) for a, b in hidden_work if a.date() == d]
            hrs = sum(((y - x) for x, y in merge_spans(spans)), dt.timedelta()).total_seconds() / 3600
            if hrs:
                day_tot[ren.get(name, name)] = round(hrs, 2)
        totals.append({"date": d.isoformat(), **day_tot})
        total_cells.append(" · ".join(f"{k} {v:g}" for k, v in day_tot.items()) or "—")
    lines = ["| Time | " + " | ".join(f"{DAYS[d.weekday()].capitalize()} {d.day}" for d in days) + " |",
             "|" + "---|" * 8]
    lines += [f"| {a:%H:%M}–{b:%H:%M} | " + " | ".join(c) + " |" for a, b, c in rows]
    lines.append("| **Total** | " + " | ".join(total_cells) + " |")
    return {"markdown": "\n".join(lines), "totals": totals}


def check(blocks: List[dict], events: List[dict], zone) -> List[dict]:
    spans = busy(events, zone)
    hits = []
    for bl in blocks:
        a, b = parse_dt(bl["start"], zone), parse_dt(bl["end"], zone)
        for s, e, ev in spans:
            if s < b and e > a:
                hits.append({"block": bl, "event": ev.get("summary", ""), "calendar": ev.get("calendar", ""),
                             "start": iso(s), "end": iso(e)})
    return hits


# ---------- to-do list ----------

def find_todo() -> Optional[str]:
    here = Path(__file__).resolve().parents[2]          # …/plugins (dev) or …/<plugin> parent
    cands = [here / "todo" / "scripts" / "todo.py"]
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    cands += sorted((Path(p) for p in glob.glob(str(home / "plugins" / "cache" / "*" / "todo" / "*" / "scripts" / "todo.py"))),
                    key=lambda p: p.stat().st_mtime, reverse=True)
    env = os.environ.get("WEEKLY_PLANNING_TODO")
    if env:
        cands.insert(0, Path(env))
    for c in cands:
        if c.exists():
            return str(c)
    return None


def todo_week(root: Path, start: dt.date) -> dict:
    if not (root / ".todo.json").exists():
        return {"available": False, "why": "this project has no .todo.json"}
    script = find_todo()
    if not script:
        return {"available": False, "why": "the todo plugin isn't installed"}
    r = subprocess.run([sys.executable, script, "-C", str(root), "list", "--json"],
                       capture_output=True, text=True)
    try:
        data = json.loads(r.stdout)
    except ValueError:
        return {"available": False, "why": f"todo list failed: {(r.stderr or r.stdout)[:200]}"}
    end = start + dt.timedelta(days=6)
    groups: Dict[str, list] = {"overdue": [], "this_week": [], "high_no_date": [], "waiting_this_week": []}

    def walk(items, parent=None):
        for it in items:
            if it.get("status") in ("done", "dropped"):
                continue
            due = it.get("due")
            row = {"id": it["id"], "title": it["title"], "due": due, "priority": it.get("priority"),
                   "parent": parent}
            d = dt.date.fromisoformat(due) if due else None
            if it.get("status") == "waiting":
                if d and d <= end:
                    groups["waiting_this_week"].append(row)
            elif d and d < start:
                groups["overdue"].append(row)
            elif d and d <= end:
                groups["this_week"].append(row)
            elif not d and it.get("priority") == "high":
                groups["high_no_date"].append(row)
            walk(it.get("children", []), it["title"])

    walk(data.get("items", []))
    return {"available": True, **groups}


# ---------- Trello ----------

def read_env(path: Path) -> dict:
    vals = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def trello_get(path: str, creds: dict) -> list:
    q = urllib.parse.urlencode({"key": creds["TRELLO_API_KEY"], "token": creds["TRELLO_TOKEN"]})
    sep = "&" if "?" in path else "?"
    with urllib.request.urlopen(f"https://api.trello.com/1/{path}{sep}{q}", timeout=30) as r:
        return json.loads(r.read())


def trello_week(root: Path, cfg: dict, start: dt.date, fetch=trello_get) -> dict:
    t = cfg.get("trello") or {}
    if not t.get("credentials") or not t.get("boards"):
        return {"available": False, "why": "trello credentials or boards not set (/weekly-planning:config)"}
    p = (root / t["credentials"]) if not os.path.isabs(t["credentials"]) else Path(t["credentials"])
    if not p.exists():
        return {"available": False, "why": f"credentials file {t['credentials']} not found"}
    creds = read_env(p)
    if not creds.get("TRELLO_API_KEY") or not creds.get("TRELLO_TOKEN"):
        return {"available": False, "why": "credentials file lacks TRELLO_API_KEY / TRELLO_TOKEN"}
    end = start + dt.timedelta(days=6)
    cards = []
    for b in t["boards"]:
        board = fetch(f"boards/{b}?fields=name", creds)
        lists = {l["id"]: l["name"] for l in fetch(f"boards/{b}/lists?fields=name", creds)}
        for c in fetch(f"boards/{b}/cards/open?fields=name,due,dueComplete,idList,shortUrl", creds):
            if not c.get("due") or c.get("dueComplete"):
                continue
            d = dt.date.fromisoformat(c["due"][:10])
            if d > end:
                continue
            cards.append({"title": c["name"], "due": d.isoformat(), "overdue": d < start,
                          "board": board.get("name", ""), "list": lists.get(c["idList"], ""),
                          "url": c.get("shortUrl", "")})
    cards.sort(key=lambda c: c["due"])
    return {"available": True, "cards": cards}


# ---------- CLI ----------

def read_json(path: str):
    try:
        return json.loads(sys.stdin.read() if path == "-" else Path(path).read_text())
    except (OSError, ValueError) as e:
        die(f"can't read {path}: {e}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="weekly_planning")
    ap.add_argument("-C", dest="root", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("config"); c.add_argument("--show", action="store_true")
    s = sub.add_parser("set"); s.add_argument("key"); s.add_argument("value")
    i = sub.add_parser("instructions"); i.add_argument("action", nargs="?", choices=["add", "remove"])
    i.add_argument("arg", nargs="?")
    w = sub.add_parser("weeks"); w.add_argument("--count", type=int, default=4)
    k = sub.add_parser("week"); k.add_argument("--start")
    p = sub.add_parser("plan"); p.add_argument("events"); p.add_argument("--start")
    p.add_argument("--hours", type=float); p.add_argument("--workdays")
    h = sub.add_parser("check"); h.add_argument("blocks"); h.add_argument("events")
    g = sub.add_parser("grid"); g.add_argument("events"); g.add_argument("--start"); g.add_argument("--blocks")
    t = sub.add_parser("todo"); t.add_argument("--start")
    r = sub.add_parser("trello"); r.add_argument("--start")
    a = ap.parse_args(argv)

    root = Path(a.root).resolve()
    raw = load(root)
    if a.cmd == "config":
        created = False
        if not raw and not a.show:
            raw = {k: v for k, v in DEFAULTS.items()}
            borrowed = todo_defaults(root)
            if borrowed:
                raw["trello"] = borrowed
            save(root, raw)
            created = True
        out({"created": created, "file": CONFIG, "settings": merged(raw)})
        return
    if not raw:
        die(f"no {CONFIG} here yet: run /weekly-planning:config")
    cfg = merged(raw)

    if a.cmd == "set":
        if a.key not in DEFAULTS:
            die(f"unknown setting {a.key!r}; known: {', '.join(DEFAULTS)}")
        try:
            val = json.loads(a.value)
        except ValueError:
            val = a.value
        if a.key == "workdays" and (not isinstance(val, list) or any(d not in DAYS for d in val)):
            die(f"workdays must be a list of {DAYS}")
        raw[a.key] = val
        save(root, raw)
        out({"set": a.key, "value": val})
    elif a.cmd == "instructions":
        lst = list(raw.get("instructions", []))
        if a.action == "add":
            if not a.arg:
                die("instructions add needs the text")
            lst.append(a.arg.strip())
        elif a.action == "remove":
            try:
                lst.pop(int(a.arg) - 1)
            except (TypeError, ValueError, IndexError):
                die(f"no instruction {a.arg}")
        if a.action:
            raw["instructions"] = lst
            save(root, raw)
        out({"instructions": [{"n": n, "text": x} for n, x in enumerate(lst, 1)]})
    elif a.cmd == "weeks":
        first = next_week_start()
        weeks = [{"n": n + 1, "start": (first + dt.timedelta(weeks=n)).isoformat(),
                  "end": (first + dt.timedelta(weeks=n, days=6)).isoformat(),
                  "label": "next week" if n == 0 else f"in {n + 1} weeks"}
                 for n in range(max(1, a.count))]
        if today().weekday() == 0:   # on a Monday the week that starts today can still be planned
            weeks.append({"n": 0, "start": today().isoformat(),
                          "end": (today() + dt.timedelta(days=6)).isoformat(), "label": "this week"})
        out({"weeks": weeks})
    elif a.cmd == "week":
        start = parse_start(a.start)
        if start < monday(today()):
            die("that week is in the past")
        out(week_info(cfg, start))
    elif a.cmd == "plan":
        hours = cfg["work_hours_per_day"] if a.hours is None else a.hours
        wd = [d.strip() for d in a.workdays.split(",")] if a.workdays else None
        if wd and any(d not in DAYS for d in wd):
            die(f"workdays must be from {DAYS}")
        out(plan_week(cfg, read_json(a.events), parse_start(a.start), hours, wd))
    elif a.cmd == "grid":
        out(grid(cfg, read_json(a.events), parse_start(a.start), read_json(a.blocks) if a.blocks else None))
    elif a.cmd == "check":
        out({"overlaps": check(read_json(a.blocks), read_json(a.events), tz(cfg))})
    elif a.cmd == "todo":
        out(todo_week(root, parse_start(a.start)))
    elif a.cmd == "trello":
        try:
            out(trello_week(root, cfg, parse_start(a.start)))
        except Exception as e:  # offline, bad token…
            out({"available": False, "why": f"trello failed ({type(e).__name__})"})


if __name__ == "__main__":
    main()
