#!/usr/bin/env python3
"""meeting-notes — one Markdown file per meeting, imported from the session's connectors.

The agent finds the notes (Gmail, Google Drive, Slack…, see references/sources/); this CLI does
everything deterministic: settings, per-source state, dedupe, merging two sources of one meeting,
the note files and INDEX.md.

  config                      settings as JSON (writes .meeting-notes.json with defaults if missing)
  state SOURCE [KEY VALUE]    read / write a source's state (e.g. last_checked)
  since SOURCE                the date to search from: last_checked, else today minus lookback_days
  seen ID                     whether a source id (gmail:<thread>, drive:<file>, slack:<ts>) is imported
  add FILE.json               import one meeting's notes (created / merged / skipped); FILE may be '-'
  index                       rewrite INDEX.md from the note files

Global: -C DIR runs as if started in DIR. Output is JSON. Every `add` rewrites INDEX.md.

add input:
  {"title": "Weekly sync", "date": "2026-12-02", "time": "10:00",          # time optional
   "attendees": ["Sam", "Alex"], "source": "drive:1AbC", "url": "https://…",
   "summary": "…", "decisions": ["…"], "action_items": ["Sam: send the draft"],
   "transcript": "https://… or text", "notes": "anything else worth keeping"}
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CONFIG = ".meeting-notes.json"
STATE = ".meeting-notes-state.json"
DEFAULTS = {
    "dir": "meeting-notes",          # where the note files and INDEX.md live
    "lookback_days": 7,              # first run of a source: how far back to look
    "sources": {"gmail": True, "drive": True, "slack": True},
    "ignore": [],                    # titles containing any of these (case-insensitive) are skipped
    "meetings_dir": "",              # optional: link each note to <meetings_dir>/<date>-<slug>.md
    "todo": False,                   # optional: offer the person's action items to the todo plugin
}
SECTIONS = ["Summary", "Decisions", "Action items", "Transcript", "Notes"]
LIST_SECTIONS = {"Decisions", "Action items"}
EMPTY = "—"
STOP = {"the", "a", "an", "and", "of", "with", "for", "to", "on", "in", "meeting", "notes", "call",
        "by", "gemini", "recap"}


def today() -> dt.date:
    v = os.environ.get("MEETING_NOTES_TODAY")
    return dt.date.fromisoformat(v) if v else dt.date.today()


def slugify(text: str, words: int = 8) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())[:words]) or "meeting"


def words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}


def similar(a: str, b: str) -> bool:
    """Two titles name the same meeting: same slug, or most significant words shared."""
    if slugify(a) == slugify(b):
        return True
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return False
    return len(wa & wb) / min(len(wa), len(wb)) >= 0.6


# ---- the note file -----------------------------------------------------------------------------
# Front matter is YAML whose values are JSON (valid YAML), so it parses without a YAML library.

META = ["title", "date", "time", "attendees", "sources", "meeting"]


def render(meta: dict, sections: Dict[str, str]) -> str:
    out = ["---"]
    for k in META:
        if meta.get(k) not in (None, "", []):
            out.append(f"{k}: {json.dumps(meta[k], ensure_ascii=False)}")
    out += ["---", "", f"# {meta['title']} — {meta['date']}"]
    for s in SECTIONS:
        out += ["", f"## {s}", "", (sections.get(s) or "").strip() or EMPTY]
    return "\n".join(out) + "\n"


def parse(text: str) -> Tuple[dict, Dict[str, str]]:
    lines = text.splitlines()
    meta: dict = {}
    i = 0
    if lines and lines[0] == "---":
        i = 1
        while i < len(lines) and lines[i] != "---":
            k, _, v = lines[i].partition(": ")
            try:
                meta[k] = json.loads(v)
            except ValueError:
                meta[k] = v
            i += 1
        i += 1
    sections: Dict[str, str] = {}
    current, buf = None, []
    for line in lines[i:]:
        if line.startswith("## "):
            if current:
                sections[current] = "\n".join(buf).strip()
            current, buf = line[3:].strip(), []
        elif current:
            buf.append(line)
    if current:
        sections[current] = "\n".join(buf).strip()
    return meta, {k: ("" if v == EMPTY else v) for k, v in sections.items()}


def bullets(items: List[str], box: bool = False) -> str:
    pre = "- [ ] " if box else "- "
    return "\n".join(pre + " ".join(str(x).split()) for x in items if str(x).strip())


def bullet_texts(section: str) -> List[str]:
    return [re.sub(r"^- (\[[ x]\] )?", "", l).strip() for l in section.splitlines() if l.startswith("- ")]


# ---- the project -------------------------------------------------------------------------------

class Project:
    def __init__(self, root: Path):
        self.root = root
        p = root / CONFIG
        saved = json.loads(p.read_text()) if p.is_file() else {}
        self.config = {**DEFAULTS, **saved, "sources": {**DEFAULTS["sources"], **saved.get("sources", {})}}
        self.created = not p.is_file()

    @classmethod
    def find(cls, start: Optional[str] = None) -> "Project":
        here = Path(start or os.getcwd()).resolve()
        for d in [here, *here.parents]:
            if (d / CONFIG).is_file():
                return cls(d)
        return cls(here)

    def save_config(self) -> None:
        (self.root / CONFIG).write_text(json.dumps(self.config, indent=2) + "\n")

    @property
    def folder(self) -> Path:
        return self.root / self.config["dir"]

    def state(self) -> dict:
        p = self.root / STATE
        return json.loads(p.read_text()) if p.is_file() else {}

    def save_state(self, st: dict) -> None:
        (self.root / STATE).write_text(json.dumps(st, indent=2, sort_keys=True) + "\n")

    def notes(self) -> List[Tuple[Path, dict, Dict[str, str]]]:
        if not self.folder.is_dir():
            return []
        out = []
        for p in sorted(self.folder.glob("*.md")):
            if p.name == "INDEX.md":
                continue
            meta, sections = parse(p.read_text())
            if meta.get("title") and meta.get("date"):
                out.append((p, meta, sections))
        return out

    def find_source(self, sid: str) -> Optional[Path]:
        for p, meta, _ in self.notes():
            if any(s.get("id") == sid for s in meta.get("sources", [])):
                return p
        return None

    def same_meeting(self, title: str, date: str, time: str) -> Optional[Tuple[Path, dict, Dict[str, str]]]:
        for p, meta, sections in self.notes():
            if meta["date"] != date or not similar(meta["title"], title):
                continue
            if time and meta.get("time") and meta["time"] != time:
                continue  # same title, same day, different time: two meetings
            return p, meta, sections
        return None

    def meeting_file(self, title: str, date: str) -> str:
        d = self.config.get("meetings_dir")
        if not d or not (self.root / d).is_dir():
            return ""
        for p in sorted((self.root / d).glob(f"{date}-*.md")):
            if similar(p.stem[len(date) + 1:].replace("-", " "), title):
                return os.path.relpath(p, self.folder)
        return ""


# ---- commands ----------------------------------------------------------------------------------

def out(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def fail(msg: str) -> int:
    print(json.dumps({"error": msg}, ensure_ascii=False), file=sys.stderr)
    return 1


def write_index(proj: Project) -> Path:
    rows = sorted(proj.notes(), key=lambda n: (n[1]["date"], n[1].get("time") or ""), reverse=True)
    lines = ["# Meeting notes", "",
             "<!-- Generated by the meeting-notes plugin from the note files. Do not edit by hand. -->",
             "", "| Date | Meeting | Attendees | Summary |", "|---|---|---|---|"]
    for p, meta, sections in rows:
        summary = " ".join((sections.get("Summary") or "").split())
        first = re.split(r"(?<=[.!?])\s", summary, 1)[0] if summary else ""
        if len(first) > 120:
            first = first[:119].rstrip() + "…"
        cell = lambda t: (t or EMPTY).replace("|", "\\|")  # noqa: E731
        lines.append(f"| {meta['date']}{' ' + meta['time'] if meta.get('time') else ''} | "
                     f"[{cell(meta['title'])}]({p.name}) | {cell(', '.join(meta.get('attendees') or []))} | "
                     f"{cell(first)} |")
    if not rows:
        lines.append("| — | No meeting notes yet | | |")
    proj.folder.mkdir(parents=True, exist_ok=True)
    path = proj.folder / "INDEX.md"
    path.write_text("\n".join(lines) + "\n")
    return path


def cmd_config(proj: Project, a) -> int:
    if proj.created:
        proj.save_config()
    out({**proj.config, "root": str(proj.root), "created": proj.created})
    return 0


def cmd_state(proj: Project, a) -> int:
    st = proj.state()
    if a.key is not None:
        if a.value is None:
            return fail("state SOURCE KEY VALUE")
        val = int(a.value) if a.value.isdigit() else a.value
        st.setdefault(a.source, {})[a.key] = val
        proj.save_state(st)
    out(st.get(a.source, {}))
    return 0


def cmd_since(proj: Project, a) -> int:
    last = proj.state().get(a.source, {}).get("last_checked")
    if last:
        out({"since": last, "first_run": False})
    else:
        out({"since": (today() - dt.timedelta(days=int(proj.config["lookback_days"]))).isoformat(),
             "first_run": True})
    return 0


def cmd_seen(proj: Project, a) -> int:
    p = proj.find_source(a.id)
    out({"seen": p is not None, "file": str(p) if p else None})
    return 0


def cmd_add(proj: Project, a) -> int:
    raw = sys.stdin.read() if a.file == "-" else Path(a.file).read_text()
    n = json.loads(raw)
    for k in ("title", "date", "source"):
        if not n.get(k):
            return fail(f"missing {k!r}")
    try:
        dt.date.fromisoformat(n["date"])
    except ValueError:
        return fail(f"date must be YYYY-MM-DD, got {n['date']!r}")
    if not proj.config["sources"].get(n["source"].split(":", 1)[0], True):
        return fail(f"source {n['source'].split(':', 1)[0]!r} is off in {CONFIG}")
    title_l = n["title"].lower()
    hit = next((i for i in proj.config.get("ignore", []) if i and i.lower() in title_l), None)
    if hit:
        out({"action": "skipped", "why": f"ignored ({hit!r})"})
        return 0
    seen = proj.find_source(n["source"])
    if seen:
        out({"action": "skipped", "why": "already imported", "file": str(seen)})
        return 0

    source = {"id": n["source"], "url": n.get("url") or ""}
    new_sections = {
        "Summary": n.get("summary") or "",
        "Decisions": bullets(n.get("decisions") or []),
        "Action items": bullets(n.get("action_items") or [], box=True),
        "Transcript": n.get("transcript") or "",
        "Notes": n.get("notes") or "",
    }
    match = proj.same_meeting(n["title"], n["date"], n.get("time") or "")
    if match:
        path, meta, sections = match
        meta["sources"] = meta.get("sources", []) + [source]
        meta["attendees"] = meta.get("attendees") or []
        meta["attendees"] += [x for x in n.get("attendees") or [] if x not in meta["attendees"]]
        if not meta.get("time") and n.get("time"):
            meta["time"] = n["time"]
        for s in SECTIONS:
            if s in LIST_SECTIONS:
                have = bullet_texts(sections.get(s, ""))
                add = [x for x in bullet_texts(new_sections[s]) if x not in have]
                if add:
                    extra = bullets(add, box=(s == "Action items"))
                    sections[s] = (sections.get(s, "").rstrip() + "\n" + extra).strip()
            elif not sections.get(s) and new_sections[s]:
                sections[s] = new_sections[s]
        action = "merged"
    else:
        proj.folder.mkdir(parents=True, exist_ok=True)
        stem = f"{n['date']}-{slugify(n['title'])}"
        path, k = proj.folder / f"{stem}.md", 2
        while path.exists():
            path, k = proj.folder / f"{stem}-{k}.md", k + 1
        meta = {"title": " ".join(n["title"].split()), "date": n["date"], "time": n.get("time") or "",
                "attendees": n.get("attendees") or [], "sources": [source]}
        sections = new_sections
        action = "created"
    meeting = meta.get("meeting") or proj.meeting_file(meta["title"], meta["date"])
    if meeting:
        meta["meeting"] = meeting
    path.write_text(render(meta, sections))
    write_index(proj)
    out({"action": action, "file": str(path), "meeting": meeting or None,
         "action_items": bullet_texts(new_sections["Action items"])})
    return 0


def cmd_index(proj: Project, a) -> int:
    out({"ok": True, "index": str(write_index(proj)), "notes": len(proj.notes())})
    return 0


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser(prog="meeting_notes.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-C", metavar="DIR")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("config")
    s = sub.add_parser("state"); s.add_argument("source"); s.add_argument("key", nargs="?"); s.add_argument("value", nargs="?")
    s = sub.add_parser("since"); s.add_argument("source")
    s = sub.add_parser("seen"); s.add_argument("id")
    s = sub.add_parser("add"); s.add_argument("file")
    sub.add_parser("index")
    a = p.parse_args(argv)
    proj = Project.find(a.C)
    return {"config": cmd_config, "state": cmd_state, "since": cmd_since, "seen": cmd_seen,
            "add": cmd_add, "index": cmd_index}[a.cmd](proj, a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
