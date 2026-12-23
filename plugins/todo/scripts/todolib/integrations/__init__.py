"""Integrations the plugin supports, and how their items merge into the list.

Every integration is one of two kinds:
  mirror  — the source is the truth (Trello, Linear). Sync adds
            missing items, updates due dates and closes items whose source closed.
  capture — the source only feeds asks in (Slack, Gmail). Sync adds new items and
            never updates or closes anything.

And one of three modes:
  script   — an adapter module in this package fetches items with the project's
             credentials (`todo.py sync` runs it).
  assisted — an adapter fetches candidates with the project's credentials
             (`todo.py candidates <name>`), the agent judges which ones are real
             to-dos and hands those to `todo.py ingest` (e.g. Gmail).
  agent   — the source is reached through MCP tools in the session (e.g. the
            claude.ai Slack connector); the skill collects items and hands them
            to `todo.py ingest <name> <file.json>`. The phone form hands over a
            folder of saved entries instead.

An integration with a connector fallback (Gmail) runs in agent mode through the
session's connector when the project configures no credential file, and in its
own mode when it does. `mode_for(spec, cfg)` is the mode a project actually uses.

Nothing here ever writes to a source. Write-back is a separate action that needs
the person's go.

A built-in integration can run for more than one account (two mailboxes, two Trello
logins): each extra account is its own .todo.json entry, named freely and marked
`"type": "<built-in>"`, with its own credentials, settings and state. `load_accounts`
registers them for the run; their items carry `<entry name>:<id>` as their source.

Built-in integrations are public services only. A project adds its own (an
internal tool, say) as a custom integration: a module in the project, named by
`"custom": "<path>"` in that integration's .todo.json entry, holding a SPEC dict
plus the same account/test/fetch functions as a built-in adapter. `load_custom`
adds them to REGISTRY for the run.

An integration runs for a project only when .todo.json enables it AND its
credentials are present (agent-mode integrations have no credential file; the
connect skill verifies the connector with a test call instead).

External item shape (what adapters return and `ingest` accepts):
  {"id": "<external id>", "title": str, "due": "YYYY-MM-DD"|null,
   "done": bool, "priority": "high"|"medium"|"low"|null,
   "details": [str], "url": str|null}
"""
from __future__ import annotations

import dataclasses
import importlib
import importlib.util
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from ..model import Item, TodoList


@dataclass
class Spec:
    name: str
    kind: str  # mirror | capture
    mode: str  # script | assisted | agent
    description: str
    credential_keys: List[str] = field(default_factory=list)
    settings: Dict[str, str] = field(default_factory=dict)  # setting -> what it is
    implemented: bool = False
    done_drift_default: bool = True  # default for the report_done_drift setting
    label: str = ""  # the name people see; `name` stays the id used in settings and sources
    custom: str = ""  # custom integrations: the module's path, relative to the project root
    type: str = ""  # a second account of a built-in integration: the built-in's name
    connector: bool = False  # no credential file configured → agent mode through the session's connector

    @property
    def title(self) -> str:
        return self.label or self.name


REGISTRY: Dict[str, Spec] = {s.name: s for s in [
    Spec("trello", "mirror", "script", "Trello cards on chosen boards and lists",
         ["TRELLO_API_KEY", "TRELLO_TOKEN"],
         {"boards": "board ids to read", "lists": "list names to read (e.g. To do, Doing, Review)",
          "done_lists": "list names that mean done (e.g. Done)"}, implemented=True, label="Trello"),
    Spec("gmail", "capture", "assisted", "Gmail: new emails that ask for action",
         ["GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN"],
         {"query": "Gmail search for candidates (default: in:inbox -from:me, without promotions and social)",
          "lookback_days": "first run: days to look back (default 3)",
          "ignore": "plain-text kinds of email never to add (optional list)"},
         implemented=True, label="Gmail", connector=True),
    Spec("icloud", "capture", "assisted", "iCloud Mail: new emails that ask for action (IMAP)",
         ["ICLOUD_ADDRESS", "ICLOUD_APP_PASSWORD"],
         {"lookback_days": "first run: days to look back (default 3)",
          "max": "max emails per run (default 200)",
          "ignore": "plain-text kinds of email never to add (optional list)"},
         implemented=True, label="iCloud"),
    Spec("zoho", "capture", "assisted", "Zoho Mail: new emails that ask for action (REST API)",
         ["ZOHO_CLIENT_ID", "ZOHO_CLIENT_SECRET", "ZOHO_REFRESH_TOKEN"],
         {"lookback_days": "first run: days to look back (default 3)",
          "max": "max emails per run (default 200)",
          "ignore": "plain-text kinds of email never to add (optional list)"},
         implemented=True, label="Zoho"),
    Spec("linear", "mirror", "script", "Linear issues assigned to you, in chosen states",
         ["LINEAR_API_KEY"],
         {"states": "workflow state names that are to-dos (e.g. Todo, In Progress)",
          "team": "team key (optional)", "done_states": "state names that mean done (optional)"},
         implemented=True, label="Linear"),
    Spec("slack", "capture", "agent", "Slack DMs and mentions that ask you for something",
         [], {"user_id": "your Slack user id",
              "ignore": "plain-text kinds of asks never to add (optional list)"}, implemented=True, label="Slack"),
    Spec("phone-form", "capture", "agent", "To-dos you add from your phone on a private claude.ai page",
         [], {"url": "the claude.ai link of this session's account's form (one form per Claude account)"},
         implemented=True, label="Phone form"),
]}


