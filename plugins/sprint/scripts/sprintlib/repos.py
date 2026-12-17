"""The `## Repos` section of an item: one row per work repo, written only by sprint.py.

    | Repo | Worktree | Branch | Base |
    |---|---|---|---|
    | api | ~/Coding/worktrees/api-PROJ-1 | PROJ-1/login-timeout | main |
    | web | ~/Coding/worktrees/web-PROJ-1 | PROJ-1/login-timeout | develop |

Files from before 0.5.0 have a single Repo / Worktree / Branch in the field table; they read as one
row (base unknown).
"""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional

from .item import Item

HEAD = ["| Repo | Worktree | Branch | Base |", "|---|---|---|---|"]
_ROW = re.compile(r"^\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")


@dataclass
class Repo:
    repo: str
    worktree: str = ""
    branch: str = ""
    base: str = ""

    def path(self) -> Optional[Path]:
        return Path(os.path.expanduser(self.worktree)) if self.worktree else None

    def exists(self) -> bool:
        p = self.path()
        return bool(p and p.exists())

    def to_dict(self) -> dict:
        return {**asdict(self), "exists": self.exists()}


def parse(item: Item) -> List[Repo]:
    rows = []
    for line in item.sections.get("Repos", "").splitlines():
        m = _ROW.match(line)
        if not m or m.group(1) in ("Repo", "") or set(m.group(1)) <= set("-: "):
            continue
        vals = [("" if v == "—" else v) for v in m.groups()]
        rows.append(Repo(*vals))
    if not rows and (item.get("Repo") or item.get("Worktree")):
        rows.append(Repo(item.get("Repo") or "—", item.get("Worktree"), item.get("Branch"), ""))
    return rows


def render(rows: List[Repo]) -> str:
    if not rows:
        return ""
    out = list(HEAD)
    for r in rows:
        out.append(f"| {r.repo} | {r.worktree or '—'} | {r.branch or '—'} | {r.base or '—'} |")
    return "\n".join(out)


def save(item: Item, rows: List[Repo]) -> None:
    item.sections["Repos"] = render(rows)
    first = rows[0] if rows else Repo("")
    # the single fields stay filled for older readers: the first repo
    item.set("Repo", first.repo)
    item.set("Worktree", first.worktree)
    item.set("Branch", first.branch)


def upsert(rows: List[Repo], new: Repo) -> List[Repo]:
    out = [r for r in rows if r.repo != new.repo]
    idx = next((i for i, r in enumerate(rows) if r.repo == new.repo), len(out))
    out.insert(idx, new)
    return out


def git(path: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)


def head(r: Repo) -> str:
    """The worktree's HEAD sha, or '' without a worktree."""
    p = r.path()
    if not p or not p.exists():
        return ""
    c = git(p, "rev-parse", "HEAD")
    return c.stdout.strip() if c.returncode == 0 else ""


def freshness(r: Repo, against: str = "", fetch: bool = True) -> dict:
    """How far the worktree is behind its base (origin/<base>) or a given ref."""
    res = {"repo": r.repo, "worktree": r.worktree, "against": "", "behind": None, "ahead": None,
           "error": ""}
    p = r.path()
    if not p or not p.exists():
        res["error"] = "no worktree"
        return res
    ref = against or (f"origin/{r.base}" if r.base else "")
    if not ref:
        res["error"] = "no base recorded: pass --against"
        return res
    res["against"] = ref
    if fetch:
        remote_ref = ref.split("/", 1)[1] if ref.startswith("origin/") else ""
        if remote_ref:
            f = git(p, "fetch", "--quiet", "origin", remote_ref)
            if f.returncode:
                res["error"] = f"fetch failed: {f.stderr.strip()}"
                return res
    c = git(p, "rev-list", "--left-right", "--count", f"HEAD...{ref}")
    if c.returncode:
        res["error"] = c.stderr.strip() or "rev-list failed"
        return res
    ahead, behind = (int(x) for x in c.stdout.split())
    res.update(behind=behind, ahead=ahead)
    return res
