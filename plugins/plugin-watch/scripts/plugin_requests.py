#!/usr/bin/env python3
"""plugin-watch requests — ask for a plugin change from one project, build it from another.

A project that *uses* plugins files requests into its own folder (`/plugin-watch:request`); the
project where the plugins are *developed* lists them from every source it watches
(`/plugin-watch:requests`) and marks them done with the version that shipped the change.

  plugin_requests.py new --plugin P --title T [--installed V] [--problem X] [--expected X] [--repro X]
                  [--public X]            write a request file into this project's requests_dir
  plugin_requests.py list [--all] [--json]       open requests from this project and every request source
  plugin_requests.py show ID                     one request, in full
  plugin_requests.py done ID --version V [--status S]
                                          close a request (writes back to its source)
  plugin_requests.py hook                        SessionStart: one line when requests are open (silent
                                          otherwise, and on any error)

Global: -C DIR runs as if started in DIR. Settings live in `.plugin-watch.json` at the project
root (searched upward):

    {"requests_dir": "plugin-requests",                       # where `new` writes (default)
     "request_sources": ["owner/repo:plugin-requests",        # GitHub, read and written via `gh api`
                         {"name": "assistant", "repo": "owner/repo", "path": "plugin-requests"},
                         "../other-project/plugin-requests"]}  # a local folder

Request ids are `<source>/<file stem>`, e.g. `assistant/2026-12-02-gmail-dedupe`.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional

CONFIG = ".plugin-watch.json"
DEFAULT_DIR = "plugin-requests"
FIELDS = ["Plugin", "Installed", "Status", "Opened", "Closed", "Done in"]
SECTIONS = ["Problem", "Expected", "Repro", "Public summary"]
OPEN = {"open", "in progress"}
STATUSES = ["open", "in progress", "done", "wontfix"]
EMPTY = "—"
GH_TIMEOUT = 10


def today() -> str:
    return os.environ.get("PLUGIN_WATCH_TODAY") or dt.date.today().isoformat()


def slugify(text: str, words: int = 6) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())[:words]) or "request"


# ---- the request file ----------------------------------------------------------------------

def render(title: str, fields: Dict[str, str], sections: Dict[str, str]) -> str:
    out = [f"# {title}", "",
           "<!-- A plugin request (plugin-watch). Keep the field table and headings; the Public "
           "summary is the only part that may reach a public repo, so it uses neutral values. -->",
           "", "| Field | Value |", "|---|---|"]
    out += [f"| {f} | {fields.get(f) or EMPTY} |" for f in FIELDS]
    for s in SECTIONS:
        out += ["", f"## {s}", "", (sections.get(s) or "").strip() or EMPTY]
    return "\n".join(out) + "\n"


def parse(text: str) -> dict:
    lines = text.splitlines()
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else ""
    fields: Dict[str, str] = {}
    sections: Dict[str, str] = {}
    current, buf = None, []
    for line in lines[1:]:
        if line.startswith("## "):
            if current:
                sections[current] = "\n".join(buf).strip()
            current, buf = line[3:].strip(), []
        elif current is None:
            m = re.match(r"^\|\s*(.+?)\s*\|\s*(.*?)\s*\|\s*$", line)
            if m and m.group(1) != "Field" and not set(m.group(1)) <= set("-: "):
                v = m.group(2)
                fields[m.group(1)] = "" if v == EMPTY else v
        else:
            buf.append(line)
    if current:
        sections[current] = "\n".join(buf).strip()
    return {"title": title, "fields": fields, "sections": sections}


def set_fields(text: str, values: Dict[str, str]) -> str:
    def sub(m):
        name = m.group(1)
        return f"| {name} | {values[name] or EMPTY} |" if name in values else m.group(0)
    return re.sub(r"^\|\s*(" + "|".join(map(re.escape, values)) + r")\s*\|.*\|\s*$", sub, text, flags=re.M)


# ---- sources ---------------------------------------------------------------------------------

def gh(args: List[str], stdin: Optional[str] = None) -> Optional[str]:
    try:
        r = subprocess.run(["gh", "api", *args], input=stdin, capture_output=True, text=True,
                           timeout=GH_TIMEOUT)
        return r.stdout if r.returncode == 0 else None
    except Exception:
        return None


class LocalSource:
    def __init__(self, name: str, folder: Path):
        self.name, self.folder = name, folder

    def files(self) -> Dict[str, str]:
        if not self.folder.is_dir():
            return {}
        return {p.stem: p.read_text() for p in sorted(self.folder.glob("*.md")) if p.name != "README.md"}

    def write(self, stem: str, text: str, message: str) -> None:
        (self.folder / f"{stem}.md").write_text(text)


class GitHubSource:
    def __init__(self, name: str, repo: str, path: str, api: Callable = gh):
        self.name, self.repo, self.path, self.api = name, repo, path.strip("/"), api

    def files(self) -> Dict[str, str]:
        listing = self.api([f"repos/{self.repo}/contents/{self.path}"])
        if listing is None:
            raise RuntimeError(f"can't read {self.repo}:{self.path} (gh api)")
        out = {}
        for entry in json.loads(listing or "[]"):
            n = entry.get("name", "")
            if entry.get("type") == "file" and n.endswith(".md") and n != "README.md":
                text = self.api([f"repos/{self.repo}/contents/{self.path}/{n}", "-H",
                                 "Accept: application/vnd.github.raw"])
                if text is not None:
                    out[n[:-3]] = text
        return out

    def write(self, stem: str, text: str, message: str) -> None:
        path = f"repos/{self.repo}/contents/{self.path}/{stem}.md"
        meta = self.api([path])
        if meta is None:
            raise RuntimeError(f"can't read {self.repo}:{self.path}/{stem}.md")
        body = json.dumps({"message": message, "sha": json.loads(meta)["sha"],
                           "content": base64.b64encode(text.encode()).decode()})
        if self.api(["-X", "PUT", path, "--input", "-"], stdin=body) is None:
            raise RuntimeError(f"couldn't write {self.repo}:{self.path}/{stem}.md")


class Project:
    def __init__(self, root: Path, api: Callable = gh):
        self.root = root
        p = root / CONFIG
        self.config = json.loads(p.read_text()) if p.is_file() else {}
        self.api = api

    @classmethod
    def find(cls, start: Optional[str] = None, api: Callable = gh) -> "Project":
        here = Path(start or os.getcwd()).resolve()
        for d in [here, *here.parents]:
            if (d / CONFIG).is_file():
                return cls(d, api)
        return cls(here, api)  # no settings: defaults, rooted where we are

    @property
    def requests_dir(self) -> Path:
        return self.root / self.config.get("requests_dir", DEFAULT_DIR)

    def sources(self) -> List:
        out = [LocalSource("here", self.requests_dir)]
        for s in self.config.get("request_sources", []):
            if isinstance(s, str):
                m = re.match(r"^([\w.-]+/[\w.-]+):(.+)$", s)
                if m and not s.startswith((".", "/", "~")):
                    s = {"repo": m.group(1), "path": m.group(2)}
                else:
                    folder = Path(os.path.expanduser(s))
                    s = {"dir": str(folder if folder.is_absolute() else self.root / folder)}
            if s.get("repo"):
                out.append(GitHubSource(s.get("name") or s["repo"].split("/")[-1].lower(),
                                        s["repo"], s.get("path", DEFAULT_DIR), self.api))
            elif s.get("dir"):
                d = Path(s["dir"])
                out.append(LocalSource(s.get("name") or d.parent.name.lower(), d))
        return out

    def requests(self) -> List[dict]:
        out = []
        self.errors: List[str] = []
        for src in self.sources():
            try:
                files = src.files()
            except RuntimeError as e:  # one unreachable source doesn't hide the others
                self.errors.append(str(e))
                continue
            for stem, text in files.items():
                r = parse(text)
                f = r["fields"]
                out.append({"id": f"{src.name}/{stem}", "source": src.name, "stem": stem,
                            "title": r["title"], "plugin": f.get("Plugin", ""),
                            "installed": f.get("Installed", ""),
                            "status": (f.get("Status") or "open").lower(),
                            "opened": f.get("Opened", ""), "done_in": f.get("Done in", ""),
                            "public_summary": r["sections"].get("Public summary", ""),
                            "text": text})
        out.sort(key=lambda r: (r["opened"], r["id"]))
        return out

    def get(self, rid: str) -> dict:
        for r in self.requests():
            if r["id"] == rid or r["stem"] == rid:
                return r
        raise KeyError(f"no request {rid!r}")

    def source(self, name: str):
        return next(s for s in self.sources() if s.name == name)


# ---- commands --------------------------------------------------------------------------------

def out(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def fail(msg: str) -> int:
    print(json.dumps({"error": msg}, ensure_ascii=False), file=sys.stderr)
    return 1


def cmd_new(proj: Project, a) -> int:
    folder = proj.requests_dir
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{today()}-{slugify(a.title)}"
    n = 2
    while (folder / f"{stem}.md").exists():
        stem = f"{today()}-{slugify(a.title)}-{n}"
        n += 1
    text = render(a.title, {"Plugin": a.plugin, "Installed": a.installed or "", "Status": "open",
                            "Opened": today()},
                  {"Problem": a.problem, "Expected": a.expected, "Repro": a.repro,
                   "Public summary": a.public})
    (folder / f"{stem}.md").write_text(text)
    out({"ok": True, "file": str(folder / f"{stem}.md"), "id": f"here/{stem}"})
    return 0


def table(rows: List[dict]) -> str:
    if not rows:
        return "No open plugin requests."
    lines = ["| # | Request | Plugin | Installed | Status | Opened |", "|---|---|---|---|---|---|"]
    for n, r in enumerate(rows, 1):
        lines.append(f"| {n} | `{r['id']}` {r['title']} | {r['plugin']} | {r['installed'] or EMPTY} | "
                     f"{r['status']}{' (' + r['done_in'] + ')' if r['done_in'] else ''} | {r['opened']} |")
    return "\n".join(lines)


def cmd_list(proj: Project, a) -> int:
    rows = [r for r in proj.requests() if a.all or r["status"] in OPEN]
    for e in proj.errors:
        print(f"warning: {e}", file=sys.stderr)
    if a.json:
        out([{k: v for k, v in r.items() if k != "text"} for r in rows])
    else:
        print(table(rows))
    return 0


def cmd_show(proj: Project, a) -> int:
    r = proj.get(a.id)
    print(r["text"], end="")
    return 0


def cmd_done(proj: Project, a) -> int:
    if a.status not in STATUSES:
        return fail(f"status must be one of: {', '.join(STATUSES)}")
    r = proj.get(a.id)
    closed = a.status in ("done", "wontfix")
    text = set_fields(r["text"], {"Status": a.status, "Done in": a.version or "",
                                  "Closed": today() if closed else ""})
    proj.source(r["source"]).write(r["stem"], text, f"plugin request {r['stem']}: {a.status}"
                                   + (f" in {a.version}" if a.version else ""))
    out({"ok": True, "id": r["id"], "status": a.status, "done_in": a.version or ""})
    return 0


def hook_output(proj: Project) -> Optional[dict]:
    if not proj.config.get("request_sources"):
        return None  # only the project that builds the plugins hears about requests
    rows = [r for r in proj.requests() if r["status"] in OPEN]
    if not rows:
        return None
    by_src: Dict[str, int] = {}
    for r in rows:
        by_src[r["source"]] = by_src.get(r["source"], 0) + 1
    where = ", ".join(f"{n} from {s}" for s, n in sorted(by_src.items()))
    titles = "; ".join(f"{r['plugin']}: {r['title']}" for r in rows[:5]) + ("; …" if len(rows) > 5 else "")
    msg = f"Open plugin requests ({where}): {titles}. /plugin-watch:requests to see them."
    return {"systemMessage": msg,
            "hookSpecificOutput": {"hookEventName": "SessionStart",
                                   "additionalContext": "plugin-watch: " + msg + " Mention it in one "
                                   "line in your first reply."}}


def cmd_hook(proj: Project, a) -> int:
    try:
        o = hook_output(proj)
    except Exception:
        return 0  # never block a session start
    if o:
        print(json.dumps(o, ensure_ascii=False))
    return 0


def main(argv: List[str], api: Callable = gh) -> int:
    p = argparse.ArgumentParser(prog="plugin_requests.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-C", metavar="DIR")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("new")
    s.add_argument("--plugin", required=True); s.add_argument("--title", required=True)
    for opt in ("installed", "problem", "expected", "repro", "public"):
        s.add_argument(f"--{opt}", default="")
    s = sub.add_parser("list"); s.add_argument("--all", action="store_true"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("show"); s.add_argument("id")
    s = sub.add_parser("done"); s.add_argument("id"); s.add_argument("--version", default="")
    s.add_argument("--status", default="done")
    sub.add_parser("hook")
    a = p.parse_args(argv)
    start = a.C
    if a.cmd == "hook" and not start:
        try:  # the hook gets the session's cwd on stdin
            start = json.loads(sys.stdin.read() or "{}").get("cwd")
        except Exception:
            start = None
    proj = Project.find(start, api)
    try:
        return {"new": cmd_new, "list": cmd_list, "show": cmd_show, "done": cmd_done,
                "hook": cmd_hook}[a.cmd](proj, a)
    except (KeyError, RuntimeError) as e:
        return fail(str(e).strip("'\""))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
