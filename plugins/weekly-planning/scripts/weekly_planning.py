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
  plan EVENTS.json --start D [--hours H] [--day-hours tue=6,…] [--workdays mon,tue,…]
                                      free gaps per workday and the work blocks that fill the hours
  map EVENTS.json --start D [--blocks BLOCKS.json] [--hours H] [--day-hours …] [--workdays …]
                                      the time left once the work blocks are in: free ranges per day
                                      inside `map_windows`, work hours per workday, all-day events
                                      (blocks from `plan` unless --blocks is given)
  check BLOCKS.json EVENTS.json       blocks that overlap any event (must be empty before creating)
  todo --start D                      open to-do items for that week (todo plugin), grouped
  trello --start D                    Trello cards due that week or overdue, on every list
  backlog                             the `backlog_review` oldest cards (least recent activity) from the
                                      Backlog list of every board the Trello token can open, skipping
                                      parked cards until their date; plus per-board counts. Only when
                                      Trello is a to-do source (.todo.json)
  backlog-act CARD ACTION [--reason R] [--until D] [--due D]
                                      apply one decision on a backlog card (after the person's go):
                                      do (--due D sets a date, else moves it to the board's to-do list),
                                      keep (comment; back to the end of the line), park (--reason is
                                      required; --until defaults to 90 days, `never` = until the
                                      person says otherwise; comment + state file),
                                      archive (closes the card)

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
BACKLOG_STATE = ".weekly-planning-backlog.json"   # parked cards: id -> until, reason
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DEFAULTS = {
    "work_hours_per_day": 8,            # where every run starts; changed per day in the Shape step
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
    "map_windows": {},                  # where free time is looked for, per day, e.g. {"sat": {"start": "10:00", "end": "14:00"}}; empty = the workdays' windows
    "min_free_minutes": 15,             # shorter free ranges are left out of the map
    "backlog_review": 5,                # backlog cards reviewed per run (oldest first); 0 = off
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
              workdays: Optional[List[str]] = None, day_hours: Optional[Dict[str, float]] = None) -> dict:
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
        target = (day_hours or {}).get(row["day"], hours)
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
        need = max(dt.timedelta(hours=target) - work_done, dt.timedelta())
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
            "date": row["date"], "day": row["day"], "window": row["window"], "hours": target,
            "events": [{"summary": e.get("summary", ""), "calendar": e.get("calendar", ""),
                        "start": iso(a), "end": iso(b)} for a, b, e in inside],
            "work_from_events_h": round(work_done.total_seconds() / 3600, 2),
            "free_h": round(free.total_seconds() / 3600, 2),
            "gaps": [{"start": iso(a), "end": iso(b)} for a, b in gaps],
            "blocks": blocks,
            "planned_h": round((dt.timedelta(hours=target) - need).total_seconds() / 3600, 2)
            if target else 0,
            "short_h": round(need.total_seconds() / 3600, 2) if need >= min_block else 0,
        })
    return {"start": info["start"], "end": info["end"], "hours_per_day": hours,
            "day_hours": dict(day_hours or {}), "timezone": str(zone), "days": days}


def map_windows(cfg: dict, workdays: List[str]) -> Dict[str, Tuple[str, str]]:
    mw = cfg.get("map_windows") or {}
    if mw:
        return {d: (w["start"], w["end"]) for d, w in mw.items() if d in DAYS}
    return {d: window(cfg, d) for d in workdays}