BUILTIN = frozenset(REGISTRY)
_CUSTOM_MODULES: Dict[str, object] = {}
CUSTOM_MODES = ("script", "assisted")
# Integrations that can run more than once in a project (one entry per account).
MULTI_ACCOUNT = ("trello", "gmail", "icloud", "zoho", "linear")


def add_account(name: str, type_: str, label: str = "") -> Spec:
    """Register `name` as another account of the built-in integration `type_` (e.g. a second
    mailbox: "zoho-sales" of type "zoho"). It gets its own settings, credentials and state."""
    if name in BUILTIN:
        raise ValueError(f"{name!r} is a built-in integration; give the account another name")
    if type_ not in MULTI_ACCOUNT:
        raise ValueError(f"{type_!r} can't have more than one account here "
                         f"(only {', '.join(MULTI_ACCOUNT)})")
    base = REGISTRY[type_]
    suffix = name[len(type_) + 1:] if name.startswith(type_ + "-") else name
    spec = dataclasses.replace(base, name=name, type=type_, label=label or f"{base.title} ({suffix})",
                               connector=False)
    REGISTRY[name] = spec
    return spec


def load_accounts(integrations: Dict[str, dict]) -> List[str]:
    """Register every extra account the project's .todo.json names with "type"."""
    problems = []
    for name, cfg in integrations.items():
        if isinstance(cfg, dict) and cfg.get("type") and not cfg.get("custom"):
            try:
                add_account(name, cfg["type"], cfg.get("label", ""))
            except ValueError as e:
                problems.append(str(e))
    return problems


def load_custom_module(name: str, root: Path, path: str):
    """Import a project's custom integration module and register its Spec."""
    if name in BUILTIN:
        raise ValueError(f"{name!r} is a built-in integration; give the custom one another name")
    file = (root / path).resolve()
    if not file.is_file():
        raise ValueError(f"custom integration {name!r}: {path} not found in {root}")
    mod_spec = importlib.util.spec_from_file_location(f"todo_custom_{name.replace('-', '_')}", file)
    mod = importlib.util.module_from_spec(mod_spec)
    mod_spec.loader.exec_module(mod)
    meta = getattr(mod, "SPEC", None)
    if not isinstance(meta, dict):
        raise ValueError(f"custom integration {name!r}: {path} has no SPEC dict")
    kind, mode = meta.get("kind"), meta.get("mode", "script")
    if kind not in ("mirror", "capture"):
        raise ValueError(f"custom integration {name!r}: SPEC kind must be mirror or capture")
    if mode not in CUSTOM_MODES:
        raise ValueError(f"custom integration {name!r}: SPEC mode must be one of {', '.join(CUSTOM_MODES)}")
    missing = [f for f in ("account", "test", "fetch") if not callable(getattr(mod, f, None))]
    if missing:
        raise ValueError(f"custom integration {name!r}: {path} is missing {', '.join(missing)}()")
    spec = Spec(name, kind, mode, meta.get("description", ""),
                list(meta.get("credential_keys", [])), dict(meta.get("settings", {})),
                implemented=True, done_drift_default=meta.get("done_drift_default", True),
                label=meta.get("label", ""), custom=path)
    REGISTRY[name] = spec
    _CUSTOM_MODULES[name] = mod
    return spec


def load_custom(root: Path, integrations: Dict[str, dict]) -> List[str]:
    """Register every custom integration the project's .todo.json names. Returns
    the problems found (one per broken entry); a broken one is left out, the rest load."""
    problems = []
    for name, cfg in integrations.items():
        if isinstance(cfg, dict) and cfg.get("custom"):
            try:
                load_custom_module(name, root, cfg["custom"])
            except Exception as e:
                problems.append(str(e))
    return problems


