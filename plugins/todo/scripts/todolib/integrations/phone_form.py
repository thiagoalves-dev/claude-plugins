"""Phone form: to-dos added on the To-do Inbox page (pages/phone-form.html).

Agent mode: the page's database is only reachable through the session's ArtifactData tool,
so the agent saves the entries as JSON files and `todo.py ingest phone-form <folder>` reads
them here. Each file is one entry; its name is the entry's id.

Each Claude account has its own form. Settings hold one per account, switched on and off separately:
  {"enabled": <any form on>, "forms": {"<email>": {"url": "<page link>", "enabled": true}}}
A session only ever uses the form of the account it's logged in to.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path
from typing import List, Optional

from ..model import ITEM_RE

PRIORITIES = ("high", "medium", "low")


def session_account() -> Optional[str]:
    """The email of the Claude account this session is logged in to; None if it can't be told."""
    try:
        res = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, timeout=20)
        data = json.loads(res.stdout)
        return str(data["email"]).strip().lower() if data.get("loggedIn") and data.get("email") else None
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return None


def session_form(cfg: dict, account: Optional[str]) -> Optional[dict]:
    """The switched-on form of this account, or None. Never another account's."""
    form = (cfg.get("forms") or {}).get(account) if account else None
    return form if form and form.get("enabled") else None


def connect(cfg: dict, account: str, url: Optional[str]) -> None:
    """Switch this account's form on. `url` is needed only the first time."""
    form = cfg.setdefault("forms", {}).setdefault(account, {})
    if url:
        form["url"] = url
    if not form.get("url"):
        if not form:
            del cfg["forms"][account]
        raise ValueError(f"no form for {account} yet: publish its page and pass --set url=<link>")
    form["enabled"] = True
    cfg["enabled"] = True


def disconnect(cfg: dict, account: str) -> None:
    """Switch this account's form off; its link and the other accounts' forms stay."""
    forms = cfg.get("forms") or {}
    if account not in forms:
        raise ValueError(f"{account} has no form here")
    forms[account]["enabled"] = False
    cfg["enabled"] = any(f.get("enabled") for f in forms.values())


def describe(cfg: dict, account: Optional[str]) -> str:
    """The status table's account cell: the accounts whose forms are on."""
    on = [a for a, f in (cfg.get("forms") or {}).items() if f.get("enabled")]
    return ", ".join(a + (" (this session)" if a == account else "") for a in on)


def read_folder(folder: Path) -> List[dict]:
    """The folder's entries as external items, oldest first. An entry that can't be read is an
    error, so none is skipped (and later deleted from the form) unseen."""
    rows = []
    for path in sorted(folder.rglob("*.json")):
        try:
            entry = json.loads(path.read_text())
            rows.append((str(entry.get("submitted_at") or ""), to_item(path.stem, entry)))
        except (ValueError, AttributeError) as e:
            raise ValueError(f"{path.name}: {e}") from e
    return [item for _, item in sorted(rows, key=lambda r: r[0])]


def to_item(entry_id: str, entry: dict) -> dict:
    title = " ".join(str(entry.get("title") or "").split())
    if not title:
        raise ValueError("entry has no title")
    priority = entry.get("priority")
    details = [f"[Phone form · {_day(entry)}]"]
    for line in str(entry.get("notes") or "").splitlines():
        line = line.strip()
        if line:
            # A note that looks like an item line must stay a note.
            details.append(f"· {line}" if ITEM_RE.match(line) else line)
    return {"id": entry_id, "title": title, "due": _date(entry.get("due")), "done": False,
            "priority": priority if priority in PRIORITIES else None, "details": details, "url": None}


def _date(value) -> Optional[str]:
    try:
        return dt.date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return None


def _day(entry: dict) -> str:
    """The local MM-DD it was added, from submitted_at (UTC) and tz_offset_min."""
    try:
        sent = dt.datetime.strptime(str(entry["submitted_at"])[:19], "%Y-%m-%dT%H:%M:%S")
        return (sent + dt.timedelta(minutes=int(entry.get("tz_offset_min") or 0))).strftime("%m-%d")
    except (KeyError, TypeError, ValueError):
        return "date unknown"