def week_map(cfg: dict, events: List[dict], start: dt.date, blocks: Optional[List[dict]], hours: float,
             workdays: Optional[List[str]] = None, day_hours: Optional[Dict[str, float]] = None) -> dict:
    """The time left in the week once the work blocks are in. For each day with a `map_windows`
    window: the free ranges (window minus every busy event and every block; ranges shorter than
    `min_free_minutes` left out) and their hours. Workdays also get the work hours the day reaches
    (blocks + events on `work_event_calendars` that aren't out-of-office holds) against its target,
    and `short_h` when the target doesn't fit. All-day events (holidays, birthdays) are listed per day."""
    zone = tz(cfg)
    workdays = workdays or cfg["workdays"]
    plan = plan_week(cfg, events, start, hours, workdays, day_hours)
    if blocks is None:
        blocks = [b for d in plan["days"] for b in d["blocks"]]
    spans = busy(events, zone)
    work_cals = {c.lower() for c in cfg.get("work_event_calendars", [])}
    blk = [(parse_dt(b["start"], zone), parse_dt(b["end"], zone)) for b in blocks]
    min_free = dt.timedelta(minutes=int(cfg.get("min_free_minutes", 15)))
    wins = map_windows(cfg, workdays)
    by_day = {d["date"]: d for d in plan["days"]}
    days, total = [], dt.timedelta()
    for i in range(7):
        d = start + dt.timedelta(days=i)
        name = DAYS[i]
        row = {"date": d.isoformat(), "day": name,
               "all_day": [e.get("summary", "") for e in events if e.get("all_day")
                           and str(e.get("start", ""))[:10] <= d.isoformat() < str(e.get("end", "9999"))[:10]]}
        if name in wins:
            ws = dt.datetime.combine(d, hm(wins[name][0]), zone)
            we = dt.datetime.combine(d, hm(wins[name][1]), zone)
            taken = merge_spans([(max(a, ws), min(b, we)) for a, b, _ in spans if a < we and b > ws]
                                + [(max(a, ws), min(b, we)) for a, b in blk if a < we and b > ws])
            free, cur = [], ws
            for a, b in taken:
                if a - cur >= min_free:
                    free.append((cur, a))
                cur = max(cur, b)
            if we - cur >= min_free:
                free.append((cur, we))
            free_td = sum(((b - a) for a, b in free), dt.timedelta())
            total += free_td
            row.update({"window": {"start": wins[name][0], "end": wins[name][1]},
                        "free": [{"start": f"{a:%H:%M}", "end": f"{b:%H:%M}",
                                  "h": round((b - a).total_seconds() / 3600, 2)} for a, b in free],
                        "free_h": round(free_td.total_seconds() / 3600, 2)})
        if name in workdays and d.isoformat() in by_day:
            p = by_day[d.isoformat()]
            day_blk = [(a, b) for a, b in blk if a.date() == d]
            day_spans = [(a, b, e) for a, b, e in spans if a.date() == d]
            meetings = [(a, b) for a, b, e in day_spans
                        if str(e.get("calendar", "")).lower() in work_cals
                        and not is_out_of_office(a, b, day_spans, work_cals)]
            work = sum(((b - a) for a, b in merge_spans(day_blk + meetings)), dt.timedelta())
            work_h = round(work.total_seconds() / 3600, 2)
            row.update({"work_target_h": p["hours"], "work_h": work_h,
                        "short_h": round(max(p["hours"] - work_h, 0), 2)})
        days.append(row)
    return {"start": start.isoformat(), "end": (start + dt.timedelta(days=6)).isoformat(),
            "timezone": str(zone), "free_h": round(total.total_seconds() / 3600, 2),
            "work_h": round(sum(r.get("work_h", 0) for r in days), 2),
            "blocks": blocks, "days": days}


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


