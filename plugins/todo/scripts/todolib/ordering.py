"""Default order of the list. Project rules (plain text in .todo.json) are applied
on top of this by the agent, which then persists its order with `todo.py reorder`.

Waiting items carry a chase date (their due date). When it arrives, the item goes back to Open
(`resurface`) with a detail saying what it waited on, so it comes up as overdue.

Default, within Open and within Waiting:
  1. pinned items, in their current order
  2. overdue and due today, earliest first
  3. by priority (high, medium, low, none); inside a priority, dated items first
     (earliest first), then undated in their current order
Done: most recently completed first.
"""
from __future__ import annotations

import datetime as dt
from typing import List

from .model import PRIORITY_RANK, Item, TodoList


def _key(it: Item, pos: int, today: dt.date):
    if it.pinned:
        return (0, 0, "", pos)
    if it.due and dt.date.fromisoformat(it.due) <= today:
        return (1, 0, it.due, pos)
    return (2, PRIORITY_RANK[it.priority], it.due or "9999-99-99", pos)


CHASE_DAYS = 5  # default chase date for a waiting item, and the default snooze


def chase_date(today: dt.date, days: int = CHASE_DAYS) -> str:
    return (today + dt.timedelta(days=days)).isoformat()


def resurface(todo: TodoList, today: dt.date) -> List[str]:
    """Waiting items whose chase date has arrived go back to Open. Returns their ids."""
    back = []
    for it in todo.items:
        if it.status == "waiting" and it.due and dt.date.fromisoformat(it.due) <= today:
            it.details.append(f"{today.isoformat()}: chase date reached, was waiting on: {it.waiting or '?'}")
            it.status, it.waiting = "open", None
            back.append(it.id)
    return back


def default_order(todo: TodoList, today: dt.date) -> List[str]:
    """Resurface due waiting items, then sort. Returns the resurfaced ids."""
    back = resurface(todo, today)
    by_status = {}
    for pos, it in enumerate(todo.items):
        by_status.setdefault(it.status, []).append((pos, it))
    out: List[Item] = []
    for status in ("open", "waiting"):
        rows = by_status.get(status, [])
        out += [it for pos, it in sorted(rows, key=lambda r: _key(r[1], r[0], today))]
    done = by_status.get("done", [])
    out += [it for pos, it in sorted(done, key=lambda r: (r[1].completed or "", -r[0]), reverse=True)]
    todo.items = out
    return back


def reorder(todo: TodoList, ids: List[str]) -> List[str]:
    """Put the given top-level ids first, in that order, within their sections.
    Returns ids that weren't found."""
    ids = [i.lstrip("#") for i in ids]
    missing = [i for i in ids if not any(it.id == i for it in todo.items)]
    rank = {i: n for n, i in enumerate(ids)}
    order = {"open": 0, "waiting": 1, "done": 2}
    todo.items = [it for pos, it in sorted(
        enumerate(todo.items),
        key=lambda r: (order[r[1].status], 0 if r[1].id in rank else 1, rank.get(r[1].id, r[0]), r[0]),
    )]
    return missing
