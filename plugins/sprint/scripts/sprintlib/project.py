"""Per-project settings (.sprint.json), sprint folders and item files.

.sprint.json lives at the project root:

    {
      "connector": "jira",
      "settings": {"site": "acme.atlassian.net", "project": "PROJ", "board": "12"},
      "dir": "sprints",                                  # sprint folders, relative to the root
      "repos": "~/Coding",                               # where work repos are cloned
      "worktree": "~/Coding/worktrees/{repo}-{id}",      # worktree path per item
      "branch": "{id}/{slug}",                           # default branch name (repo docs win)
      "pull_requests": {"stack": true, "max_lines": 400, "max_files": 15},
                                                         # one stacked PR per phase, size limits
      "statuses": {"in_progress": "In Progress"},         # the tool's name for "work started"
      "review": {"level": "high", "rules": ["policies/pr-policy.md"]},
                                                         # /code-review level; company rule files
      "environments": {"api": {"setup": ["make up {id}"], "teardown": ["make down {id}"]}}
                                                         # per-repo local environment commands;
                                                         # {id} {repo} {worktree} {branch} {base}
    }

Layout under "dir":

    <dir>/<sprint start YYYY-MM-DD>/sprint.json   name, dates, order, open questions
    <dir>/<sprint start>/STATUS.md                generated: the resume point
    <dir>/<sprint start>/<ID>.md                  one file per item (item.py)
    <dir>/INDEX.md                                generated: every item ever, newest first
    <dir>/sessions.json                           which Claude Code session works on which item
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import connectors
from .item import Item, parse, render

CONFIG_NAME = ".sprint.json"
SPRINT_META = "sprint.json"
STATUS_NAME = "STATUS.md"
INDEX_NAME = "INDEX.md"
SESSIONS_NAME = "sessions.json"
MAX_SESSIONS = 100
_DATE_DIR = re.compile(r"^\d{4}-\d{2}-\d{2}$")

DEFAULTS = {
    "dir": "sprints",
    "repos": "~/Coding",
    "worktree": "~/Coding/worktrees/{repo}-{id}",
    "branch": "{id}/{slug}",
}


PR_DEFAULTS = {"stack": True, "max_lines": 400, "max_files": 15}
REVIEW_DEFAULTS = {"level": "high", "rules": []}
REVIEW_LEVELS = ("low", "medium", "high", "xhigh", "max", "ultra")
POINTS_DEFAULTS = {"enabled": False, "estimate_field": "", "actual_field": "", "overwrite_estimate": False,
                   "scale": [], "meanings": {}, "split_from": None, "guidance": ""}


class NoProject(RuntimeError):
    pass


class NoSprint(RuntimeError):
    pass


def now() -> dt.datetime:
    override = os.environ.get("SPRINT_NOW")
    return dt.datetime.fromisoformat(override) if override else dt.datetime.now()


def stamp() -> str:
    return now().strftime("%Y-%m-%d %H:%M")


def find_root(start: Optional[str] = None) -> Path:
    p = Path(start or os.getcwd()).resolve()
    for d in [p] + list(p.parents):
        if (d / CONFIG_NAME).is_file():
            return d
    raise NoProject(f"no {CONFIG_NAME} found from {p} upward — run /sprint:connect to set this project up")


def slugify(text: str, words: int = 5) -> str:
    parts = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(parts[:words]) or "work"


class Project:
    def __init__(self, root: Path):
        self.root = root
        self.config_path = root / CONFIG_NAME
        self.config = json.loads(self.config_path.read_text())
        for k, v in DEFAULTS.items():
            self.config.setdefault(k, v)
        self.config.setdefault("settings", {})

    @classmethod
    def load(cls, start: Optional[str] = None) -> "Project":
        return cls(find_root(start))

    @classmethod
    def init(cls, root: Path, connector: str, settings: dict, **opts) -> "Project":
        conn = connectors.get(connector)
        missing = [k for k in conn.required if not settings.get(k)]
        if missing:
            raise ValueError(f"{conn.label} needs: {', '.join(missing)}")
        path = root / CONFIG_NAME
        old = json.loads(path.read_text()) if path.exists() else {}
        cfg = {"connector": connector, "settings": settings}
        for k in DEFAULTS:  # re-running keeps the folder and templates unless given again
            cfg[k] = opts.get(k) or old.get(k) or DEFAULTS[k]
        old.update(cfg)
        cfg = old
        path.write_text(json.dumps(cfg, indent=2) + "\n")
        proj = cls(root)
        proj.sprints_dir.mkdir(parents=True, exist_ok=True)
        return proj

    @property
    def pull_requests(self) -> dict:
        cfg = dict(PR_DEFAULTS)
        cfg.update(self.config.get("pull_requests") or {})
        return cfg

    @property
    def review(self) -> dict:
        cfg = {"level": REVIEW_DEFAULTS["level"], "rules": []}
        cfg.update(self.config.get("review") or {})
        return cfg

    @property
    def points(self) -> dict:
        """The project's story-points strategy; off unless a `points` section turns it on."""
        raw = self.config.get("points") or {}
        cfg = {**POINTS_DEFAULTS, "meanings": {}, "scale": []}
        cfg.update(raw)
        cfg["enabled"] = bool(raw) and bool(raw.get("enabled", True))
        return cfg

    @property
    def priorities(self) -> dict:
        """Priority names highest first (the tool's, unless the project names its own) and where an
        item without one sorts (`unset_as`: one of the names; empty → after all of them)."""
        raw = self.config.get("priorities") or {}
        return {"order": list(raw.get("order") or self.connector.priorities),
                "unset_as": raw.get("unset_as", "")}

    def save_config(self) -> None:
        self.config_path.write_text(json.dumps(self.config, indent=2) + "\n")

    # --- connector -------------------------------------------------------------------------

    @property
    def connector(self) -> connectors.Connector:
        return connectors.get(self.config["connector"])

    def url(self, item_id: str) -> Optional[str]:
        return self.connector.url(self.config["settings"], item_id)

    # --- sprints ---------------------------------------------------------------------------

    @property
    def sprints_dir(self) -> Path:
        return self.root / self.config["dir"]

    def sprint_dirs(self) -> List[Path]:
        if not self.sprints_dir.is_dir():
            return []
        return sorted(d for d in self.sprints_dir.iterdir()
                      if d.is_dir() and _DATE_DIR.match(d.name))

    def current_sprint(self) -> Path:
        dirs = self.sprint_dirs()
        if not dirs:
            raise NoSprint(f"no sprint folder under {self.sprints_dir} — start one with sprint-new")
        return dirs[-1]

    def meta(self, sprint: Path) -> dict:
        p = sprint / SPRINT_META
        m = json.loads(p.read_text()) if p.exists() else {}
        m.setdefault("name", sprint.name)
        m.setdefault("start", sprint.name)
        m.setdefault("end", "")
        m.setdefault("order", [])
        m.setdefault("questions", [])
        return m

    def save_meta(self, sprint: Path, meta: dict) -> None:
        (sprint / SPRINT_META).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    def new_sprint(self, name: str, start: str, end: str, goal: str = "") -> Path:
        dt.date.fromisoformat(start)
        if end:
            dt.date.fromisoformat(end)
        d = self.sprints_dir / start
        if (d / SPRINT_META).exists():
            raise ValueError(f"sprint {start} already exists")
        d.mkdir(parents=True, exist_ok=True)
        self.save_meta(d, {"name": name, "start": start, "end": end, "goal": goal,
                           "order": [], "questions": []})
        return d

    # --- items -----------------------------------------------------------------------------

    def item_paths(self, sprint: Path) -> List[Path]:
        return sorted(p for p in sprint.glob("*.md") if p.name != STATUS_NAME
                      and p.name != "README.md")

    def find(self, item_id: str) -> Tuple[Path, Path]:
        """(sprint folder, item file) for an id, newest sprint first."""
        for d in reversed(self.sprint_dirs()):
            p = d / f"{item_id}.md"
            if p.exists():
                return d, p
        raise KeyError(f"no file for {item_id} in any sprint — start it with /sprint:start {item_id}")

    def load_item(self, item_id: str) -> Item:
        return parse(self.find(item_id)[1].read_text())

    def save_item(self, item: Item, sprint: Optional[Path] = None) -> Path:
        if sprint is None:
            try:
                sprint = self.find(item.id)[0]
            except KeyError:
                sprint = self.current_sprint()
        path = sprint / f"{item.id}.md"
        item.fields["Updated"] = stamp()
        path.write_text(render(item))
        return path

    def items(self, sprint: Path) -> List[Item]:
        out = []
        for p in self.item_paths(sprint):
            try:
                out.append(parse(p.read_text()))
            except ValueError:
                continue
        meta = self.meta(sprint)
        rank: Dict[str, int] = {i: n for n, i in enumerate(meta["order"])}
        out.sort(key=lambda it: (rank.get(it.id, len(rank)), it.id))
        return out

    def all_items(self) -> List[Tuple[Path, Item]]:
        return [(d, it) for d in self.sprint_dirs() for it in self.items(d)]

    def find_item(self, item_id: str) -> Optional[Item]:
        try:
            return self.load_item(item_id)
        except (KeyError, ValueError):
            return None

    # --- sessions ------------------------------------------------------------------------

    @property
    def sessions_path(self) -> Path:
        return self.sprints_dir / SESSIONS_NAME

    def bindings(self) -> Dict[str, dict]:
        try:
            data = json.loads(self.sessions_path.read_text())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def bind(self, session: str, item_id: str) -> None:
        data = self.bindings()
        data.pop(session, None)
        data[session] = {"id": item_id, "at": stamp()}
        keep = list(data.items())[-MAX_SESSIONS:]  # newest last; old sessions fall off
        self.sprints_dir.mkdir(parents=True, exist_ok=True)
        self.sessions_path.write_text(json.dumps(dict(keep), indent=2) + "\n")

    def bound(self, session: Optional[str] = None, cwd: Optional[str] = None) -> Optional[str]:
        """The item a session works on: its binding, else the item whose worktree holds `cwd`."""
        if session:
            hit = self.bindings().get(session)
            if hit and hit.get("id"):
                return hit["id"]
        if cwd:
            from . import repos  # noqa: PLC0415 — repos imports item, not project
            here = Path(cwd).resolve()
            for _, it in self.all_items():
                for r in repos.parse(it):
                    if r.worktree:
                        w = r.path().resolve()
                        if here == w or w in here.parents:
                            return it.id
        return None

    def env_commands(self, repo: str, kind: str, values: dict) -> List[str]:
        """The project's setup or teardown commands for one repo, placeholders filled."""
        env = (self.config.get("environments") or {}).get(repo) or {}
        cmds = env.get(kind) or []
        if isinstance(cmds, str):
            cmds = [cmds]
        out = []
        for c in cmds:
            try:
                out.append(c.format(**values))
            except (KeyError, IndexError) as e:
                raise ValueError(f"{repo} {kind} command {c!r}: unknown placeholder {e}") from None
        return out

    def worktree_plan(self, item: Item, repo: str, slug: str = "") -> dict:
        slug = slug or slugify(item.title)
        fmt = {"id": item.id, "repo": repo, "slug": slug}
        return {
            "repo_path": str(Path(os.path.expanduser(self.config["repos"])) / repo),
            "worktree": os.path.expanduser(self.config["worktree"].format(**fmt)),
            "branch": self.config["branch"].format(**fmt),
        }