def read_env(path: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not path.is_file():
        return out
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def mode_for(spec: Spec, cfg: dict) -> str:
    """The mode this project runs the integration in: agent through the session's
    connector when the spec allows it and no credential file is configured."""
    if spec.connector and not cfg.get("credentials"):
        return "agent"
    return spec.mode


def credentials(spec: Spec, root: Path, cfg: dict) -> Optional[Dict[str, str]]:
    """The credentials for this project, or None if any key is missing."""
    if not spec.credential_keys:
        return {}
    paths = cfg.get("credentials") or []
    env: Dict[str, str] = {}
    for p in [paths] if isinstance(paths, str) else paths:
        env.update(read_env(root / p))  # later files win (e.g. shared client file, then the account's token)
    if all(env.get(k) for k in spec.credential_keys):
        return env
    return None


def status(spec: Spec, root: Path, cfg: dict) -> dict:
    mode = mode_for(spec, cfg)
    if mode == "agent":
        creds = "connector"
    elif not spec.credential_keys:
        creds = "n/a"
    else:
        creds = "ok" if credentials(spec, root, cfg) is not None else "missing"
    return {
        "name": spec.name, "label": spec.title, "kind": spec.kind, "mode": mode,
        "description": spec.description, "implemented": spec.implemented,
        "enabled": bool(cfg.get("enabled")), "credentials": creds,
        "credential_keys": spec.credential_keys, "settings": spec.settings,
        "custom": spec.custom or None, "type": spec.type or None,
    }


def resolve(name: str) -> str:
    """An integration's id from its id or its label, ignoring case."""
    low = name.strip().lower()
    return next((s.name for s in REGISTRY.values() if low in (s.name, s.title.lower())), name)


def source_label(source: Optional[str]) -> str:
    """What the list's From column shows for a `<integration>:<id>` source."""
    if not source:
        return ""
    name = source.split(":", 1)[0]
    return REGISTRY[name].title if name in REGISTRY else name


def adapter(name: str):
    if name in _CUSTOM_MODULES:
        return _CUSTOM_MODULES[name]
    spec = REGISTRY.get(name)
    if spec is not None and spec.type:
        name = spec.type
    return importlib.import_module(f"{__name__}.{name.replace('-', '_')}")


def add_accounts(rows: List[dict], root: Path, cfgs: Dict[str, dict]) -> None:
    """Fill each row's "account": the account an enabled integration is logged in to.
    Asks the source (one read-only call each, in parallel), so it also shows credentials
    that are present but no longer work."""
    def look_up(row: dict) -> None:
        row["account"] = ""
        if not row["enabled"]:
            return
        if row["mode"] == "agent":
            # the skill fills in "(session connector)"
            row["account"] = "(session connector)"
            if row["name"] == "phone-form":
                form = adapter(row["name"])
                row["account"] = form.describe(cfgs[row["name"]], form.session_account())
            return
        if row["credentials"] != "ok":
            return
        name = row["name"]
        creds = credentials(REGISTRY[name], root, cfgs[name])
        try:
            row["account"] = adapter(name).account(creds)
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403):
                row["credentials"] = "rejected"
            else:
                row["account"] = f"couldn't check (HTTP {e.code})"
        except Exception as e:  # offline, timeout, unexpected reply
            row["account"] = f"couldn't check ({type(e).__name__})"

    if rows:
        with ThreadPoolExecutor(max_workers=len(rows)) as pool:
            list(pool.map(look_up, rows))


def _tag_prefix(line: str) -> Optional[str]:
    """'[Trello · Board · List]' -> '[Trello · ': the part that names the integration."""
    if line.startswith("[") and line.endswith("]") and " · " in line:
        return line.split(" · ", 1)[0] + " · "
    return None


def _refresh(local: Item, ext: dict) -> bool:
    """Mirror an open item's title, due date and source tag line (the first detail, e.g.
    '[Trello · Board · List]') from the source. Returns whether anything changed."""
    changed = False
    title = (ext.get("title") or "").strip()
    if title and title != local.title:
        local.title, changed = title, True
    if ext.get("due") != local.due:
        local.due, changed = ext.get("due"), True
    tag = (ext.get("details") or [None])[0]
    prefix = _tag_prefix(tag) if tag else None
    if prefix:
        i = next((n for n, d in enumerate(local.details) if d.startswith(prefix) and _tag_prefix(d)), None)
        if i is not None and local.details[i] != tag:
            local.details[i], changed = tag, True
    return changed


def merge(todo: TodoList, name: str, kind: str, external: List[dict], today: str,
          cfg: Optional[dict] = None) -> dict:
    """Merge external items into the list. Returns what changed.
    cfg["report_done_drift"] (default true) — report items done here but still open in the source."""
    report_done_drift = (cfg or {}).get("report_done_drift", True)
    added, updated, closed, drift = [], [], [], []
    for ext in external:
        src = f"{name}:{ext['id']}"
        local = todo.find_source(src)
        if local is None:
            if ext.get("done"):
                continue
            details = list(ext.get("details") or [])
            if ext.get("url"):
                details.append(ext["url"])
            it = Item(id=todo.next_id(), title=ext["title"].strip(), due=ext.get("due"),
                      priority=ext.get("priority"), source=src, details=details)
            todo.items.append(it)
            added.append(it.id)
            continue
        if kind != "mirror":
            continue
        if ext.get("done") and not local.done:
            local.status, local.completed, local.pinned = "done", today, False
            closed.append(local.id)
        elif not ext.get("done") and local.done:
            if report_done_drift:
                drift.append({"id": local.id, "why": "done here, still open in source"})
        elif not local.done and _refresh(local, ext):
            updated.append(local.id)
    seen = {f"{name}:{e['id']}" for e in external}
    if kind == "mirror":
        for it in todo.items:
            if it.source and it.source.startswith(name + ":") and it.source not in seen and not it.done:
                drift.append({"id": it.id, "why": "not in source any more (archived or moved out of the synced lists)"})
    return {"integration": name, "added": added, "updated": updated, "closed": closed, "drift": drift}
