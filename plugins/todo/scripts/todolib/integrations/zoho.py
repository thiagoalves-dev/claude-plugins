"""Zoho Mail (capture, assisted). The script reads the inbox through the Zoho Mail REST API (the
free plan has no IMAP) and hands the agent candidate emails; the agent decides which ones ask for
action (references/agent-sync.md → email inboxes).

Read only: the adapter only lists messages; it never marks, moves or sends anything.

Settings in .todo.json:
  lookback_days  first run only: how far back to look (default 3)
  max            max emails per run (default 200); more than that is an error, nothing is skipped
Credentials (one or more env files; a shared client file plus one token file per mailbox works):
  ZOHO_CLIENT_ID, ZOHO_CLIENT_SECRET  an API client from api-console.zoho.com (Server-based
                                      application, redirect http://localhost:8765/callback)
  ZOHO_REFRESH_TOKEN                  from `todo.py auth zoho --client F --out F`
  ZOHO_ACCOUNTS_SERVER                optional (default https://accounts.zoho.com; .eu, .in… by region)
State: last_checked = unix seconds of the newest email handled (the agent writes it after ingest).

HTTP goes through curl when it's installed: some system Pythons (macOS's LibreSSL build) fail the
TLS handshake with Zoho's mail servers. Access tokens are cached outside the project for their
hour, because Zoho limits how often a refresh token can mint one.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from . import mailcommon

LABEL = "Zoho"
SCOPES = "ZohoMail.messages.READ,ZohoMail.accounts.READ,ZohoMail.folders.READ"
PORT = 8765
REDIRECT = f"http://localhost:{PORT}/callback"
PAGE = 100


def _accounts_server(creds: Dict[str, str]) -> str:
    return (creds.get("ZOHO_ACCOUNTS_SERVER") or "https://accounts.zoho.com").rstrip("/")


def _mail_api(creds: Dict[str, str]) -> str:
    """accounts.zoho.<tld> → mail.zoho.<tld>/api (the region the account lives in)."""
    host = urllib.parse.urlparse(_accounts_server(creds)).netloc or "accounts.zoho.com"
    return "https://" + host.replace("accounts.", "mail.", 1) + "/api"


def _http(method: str, url: str, headers: Optional[Dict[str, str]] = None,
          data: Optional[bytes] = None) -> dict:
    """One request; raises urllib.error.HTTPError on a non-2xx reply, like urllib."""
    headers = headers or {}
    if shutil.which("curl"):
        cmd = ["curl", "-sS", "--max-time", "30", "-X", method, url, "-w", "\n%{http_code}"]
        for k, v in headers.items():
            cmd += ["-H", f"{k}: {v}"]
        if data is not None:
            cmd += ["--data-binary", "@-"]
        res = subprocess.run(cmd, input=data, capture_output=True)
        if res.returncode != 0:
            raise RuntimeError(f"curl failed: {res.stderr.decode(errors='replace').strip()}")
        body, _, code = res.stdout.decode(errors="replace").rpartition("\n")
        if not code.startswith("2"):
            raise urllib.error.HTTPError(url, int(code or 0), body[:300], None, io.BytesIO(body.encode()))
        return json.loads(body) if body.strip() else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode()
        return json.loads(text) if text.strip() else {}


def _cache_path(creds: Dict[str, str]) -> Path:
    key = hashlib.sha256(creds["ZOHO_REFRESH_TOKEN"].encode()).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"todo-zoho-{key}.json"


def _token(creds: Dict[str, str]) -> str:
    cache = _cache_path(creds)
    try:
        c = json.loads(cache.read_text())
        if c.get("expires", 0) > time.time() + 60:
            return c["access_token"]
    except (OSError, ValueError, KeyError):
        pass
    data = urllib.parse.urlencode({
        "refresh_token": creds["ZOHO_REFRESH_TOKEN"], "client_id": creds["ZOHO_CLIENT_ID"],
        "client_secret": creds["ZOHO_CLIENT_SECRET"], "grant_type": "refresh_token"}).encode()
    tok = _http("POST", _accounts_server(creds) + "/oauth/v2/token",
                {"Content-Type": "application/x-www-form-urlencoded"}, data)
    if "access_token" not in tok:
        # Zoho answers 200 with {"error": "invalid_code"} for a revoked token
        raise urllib.error.HTTPError(_accounts_server(creds), 401, f"token refresh failed: {tok.get('error', tok)}",
                                     None, None)
    fd = os.open(cache, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"access_token": tok["access_token"],
                   "expires": time.time() + int(tok.get("expires_in", 3600))}, f)
    return tok["access_token"]


class _Client:
    def __init__(self, creds: Dict[str, str]):
        self.api = _mail_api(creds)
        self.headers = {"Authorization": "Zoho-oauthtoken " + _token(creds)}
        acct = self.get("/accounts")["data"][0]
        self.aid = acct["accountId"]
        self.address = (acct.get("primaryEmailAddress") or acct.get("mailboxAddress") or "").lower()

    def get(self, path: str, params: Optional[dict] = None) -> dict:
        url = self.api + path + ("?" + urllib.parse.urlencode(params) if params else "")
        return _http("GET", url, self.headers)

    def inbox_id(self) -> str:
        for f in self.get(f"/accounts/{self.aid}/folders")["data"]:
            if str(f.get("folderType", "")).lower() == "inbox":
                return f["folderId"]
        raise RuntimeError("no Inbox folder")


def account(creds: Dict[str, str]) -> str:
    return _Client(creds).address


def test(cfg: dict, creds: Dict[str, str]) -> dict:
    c = _Client(creds)
    c.inbox_id()
    return {"ok": True, "account": c.address}


def fetch(cfg: dict, creds: Dict[str, str], state: dict) -> List[dict]:
    since = mailcommon.since(cfg, state)
    limit = int(cfg.get("max", 200))
    c = _Client(creds)
    folder = c.inbox_id()
    msgs: List[dict] = []
    start = 1
    while True:  # newest first; stop at the first page that reaches back past `since`
        page = c.get(f"/accounts/{c.aid}/messages/view",
                     {"folderId": folder, "limit": PAGE, "start": start, "sortorder": "false"}).get("data") or []
        newer = [m for m in page if int(m.get("receivedTime") or 0) // 1000 > since]
        msgs += newer
        if len(msgs) > limit:
            raise RuntimeError(f"more than {limit} emails to check; raise `max`")
        if len(newer) < len(page) or len(page) < PAGE:
            break
        start += PAGE
    out: List[dict] = []
    seen = set()
    import html
    for m in msgs:
        sender = html.unescape(str(m.get("sender") or m.get("fromAddress") or ""))
        if mailcommon.address(html.unescape(str(m.get("fromAddress") or ""))) == c.address:
            continue
        key = str(m.get("threadId") or m["messageId"])
        if key in seen:
            continue
        seen.add(key)
        out.append(mailcommon.candidate(
            key, html.unescape(str(m.get("subject") or "")), mailcommon.sender_name(sender),
            int(m.get("receivedTime") or 0) // 1000, LABEL,
            mailcommon.snippet(html.unescape(str(m.get("summary") or ""))),
            f"https://mail.zoho.com/zm/#mail/folder/inbox/p/{m['messageId']}"))
    return out


def authorize(client: Dict[str, str], open_browser: bool = True) -> Dict[str, str]:
    """The one-time browser login for one mailbox. Returns the env lines to save."""
    import http.server
    import secrets
    import threading
    import webbrowser

    state = secrets.token_urlsafe(16)
    result: Dict[str, str] = {}
    done = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state:
                result.update({k: v[0] for k, v in q.items()})
                done.set()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab.")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = _accounts_server(client) + "/oauth/v2/auth?" + urllib.parse.urlencode({
        "scope": SCOPES, "client_id": client["ZOHO_CLIENT_ID"], "response_type": "code",
        "access_type": "offline", "prompt": "consent", "redirect_uri": REDIRECT, "state": state})
    print(f"Log in to Zoho as the mailbox to connect, then allow access:\n\n{url}\n", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        if not done.wait(300):
            raise RuntimeError("timed out waiting for the Zoho login")
    finally:
        srv.shutdown()
    if "code" not in result:
        raise RuntimeError(f"no code received: {result.get('error', result)}")
    server = (result.get("accounts-server") or _accounts_server(client)).rstrip("/")
    tok = _http("POST", server + "/oauth/v2/token", {"Content-Type": "application/x-www-form-urlencoded"},
                urllib.parse.urlencode({
                    "code": result["code"], "client_id": client["ZOHO_CLIENT_ID"],
                    "client_secret": client["ZOHO_CLIENT_SECRET"], "redirect_uri": REDIRECT,
                    "grant_type": "authorization_code"}).encode())
    if "refresh_token" not in tok:
        raise RuntimeError(f"no refresh token: {tok.get('error', tok)}")
    return {"ZOHO_REFRESH_TOKEN": tok["refresh_token"], "ZOHO_ACCOUNTS_SERVER": server}
