"""One work item (ticket, issue) as a Markdown file: a field table, then free sections.

    # PROJ-123 — Title

    <!-- Managed by the sprint plugin (format v1). ... -->

    | Field | Value |
    |---|---|
    | Link | https://... |
    ...

    ## Summary
    ## Requirements      numbered; mirrored in the tool
    ## Standards         PR policy, company policies, code standards (short rules + source)
    ## Plan
    ## Repos             one row per work repo (worktree, branch, base); written only by sprint.py
    ## Checklist         written only by sprint.py (checklist.py)
    ## Decisions
    ## Log
    - 2026-12-02 14:03 — what happened

The table is parsed and rewritten; the sections are kept as written, except that `log` and
`decide` append lines to the Log and Decisions sections and `check` rewrites the Checklist.
Files from before 0.3.0 have no Requirements, Standards or Checklist: they are added empty.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List

MARKER = ("<!-- Managed by the sprint plugin (format v1). Edit the sections freely; "
          "keep the field table and the section headings. -->")

FIELDS = [
    "Link", "Type", "Priority", "Points", "Final points", "Assignee", "Tool status", "Local status", "Attention", "Repo",
    "Worktree", "Branch",
    "PR", "Merged", "Where it stopped", "Next step", "Started", "Finished", "Updated",
]
SECTIONS = ["Summary", "Requirements", "Standards", "Plan", "Repos", "Checklist", "Decisions", "Log"]

LOCAL_STATUSES = ["Not started", "In progress", "Paused", "In review", "Blocked", "Done", "Dropped"]
ACTIVE = {"In progress", "Paused", "In review", "Blocked"}
CLOSED = {"Done", "Dropped"}

EMPTY = "—"


class FormatError(ValueError):
    pass


@dataclass
class Item:
    id: str
    title: str
    fields: Dict[str, str] = field(default_factory=dict)
    sections: Dict[str, str] = field(default_factory=dict)
    extra: List[str] = field(default_factory=list)  # unknown sections, kept verbatim

    def get(self, name: str) -> str:
        v = self.fields.get(name, "").strip()
        return "" if v == EMPTY else v.replace("\\|", "|")  # stored escaped for the table

    def set(self, name: str, value: str) -> None:
        if name not in FIELDS:
            raise FormatError(f"unknown field {name!r}; fields: {', '.join(FIELDS)}")
        if name == "Local status" and value and value not in LOCAL_STATUSES:
            raise FormatError(f"unknown local status {value!r}; one of: {', '.join(LOCAL_STATUSES)}")
        self.fields[name] = value.replace("|", "\\|").replace("\n", " ").strip()

    @property
    def status(self) -> str:
        return self.get("Local status") or "Not started"

    def append(self, section: str, line: str) -> None:
        body = self.sections.get(section, "").rstrip("\n")
        self.sections[section] = (body + "\n" if body else "") + line

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title,
                "fields": {k: self.get(k) for k in FIELDS},
                "sections": dict(self.sections)}


_HEADING = re.compile(r"^# (\S+) — (.*)$")


def parse(text: str) -> Item:
    lines = text.splitlines()
    if not lines or not _HEADING.match(lines[0]):
        raise FormatError("first line must be '# <ID> — <title>'")
    m = _HEADING.match(lines[0])
    item = Item(id=m.group(1), title=m.group(2).strip())
    i = 1
    current = None
    buf: List[str] = []

    def flush():
        if current is None:
            return
        body = "\n".join(buf).strip("\n")
        if current in SECTIONS:
            item.sections[current] = body
        else:
            item.extra.append(f"## {current}\n\n{body}".rstrip())

    for line in lines[i:]:
        if line.startswith("## "):
            flush()
            current = line[3:].strip()
            buf = []
        elif current is None:
            row = re.match(r"^\|\s*(.+?)\s*\|\s*(.*?)\s*\|\s*$", line)
            if row and row.group(1) not in ("Field",) and not set(row.group(1)) <= set("-: "):
                item.fields[row.group(1)] = row.group(2)
        else:
            buf.append(line)
    flush()
    for s in SECTIONS:
        item.sections.setdefault(s, "")
    return item


def render(item: Item) -> str:
    out = [f"# {item.id} — {item.title}", "", MARKER, "", "| Field | Value |", "|---|---|"]
    for f in FIELDS:
        out.append(f"| {f} | {item.fields.get(f) or EMPTY} |")
    for s in SECTIONS:
        out += ["", f"## {s}"]
        body = item.sections.get(s, "").strip("\n")
        if body:
            out += ["", body]
    for e in item.extra:
        out += ["", e]
    return "\n".join(out).rstrip("\n") + "\n"
