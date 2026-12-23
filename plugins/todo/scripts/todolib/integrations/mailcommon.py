"""Shared helpers for the email inbox integrations (Gmail, iCloud, Zoho): the first-run window and
the shape of one candidate."""
from __future__ import annotations

import re
import time
from email.utils import parseaddr
from typing import Optional


def since(cfg: dict, state: dict) -> int:
    """Unix seconds: emails at or before this were already handled."""
    return int(float(state.get("last_checked") or time.time() - 86400 * int(cfg.get("lookback_days", 3))))


def sender_name(from_header: str) -> str:
    name, addr = parseaddr(from_header or "")
    return name or addr or (from_header or "").strip()


def address(from_header: str) -> str:
    return parseaddr(from_header or "")[1].lower()


def snippet(text: Optional[str], limit: int = 200) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def candidate(id_: str, subject: str, sender: str, ts: int, label: str, snip: str,
              url: Optional[str]) -> dict:
    return {
        "id": id_,
        "title": (subject or "").strip() or "(no subject)",
        "due": None,
        "done": False,
        "details": [f"[{label} · {sender} · {time.strftime('%m-%d', time.localtime(ts))}]", snip],
        "url": url,
        "ts": ts,
    }