def trello_send(method: str, path: str, params: dict, creds: dict) -> dict:
    q = urllib.parse.urlencode({**params, "key": creds["TRELLO_API_KEY"], "token": creds["TRELLO_TOKEN"]})
    req = urllib.request.Request(f"https://api.trello.com/1/{path}?{q}", method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def trello_creds(root: Path, cfg: dict) -> Tuple[Optional[dict], str]:
    t = cfg.get("trello") or {}
    if not t.get("credentials"):
        return None, "trello credentials not set (/weekly-planning:config)"
    p = (root / t["credentials"]) if not os.path.isabs(t["credentials"]) else Path(t["credentials"])
    if not p.exists():
        return None, f"credentials file {t['credentials']} not found"
    creds = read_env(p)
    if not creds.get("TRELLO_API_KEY") or not creds.get("TRELLO_TOKEN"):
        return None, "credentials file lacks TRELLO_API_KEY / TRELLO_TOKEN"
    return creds, ""


def trello_week(root: Path, cfg: dict, start: dt.date, fetch=trello_get) -> dict:
    t = cfg.get("trello") or {}
    if not t.get("boards"):
        return {"available": False, "why": "trello boards not set (/weekly-planning:config)"}
    creds, why = trello_creds(root, cfg)
    if creds is None:
        return {"available": False, "why": why}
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


# ---------- Backlog review ----------

def todo_uses_trello(root: Path) -> bool:
    try:
        t = json.loads((root / ".todo.json").read_text())["integrations"]["trello"]
        return bool(t.get("enabled", True))
    except Exception:
        return False


def load_backlog_state(root: Path) -> dict:
    try:
        return json.loads((root / BACKLOG_STATE).read_text())
    except (OSError, ValueError):
        return {"parked": {}}


def save_backlog_state(root: Path, state: dict) -> None:
    (root / BACKLOG_STATE).write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")


def is_backlog(name: str) -> bool:
    return name.strip().lower() == "backlog"


def backlog_review(root: Path, cfg: dict, fetch=trello_get) -> dict:
    """The oldest backlog cards to decide on this week, from every board the token can open."""
    count = int(cfg.get("backlog_review") or 0)
    if count <= 0:
        return {"available": False, "why": "backlog_review is 0 (off)"}
    if not todo_uses_trello(root):
        return {"available": False, "why": "Trello isn't a to-do source in this project (.todo.json)"}
    creds, why = trello_creds(root, cfg)
    if creds is None:
        return {"available": False, "why": why}
    now = today()
    parked = load_backlog_state(root).get("parked", {})
    boards, without, cards = [], [], []
    for b in fetch("members/me/boards?filter=open&fields=name&lists=open&list_fields=name", creds):
        lst = next((l for l in b.get("lists", []) if is_backlog(l["name"])), None)
        if lst is None:
            without.append(b["name"])
            continue
        info = {"board": b["name"], "backlog": 0, "untouched_90d": 0, "parked": 0}
        for c in fetch(f"lists/{lst['id']}/cards?fields=name,due,dateLastActivity,shortUrl", creds):
            info["backlog"] += 1
            last = dt.date.fromisoformat(c["dateLastActivity"][:10])
            age = (now - last).days
            if age > 90:
                info["untouched_90d"] += 1
            p = parked.get(c["id"])
            if p and (p["until"] is None or dt.date.fromisoformat(p["until"]) > now):
                info["parked"] += 1
                continue
            card = {"id": c["id"], "title": c["name"], "board": b["name"], "last_activity": last.isoformat(),
                    "age_days": age, "due": (c.get("due") or "")[:10] or None, "url": c.get("shortUrl", "")}
            if p:
                card["park_ended"] = {"until": p["until"], "reason": p["reason"]}
            cards.append(card)
        boards.append(info)
    cards.sort(key=lambda c: c["last_activity"])
    return {"available": True, "count": count, "review": cards[:count], "boards": boards,
            "boards_without_backlog": without}


def backlog_act(root: Path, cfg: dict, card: str, action: str, reason: Optional[str] = None,
                until: Optional[str] = None, due: Optional[str] = None,
                fetch=trello_get, send=trello_send) -> dict:
    creds, why = trello_creds(root, cfg)
    if creds is None:
        die(why)
    state = load_backlog_state(root)
    parked = state.setdefault("parked", {})
    now = today()
    if action == "park":
        if not (reason or "").strip():
            die("park needs a reason (--reason), e.g. \"saving money first\"")
        if until == "never":            # parked until the person says otherwise
            end = None
        else:
            try:
                end = dt.date.fromisoformat(until) if until else now + dt.timedelta(days=90)
            except ValueError:
                die(f"bad --until {until!r}, expected YYYY-MM-DD or never")
            if end <= now:
                die("--until must be a future date")
        when = f"until {end.isoformat()}" if end else "until further notice"
        send("POST", f"cards/{card}/actions/comments",
             {"text": f"🅿️ Parked {when}: {reason.strip()}"}, creds)
        until_s = end.isoformat() if end else None
        parked[card] = {"until": until_s, "reason": reason.strip(), "since": now.isoformat()}
        save_backlog_state(root, state)
        return {"card": card, "action": "park", "until": until_s, "reason": reason.strip()}
    if action == "keep":
        send("POST", f"cards/{card}/actions/comments",
             {"text": f"Kept in the backlog ({now.isoformat()}, weekly review)"}, creds)
        res = {"card": card, "action": "keep"}
    elif action == "archive":
        send("PUT", f"cards/{card}", {"closed": "true"}, creds)
        res = {"card": card, "action": "archive"}
    elif action == "do":
        if due:
            try:
                dt.date.fromisoformat(due)
            except ValueError:
                die(f"bad --due {due!r}, expected YYYY-MM-DD")
            send("PUT", f"cards/{card}", {"due": f"{due}T12:00:00.000Z"}, creds)
            res = {"card": card, "action": "do", "due": due}
        else:
            board = fetch(f"cards/{card}/board?fields=name&lists=open&list_fields=name", creds)
            names = {"to do", "todo"}
            target = next((l for l in board.get("lists", []) if l["name"].strip().lower() in names), None)
            if target is None:
                die(f"board {board.get('name', '')!r} has no To do list; give --due instead")
            send("PUT", f"cards/{card}", {"idList": target["id"], "pos": "bottom"}, creds)
            res = {"card": card, "action": "do", "moved_to": target["name"]}
    else:
        die(f"unknown action {action!r}: do, keep, park, archive")
    if parked.pop(card, None) is not None:
        save_backlog_state(root, state)
    return res


# ---------- CLI ----------

def read_json(path: str):
    try:
        return json.loads(sys.stdin.read() if path == "-" else Path(path).read_text())
    except (OSError, ValueError) as e:
        die(f"can't read {path}: {e}")


def parse_day_hours(s: Optional[str]) -> Dict[str, float]:
    """"tue=6,thu=5.5" -> {"tue": 6.0, "thu": 5.5}"""
    res = {}
    for part in (s or "").split(","):
        if not part.strip():
            continue
        try:
            k, v = part.split("=")
            k = k.strip().lower()
            if k not in DAYS:
                raise ValueError
            res[k] = float(v)
        except ValueError:
            die(f"bad --day-hours {part!r}, expected e.g. tue=6")
    return res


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
    p.add_argument("--hours", type=float); p.add_argument("--workdays"); p.add_argument("--day-hours")
    m = sub.add_parser("map"); m.add_argument("events"); m.add_argument("--start"); m.add_argument("--blocks")
    m.add_argument("--hours", type=float); m.add_argument("--workdays"); m.add_argument("--day-hours")
    h = sub.add_parser("check"); h.add_argument("blocks"); h.add_argument("events")
    t = sub.add_parser("todo"); t.add_argument("--start")
    r = sub.add_parser("trello"); r.add_argument("--start")
    sub.add_parser("backlog")
    b = sub.add_parser("backlog-act"); b.add_argument("card")
    b.add_argument("action", choices=["do", "keep", "park", "archive"])
    b.add_argument("--reason"); b.add_argument("--until"); b.add_argument("--due")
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
        if a.key == "map_windows" and (not isinstance(val, dict) or any(
                d not in DAYS or not isinstance(w, dict) or not {"start", "end"} <= set(w) for d, w in val.items())):
            die('map_windows must look like {"mon": {"start": "10:00", "end": "20:00"}, …}')
        if a.key == "backlog_review" and (not isinstance(val, int) or isinstance(val, bool) or val < 0):
            die("backlog_review must be a whole number (0 = off)")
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
    elif a.cmd in ("plan", "map"):
        hours = cfg["work_hours_per_day"] if a.hours is None else a.hours
        wd = [d.strip() for d in a.workdays.split(",")] if a.workdays else None
        if wd and any(d not in DAYS for d in wd):
            die(f"workdays must be from {DAYS}")
        dh = parse_day_hours(a.day_hours)
        if a.cmd == "plan":
            out(plan_week(cfg, read_json(a.events), parse_start(a.start), hours, wd, dh))
        else:
            out(week_map(cfg, read_json(a.events), parse_start(a.start),
                         read_json(a.blocks) if a.blocks else None, hours, wd, dh))
    elif a.cmd == "check":
        out({"overlaps": check(read_json(a.blocks), read_json(a.events), tz(cfg))})
    elif a.cmd == "todo":
        out(todo_week(root, parse_start(a.start)))
    elif a.cmd == "trello":
        try:
            out(trello_week(root, cfg, parse_start(a.start)))
        except Exception as e:  # offline, bad token…
            out({"available": False, "why": f"trello failed ({type(e).__name__})"})
    elif a.cmd == "backlog":
        try:
            out(backlog_review(root, cfg))
        except Exception as e:
            out({"available": False, "why": f"trello failed ({type(e).__name__})"})
    elif a.cmd == "backlog-act":
        out(backlog_act(root, cfg, a.card, a.action, a.reason, a.until, a.due))


if __name__ == "__main__":
    main()
