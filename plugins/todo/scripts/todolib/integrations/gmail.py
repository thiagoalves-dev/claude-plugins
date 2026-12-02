"""Gmail (capture, assisted). The script fetches candidate emails; the agent decides which ones
ask for action and ingests only those (see references/agent-sync.md).

Settings in .todo.json:
  query          Gmail search for candidates (default: the inbox without promotions, social and
                 your own messages)
  lookback_days  first run only: how far back to look (default 3)
  max            max emails per run (default 200); more than that is an error, nothing is skipped
Credentials: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN (OAuth refresh token).
State: last_checked = unix seconds of the newest email handled (the agent writes it after ingest).
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from typing import Dict, List

API = "https://gmail.googleapis.com/gmail/v1/users/me/"
# Not `category:primary`: it matches nothing when the account has inbox tabs turned off.
DEFAULT_QUERY = "in:inbox -category:promotions -category:social -from:me"


def _token(creds: Dict[str, str]) -> str:
    data = urllib.parse.urlencode({
        "client_id": creds["GMAIL_CLIENT_ID"],
        "client_secret": creds["GMAIL_CLIENT_SECRET"],
        "refresh_token": creds["GMAIL_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def _get(path: str, tok: str, params=None):
    url = API + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def account(creds: Dict[str, str]) -> str:
    return _get("profile", _token(creds))["emailAddress"]


def test(cfg: dict, creds: Dict[str, str]) -> dict:
    return {"ok": True, "account": account(creds)}


def _search(q: str, tok: str, limit: int) -> List[str]:
    """Every matching message id, newest first. Raises when there are more than `limit`, so a run
    never moves past emails it didn't read."""
    ids: List[str] = []
    page = None
    while True:
        params = {"q": q, "maxResults": "100"}
        if page:
            params["pageToken"] = page
        res = _get("messages", tok, params)
        ids += [m["id"] for m in res.get("messages", [])]
        page = res.get("nextPageToken")
        if len(ids) > limit:
            raise RuntimeError(f"more than {limit} emails to check; raise `max` or narrow `query`")
        if not page:
            return ids


def fetch(cfg: dict, creds: Dict[str, str], state: dict) -> List[dict]:
    tok = _token(creds)
    since = int(state.get("last_checked") or time.time() - 86400 * int(cfg.get("lookback_days", 3)))
    q = f"{cfg.get('query') or DEFAULT_QUERY} after:{since}"
    ids = _search(q, tok, int(cfg.get("max", 200)))
    out: List[dict] = []
    seen_threads = set()
    for mid in ids:
        msg = _get(f"messages/{mid}", tok, {"format": "metadata",
                                                "metadataHeaders": ["From", "Subject", "Date"]})
        if msg["threadId"] in seen_threads:
            continue
        seen_threads.add(msg["threadId"])
        h = {x["name"].lower(): x["value"] for x in msg.get("payload", {}).get("headers", [])}
        ts = int(msg.get("internalDate", "0")) // 1000
        if ts <= since:
            continue
        out.append({
            "id": msg["threadId"],
            "title": h.get("subject", "(no subject)"),
            "due": None,
            "done": False,
            "details": [f"[Gmail · {h.get('from', '')} · {time.strftime('%m-%d', time.localtime(ts))}]",
                        msg.get("snippet", "")],
            "url": f"https://mail.google.com/mail/u/0/#all/{msg['threadId']}",
            "ts": ts,
        })
    return out
