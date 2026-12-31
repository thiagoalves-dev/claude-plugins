"""The to-do list file: items, the markdown format (v1), parsing and rendering.

Format v1 — one file per project:

    # To-do

    <!-- Managed by the todo plugin (format v1). -->

    ## Open

    - [ ] #12 🔴 **Call Synchrony** 📅 2026-11-28 📌 `trello:5f3a1b`
      Details: any indented lines under the item.
      - [ ] #12.1 **A sub-item** 📅 2026-11-30

    ## Waiting

    - [ ] #5 🟢 **IRS letter** ⏳ CPA/EA — trigger: CPA found

    ## Done

    - [x] #3 **Mountain America** ✅ 2026-09-20

Item line: checkbox, `#id`, optional priority (🔴 high, 🟡 medium, 🟢 low), the
title in `**bold**`, then optional tokens in any order: `📅 date` (due),
`📌` (pinned), `🗓️ date` (booked: the work has a slot on that date, so `next`
passes over it until then), `⏳ text` (what it waits on), `✅ date` (completed),
`` `source:external-id` `` (where it came from).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

SECTIONS = ("Open", "Waiting", "Done")
STATUS_BY_SECTION = {"Open": "open", "Waiting": "waiting", "Done": "done"}
SECTION_BY_STATUS = {v: k for k, v in STATUS_BY_SECTION.items()}

PRIORITY_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}
EMOJI_PRIORITY = {v: k for k, v in PRIORITY_EMOJI.items()}
PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2, None: 3}

DEFAULT_PREAMBLE = [
    "# To-do",
    "",
    "<!-- Managed by the todo plugin (format v1). Edit freely, but keep the item line format. -->",
    "",
]

ITEM_RE = re.compile(
    r"^(?P<indent> *)- \[(?P<check>[ xX])\] #(?P<id>\d+(?:\.\d+)*)\s+"
    r"(?:(?P<prio>🔴|🟡|🟢)\s+)?\*\*(?P<title>.+)\*\*(?P<rest>.*)$"
)
DATE = r"\d{4}-\d{2}-\d{2}"
DUE_RE = re.compile(r"📅\s*(" + DATE + r")")
DONE_RE = re.compile(r"✅\s*(" + DATE + r")")
BOOKED_RE = re.compile(r"🗓\ufe0f?\s*(" + DATE + r")")
SOURCE_RE = re.compile(r"`([a-z][a-z0-9_-]*:[^`]+)`")
WAIT_RE = re.compile(r"⏳\s*(.+?)(?=\s+(?:📅|🗓|📌|✅|`)|$)")


class FormatError(ValueError):
    pass


@dataclass
class Item:
    id: str
    title: str
    status: str = "open"  # open | waiting | done
    priority: Optional[str] = None  # high | medium | low | None
    due: Optional[str] = None  # YYYY-MM-DD
    booked: Optional[str] = None  # YYYY-MM-DD: the work has a slot that day; `next` passes over it until then
    pinned: bool = False
    waiting: Optional[str] = None
    completed: Optional[str] = None
    source: Optional[str] = None  # "<integration>:<external id>"
    details: List[str] = field(default_factory=list)
    children: List["Item"] = field(default_factory=list)
    checked: bool = False  # sub-items only; top-level uses status

    @property
    def done(self) -> bool:
        return self.status == "done" or self.checked

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "status": "done" if self.done else self.status,
            "priority": self.priority,
            "due": self.due,
            "booked": self.booked,
            "pinned": self.pinned,
            "waiting": self.waiting,
            "completed": self.completed,
            "source": self.source,
            "details": list(self.details),
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class TodoList:
    preamble: List[str]
    items: List[Item]

    def section(self, status: str) -> List[Item]:
        return [i for i in self.items if i.status == status]

    def walk(self):
        """Every item and sub-item, depth first, with its parent (None for top level)."""
        def rec(node, parent):
            yield node, parent
            for c in node.children:
                yield from rec(c, node)
        for it in self.items:
            yield from rec(it, None)

    def find(self, item_id: str) -> Optional[Item]:
        item_id = item_id.lstrip("#")
        return next((n for n, _ in self.walk() if n.id == item_id), None)

    def parent_of(self, item_id: str) -> Optional[Item]:
        item_id = item_id.lstrip("#")
        return next((p for n, p in self.walk() if n.id == item_id), None)

    def find_source(self, source: str) -> Optional[Item]:
        return next((n for n, _ in self.walk() if n.source == source), None)

    def next_id(self, parent: Optional[Item] = None) -> str:
        if parent is None:
            nums = [int(i.id) for i in self.items]
            return str(max(nums, default=0) + 1)
        nums = [int(c.id.rsplit(".", 1)[1]) for c in parent.children]
        return f"{parent.id}.{max(nums, default=0) + 1}"


def _parse_line(m: re.Match) -> Item:
    rest = m.group("rest")
    due = DUE_RE.search(rest)
    done = DONE_RE.search(rest)
    src = SOURCE_RE.search(rest)
    wait = WAIT_RE.search(rest)
    booked = BOOKED_RE.search(rest)
    return Item(
        id=m.group("id"),
        title=m.group("title").strip(),
        priority=EMOJI_PRIORITY.get(m.group("prio") or ""),
        due=due.group(1) if due else None,
        booked=booked.group(1) if booked else None,
        pinned="📌" in rest,
        waiting=wait.group(1).strip() if wait else None,
        completed=done.group(1) if done else None,
        source=src.group(1) if src else None,
        checked=m.group("check").lower() == "x",
    )


def parse(text: str) -> TodoList:
    lines = text.splitlines()
    preamble: List[str] = []
    items: List[Item] = []
    section: Optional[str] = None
    current: Optional[Item] = None  # last top-level item
    node: Optional[Item] = None  # last item or sub-item (details attach here)
    node_indent = 0

    for n, raw in enumerate(lines, 1):
        line = raw.rstrip()
        if line.startswith("## "):
            name = line[3:].strip()
            if name not in SECTIONS:
                raise FormatError(f"line {n}: unknown section '## {name}' (allowed: {', '.join(SECTIONS)})")
            section, current, node = name, None, None
            continue
        if section is None:
            preamble.append(raw)
            continue
        if not line.strip():
            continue
        m = ITEM_RE.match(line)
        if m:
            indent = len(m.group("indent"))
            it = _parse_line(m)
            if indent == 0:
                if "." in it.id:
                    raise FormatError(f"line {n}: top-level item cannot have a sub-item id (#{it.id})")
                it.status = STATUS_BY_SECTION[section]
                if it.checked and it.status != "done":
                    it.status = "done"
                it.checked = False
                items.append(it)
                current, node, node_indent = it, it, 0
            else:
                parent_id = it.id.rsplit(".", 1)[0] if "." in it.id else None
                parent = None
                if current is not None and parent_id:
                    parent = current if current.id == parent_id else next(
                        (c for c in _descendants(current) if c.id == parent_id), None)
                if parent is None:
                    raise FormatError(f"line {n}: sub-item #{it.id} is not under its parent item")
                it.status = "done" if it.checked else "open"
                parent.children.append(it)
                node, node_indent = it, indent
            continue
        stripped_indent = len(line) - len(line.lstrip(" "))
        if node is not None and stripped_indent > node_indent:
            node.details.append(line[node_indent + 2:] if len(line) > node_indent + 2 else line.strip())
            continue
        raise FormatError(f"line {n}: not an item line and not indented under one: {line.strip()[:60]!r}")

    seen = set()
    for it in items:
        for i in [it] + list(_descendants(it)):
            if i.id in seen:
                raise FormatError(f"duplicate id #{i.id}")
            seen.add(i.id)
    return TodoList(preamble=_trim(preamble) or list(DEFAULT_PREAMBLE), items=items)


def _descendants(it: Item):
    for c in it.children:
        yield c
        yield from _descendants(c)


def _trim(lines: List[str]) -> List[str]:
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines + [""] if lines else []


def _render_item(it: Item, indent: int) -> List[str]:
    pad = " " * indent
    check = "x" if it.done else " "
    parts = [f"{pad}- [{check}] #{it.id}"]
    if it.priority:
        parts.append(PRIORITY_EMOJI[it.priority])
    parts.append(f"**{it.title}**")
    if it.due:
        parts.append(f"📅 {it.due}")
    if it.booked:
        parts.append(f"🗓️ {it.booked}")
    if it.pinned:
        parts.append("📌")
    if it.waiting:
        parts.append(f"⏳ {it.waiting}")
    if it.completed:
        parts.append(f"✅ {it.completed}")
    if it.source:
        parts.append(f"`{it.source}`")
    out = [" ".join(parts)]
    out += [f"{pad}  {d}" if d else "" for d in it.details]
    for c in it.children:
        out += _render_item(c, indent + 2)
    return out


def render(todo: TodoList) -> str:
    out = list(todo.preamble)
    for name in SECTIONS:
        out.append(f"## {name}")
        out.append("")
        for it in todo.section(STATUS_BY_SECTION[name]):
            out += _render_item(it, 0)
        if todo.section(STATUS_BY_SECTION[name]):
            out.append("")
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out) + "\n"
