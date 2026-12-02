"""Linear (mirror). Issues assigned to the API key's user, in chosen workflow states.

Settings in .todo.json:
  states   workflow state names whose issues are to-dos (required, e.g. ["Todo", "In Progress"])
  team     team key to limit to (optional, e.g. "ENG")
  done_states  state names that mean done (default: Done, Shipped, Canceled, Duplicate)
Credentials: LINEAR_API_KEY (personal API key).

An issue in `states` is an open item; in `done_states` it's done (so items close when the
issue ships; done issues are read back 30 days). Issues in other states are ignored.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Dict, List

API = "https://api.linear.app/graphql"
DEFAULT_DONE = ["Done", "Shipped", "Canceled", "Cancelled", "Duplicate"]
PRIORITY = {1: "high", 2: "high", 3: "medium", 4: "low"}  # urgent, high, medium, low


def _q(query: str, variables: dict, creds: Dict[str, str]) -> dict:
    req = urllib.request.Request(API, data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": creds["LINEAR_API_KEY"],
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.load(r)
    if res.get("errors"):
        raise RuntimeError(res["errors"][0].get("message", "Linear error"))
    return res["data"]


def account(creds: Dict[str, str]) -> str:
    return _q("{ viewer { email } }", {}, creds)["viewer"]["email"]


def test(cfg: dict, creds: Dict[str, str]) -> dict:
    me = _q("{ viewer { name email } }", {}, creds)["viewer"]
    if not cfg.get("states"):
        raise ValueError("set states (workflow state names that count as to-dos) in .todo.json")
    return {"ok": True, "user": me["name"]}


QUERY = """
query($filter: IssueFilter, $after: String) {
  viewer { assignedIssues(filter: $filter, first: 100, after: $after) {
    nodes { id identifier title url dueDate priority state { name } team { key } }
    pageInfo { hasNextPage endCursor }
  } }
}"""


def fetch(cfg: dict, creds: Dict[str, str], state: dict) -> List[dict]:
    states = list(cfg.get("states") or [])
    if not states:
        raise ValueError("set states in .todo.json")
    done = list(cfg.get("done_states") or DEFAULT_DONE)
    # open issues in `states`, plus issues that reached a done state in the last 30 days
    flt: dict = {"or": [{"state": {"name": {"in": states}}},
                        {"and": [{"state": {"name": {"in": done}}}, {"updatedAt": {"gt": "-P30D"}}]}]}
    if cfg.get("team"):
        flt["team"] = {"key": {"eq": cfg["team"]}}
    out, after = [], None
    while True:
        page = _q(QUERY, {"filter": flt, "after": after}, creds)["viewer"]["assignedIssues"]
        for n in page["nodes"]:
            is_done = n["state"]["name"] in done
            out.append({
                "id": n["identifier"],
                "title": f"{n['identifier']} {n['title']}",
                "due": n.get("dueDate"),
                "done": is_done,
                "priority": PRIORITY.get(n.get("priority")),
                "details": [f"[Linear · {n['state']['name']}]"],
                "url": n["url"],
            })
        if not page["pageInfo"]["hasNextPage"]:
            return out
        after = page["pageInfo"]["endCursor"]
