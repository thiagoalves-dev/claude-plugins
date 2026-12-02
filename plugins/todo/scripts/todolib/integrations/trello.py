"""Trello (mirror). Reads cards from the configured boards and lists.

Settings in .todo.json:
  boards       board ids to read
  lists        list names whose open cards are to-dos   (default: To do, Todo, Doing, Review)
  done_lists   list names that mean done                (default: Done)
Credentials: TRELLO_API_KEY, TRELLO_TOKEN.

A card in `lists` is an open item; a card in `done_lists`, or with its due date marked complete,
is done. Cards in other lists (e.g. Backlog) are ignored. Archived cards aren't fetched, so an
item whose card was archived shows up as drift ("not in source any more").
"""
from __future__ import annotations

import datetime as dt
import json
import urllib.parse
import urllib.request
from typing import Dict, List

API = "https://api.trello.com/1/"
DEFAULT_LISTS = ["To do", "Todo", "To Do", "Doing", "Review"]
DEFAULT_DONE = ["Done"]


def _get(path: str, creds: Dict[str, str], **params):
    params.update(key=creds["TRELLO_API_KEY"], token=creds["TRELLO_TOKEN"])
    url = API + path + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def _local_date(iso):
    """Trello stores due dates in UTC; the list uses the local calendar date."""
    if not iso:
        return None
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return t.astimezone().date().isoformat()


def _norm(names: List[str]) -> set:
    return {n.strip().lower() for n in names}


def account(creds: Dict[str, str]) -> str:
    """Who the token belongs to. Trello returns the email only to tokens with the account scope."""
    me = _get("members/me", creds, fields="email,username")
    return me.get("email") or "@" + me["username"]


def test(cfg: dict, creds: Dict[str, str]) -> dict:
    me = _get("members/me", creds, fields="username")
    boards = []
    for b in cfg.get("boards", []):
        info = _get(f"boards/{b}", creds, fields="name", lists="open", list_fields="name")
        boards.append({"id": b, "name": info["name"], "lists": [l["name"] for l in info.get("lists", [])]})
    return {"ok": True, "user": me.get("username"), "boards": boards}


def fetch(cfg: dict, creds: Dict[str, str], state: dict) -> List[dict]:
    want = _norm(cfg.get("lists") or DEFAULT_LISTS)
    done = _norm(cfg.get("done_lists") or DEFAULT_DONE)
    out: List[dict] = []
    for b in cfg.get("boards", []):
        board = _get(f"boards/{b}", creds, fields="name", lists="all", list_fields="name,closed")
        lists = {l["id"]: l["name"] for l in board.get("lists", [])}
        cards = _get(f"boards/{b}/cards/open", creds,
                     fields="name,idList,due,dueComplete,closed,shortUrl")
        for c in cards:
            lname = lists.get(c["idList"], "")
            key = lname.strip().lower()
            if key in want:
                is_done = bool(c.get("dueComplete"))
            elif key in done:
                is_done = True
            else:
                continue
            out.append({
                "id": c["id"],
                "title": c["name"],
                "due": _local_date(c.get("due")),
                "done": is_done,
                "details": [f"[Trello · {board['name']} · {lname}]"],
                "url": c.get("shortUrl"),
            })
    return out
