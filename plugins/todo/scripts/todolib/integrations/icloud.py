"""iCloud Mail (capture, assisted). The script reads the inbox over IMAP with an app-specific
password and hands the agent candidate emails; the agent decides which ones ask for action
(references/agent-sync.md → email inboxes).

Read only: the mailbox is opened read-only and messages are fetched with BODY.PEEK, so nothing is
marked read, flagged or moved.

Settings in .todo.json:
  lookback_days  first run only: how far back to look (default 3)
  max            max emails per run (default 200); more than that is an error, nothing is skipped
Credentials:
  ICLOUD_ADDRESS       the iCloud mail address (…@icloud.com, …@me.com, or a custom domain on iCloud)
  ICLOUD_APP_PASSWORD  an app-specific password (account.apple.com → Sign-In and Security)
  ICLOUD_USER          optional: the IMAP login, when it isn't ICLOUD_ADDRESS
  ICLOUD_IMAP_HOST     optional (default imap.mail.me.com)
State: last_checked = unix seconds of the newest email handled (the agent writes it after ingest).
"""
from __future__ import annotations

import email
import email.policy
import imaplib
import re
import time
from email.utils import parsedate_to_datetime
from typing import Dict, List

from . import mailcommon

HOST = "imap.mail.me.com"
LABEL = "iCloud"
SNIPPET_MAX_SIZE = 2_000_000  # bigger messages (attachments) get no snippet


def _connect(creds: Dict[str, str]) -> imaplib.IMAP4_SSL:
    m = imaplib.IMAP4_SSL(creds.get("ICLOUD_IMAP_HOST") or HOST, 993, timeout=30)
    m.login(creds.get("ICLOUD_USER") or creds["ICLOUD_ADDRESS"], creds["ICLOUD_APP_PASSWORD"])
    return m


def account(creds: Dict[str, str]) -> str:
    m = _connect(creds)
    try:
        return creds["ICLOUD_ADDRESS"]
    finally:
        _logout(m)


def test(cfg: dict, creds: Dict[str, str]) -> dict:
    m = _connect(creds)
    try:
        typ, data = m.select("INBOX", readonly=True)
        if typ != "OK":
            raise RuntimeError("can't open INBOX")
        return {"ok": True, "account": creds["ICLOUD_ADDRESS"], "inbox": int(data[0] or 0)}
    finally:
        _logout(m)


def _logout(m) -> None:
    try:
        m.logout()
    except Exception:
        pass


def _ts(internaldate: bytes, header_date: str) -> int:
    t = imaplib.Internaldate2tuple(internaldate) if internaldate else None
    if t:
        return int(time.mktime(t))
    try:
        return int(parsedate_to_datetime(header_date).timestamp())
    except Exception:
        return 0


def _text(raw: bytes) -> str:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    try:
        part = msg.get_body(preferencelist=("plain", "html"))
        return part.get_content() if part else ""
    except Exception:
        return ""


def fetch(cfg: dict, creds: Dict[str, str], state: dict) -> List[dict]:
    since = mailcommon.since(cfg, state)
    me = creds["ICLOUD_ADDRESS"].lower()
    limit = int(cfg.get("max", 200))
    m = _connect(creds)
    try:
        typ, _ = m.select("INBOX", readonly=True)
        if typ != "OK":
            raise RuntimeError("can't open INBOX")
        # SINCE works by whole days: start the day before, then filter by the exact time.
        day = time.strftime("%d-%b-%Y", time.gmtime(since - 86400))
        typ, data = m.uid("SEARCH", None, f"SINCE {day}")
        uids = (data[0] or b"").split() if typ == "OK" else []
        if len(uids) > limit:
            raise RuntimeError(f"more than {limit} emails to check; raise `max`")
        out: List[dict] = []
        seen = set()
        for uid in reversed(uids):  # newest first
            typ, d = m.uid("FETCH", uid, "(INTERNALDATE RFC822.SIZE BODY.PEEK[HEADER.FIELDS "
                                         "(FROM SUBJECT DATE MESSAGE-ID IN-REPLY-TO REFERENCES)])")
            if typ != "OK" or not d or not isinstance(d[0], tuple):
                continue
            meta = d[0][0].decode(errors="replace")
            h = email.message_from_bytes(d[0][1], policy=email.policy.default)
            idate = re.search(r'INTERNALDATE "[^"]+"', meta)
            ts = _ts(idate.group(0).encode() if idate else b"", str(h["Date"] or ""))
            if ts <= since or mailcommon.address(str(h["From"] or "")) == me:
                continue
            # one candidate per conversation: the thread's first Message-ID
            refs = str(h["References"] or "").split() or str(h["In-Reply-To"] or "").split()
            mid = str(h["Message-ID"] or "").strip() or f"uid-{uid.decode()}"
            key = (refs[0] if refs else mid).strip("<>")
            if key in seen:
                continue
            seen.add(key)
            size = re.search(r"RFC822\.SIZE (\d+)", meta)
            snip = ""
            if size and int(size.group(1)) <= SNIPPET_MAX_SIZE:
                typ, body = m.uid("FETCH", uid, "(BODY.PEEK[])")
                if typ == "OK" and body and isinstance(body[0], tuple):
                    snip = mailcommon.snippet(_text(body[0][1]))
            out.append(mailcommon.candidate(key, str(h["Subject"] or ""), mailcommon.sender_name(str(h["From"] or "")),
                                            ts, LABEL, snip, "https://www.icloud.com/mail/"))
        return out
    finally:
        _logout(m)
