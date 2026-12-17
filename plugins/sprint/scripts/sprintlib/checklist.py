"""The living checklist of one item: the `## Checklist` section of its file.

    ### 1. Understanding
    - [x] 1.1 Read the ticket, its attachments and linked artifacts
      - [ ] 1.1.1 ⚠️ The design file isn't attached: where is it?
    ### 2. Planning
    - [x] 2.1000 Plan split into phases and approved by the person
    ### 3. Phases
    - [ ] 3.1 Phase 1: data model and migrations
      - [x] 3.1.1 Building
        - [x] 3.1.1.1 Built
      - [ ] 3.1.2 Testing
        - [ ] 3.1.2.1 Automated tests pass
      ...
    ...

States: `[ ]` open, `[x]` done (verified), `[-]` not applicable (counts as done).
IDs are numeric (`<section>.<n>[.<n>...]`), sorted numerically and never renumbered. Defaults that
must stay last in their section use 1000+, so later entries (3.1, 3.2…) sort before them.
An entry whose text starts with ⚠️ is flagged: shown first everywhere until it's closed.
`(from N)` at the end of an entry ties it to entry N: N can't be ticked while it is open.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

SECTIONS = {1: "Understanding", 2: "Planning", 3: "Phases", 4: "Testing", 5: "Closing"}
PINNED = 1000  # first number of the defaults that stay last in their section

OPEN, DONE, NA = " ", "x", "-"
FLAG = "⚠️"

_LINE = re.compile(r"^\s*- \[([ xX-])\] (\d+(?:\.\d+)+) (.*)$")
_PHASE = re.compile(r"^Phase (\d+)(?: \(([^)]+)\))?: (.*)$")
_FROM = re.compile(r"\(from (\d+(?:\.\d+)+)\)\s*$")


class ChecklistError(ValueError):
    pass


def parse_id(text: str) -> Tuple[int, ...]:
    if not re.fullmatch(r"\d+(?:\.\d+)*", text or ""):
        raise ChecklistError(f"{text!r} is not a checklist number (e.g. 3 or 3.2 or 1.3.1)")
    parts = tuple(int(p) for p in text.split("."))
    if parts[0] not in SECTIONS:
        raise ChecklistError(f"section {parts[0]} doesn't exist; sections: "
                             + ", ".join(f"{n} {s}" for n, s in SECTIONS.items()))
    return parts


def fmt_id(parts: Tuple[int, ...]) -> str:
    return ".".join(str(p) for p in parts)


@dataclass
class Entry:
    id: Tuple[int, ...]
    state: str
    text: str

    @property
    def key(self) -> str:
        return fmt_id(self.id)

    @property
    def closed(self) -> bool:
        return self.state in (DONE, NA)

    @property
    def flagged(self) -> bool:
        return self.text.startswith(FLAG)

    @property
    def review(self) -> bool:
        return bool(REVIEW.match(self.text))

    @property
    def final_review(self) -> bool:
        return bool(FINAL_REVIEW.match(self.text))

    @property
    def base_text(self) -> str:
        return _RECORD.sub("", self.text)

    @property
    def record(self) -> Optional[dict]:
        """How a ticked review ran: {'note': ..., 'commits': {repo: sha}}."""
        m = _RECORD.search(self.text)
        if not m:
            return None
        commits = dict(pair.split(":", 1) for pair in m.group(2).split())
        return {"note": m.group(1), "commits": commits}

    @property
    def source(self) -> Optional[str]:
        m = _FROM.search(self.text)
        return m.group(1) if m else None

    def line(self) -> str:
        indent = "  " * (len(self.id) - 2)
        return f"{indent}- [{self.state}] {self.key} {self.text}"

    def to_dict(self) -> dict:
        return {"id": self.key, "state": {OPEN: "open", DONE: "done", NA: "n/a"}[self.state],
                "text": self.text, "flagged": self.flagged, "from": self.source,
                "review": self.review, "record": self.record}


def defaults(noun: str, tool: str) -> List[Entry]:
    rows = [
        ("1.1", f"Read the {noun}, its attachments and linked artifacts"),
        ("1.2", f"Write down the requirements, in this file and in {tool}"),
        ("1.3", "Read the PR policy, company policies and code standards"),
        ("2.1000", "Plan split into phases (one thing each, within the PR size limits) and approved by the person"),
        ("2.1001", "Worktrees created (one per repo in the plan) and their local environments set up"),
        ("4.1000", "Final code review of the whole change"),
        ("4.1001", "Final security review of the whole change"),
        ("4.1002", "Final unneeded-comment cleanup"),
        ("4.1003", "Full build and full test suite pass on the top of the stack"),
        ("4.1004", "Browser / manual tests, run only on the person's go"),
        ("5.1000", "Requirements reviewed: what was built meets every one"),
        ("5.1001", f"{tool} status moved"),
        ("5.1002", "After the last PR merges: worktrees, branches and local environments removed "
                   "(on the person's go)"),
    ]
    return [Entry(parse_id(i), OPEN, t) for i, t in rows]


PHASE = "Phase "
PHASE_STEPS = [  # (group, its steps): 3.N.1 Building, 3.N.2 Testing, 3.N.3 Closing
    ("Building", ["Built"]),
    ("Testing", ["Automated tests pass",
                 "Code review run; every finding fixed",
                 "Security review run; every finding fixed"]),
    ("Closing", ["Unneeded comments removed, tests run again",
                 "Size checked against the limits; stacked PR opened",
                 "PR review comments resolved"]),
]
TESTING_PHASE = "Testing"  # the phase that takes the global Testing findings
APPROVAL = "2.1000"  # ticked only by `approve` (the person's /sprint:approve)
MANDATORY = re.compile(r"^(Security review|Final security review)\b")  # never n/a
REVIEW = re.compile(r"^(Code review|Security review|Final code review|Final security review)\b")
FINAL_REVIEW = re.compile(r"^(Final code review|Final security review)\b")
_RECORD = re.compile(r" — reviewed: (.*) @ ((?:[^\s:]+:[0-9a-f]{7,40}\s?)+)$")
_SHA = re.compile(r"^[0-9a-f]{7,40}$")


class Checklist:
    def __init__(self, entries: Optional[List[Entry]] = None):
        self.entries: List[Entry] = sorted(entries or [], key=lambda e: e.id)

    # --- reading -----------------------------------------------------------------------

    @classmethod
    def parse(cls, body: str) -> "Checklist":
        entries, seen = [], set()
        for line in (body or "").splitlines():
            m = _LINE.match(line)
            if not m:
                continue
            ident = tuple(int(p) for p in m.group(2).split("."))
            if ident in seen or ident[0] not in SECTIONS:
                continue
            seen.add(ident)
            entries.append(Entry(ident, m.group(1).lower(), m.group(3).strip()))
        return cls(entries)

    def render(self) -> str:
        if not self.entries:
            return ""
        out = []
        for n, name in SECTIONS.items():
            out.append(f"### {n}. {name}")
            out += [e.line() for e in self.entries if e.id[0] == n]
        return "\n".join(out)

    def __bool__(self) -> bool:
        return bool(self.entries)

    def get(self, key: str) -> Entry:
        ident = parse_id(key)
        for e in self.entries:
            if e.id == ident:
                return e
        raise ChecklistError(f"no checklist entry {key}")

    def children(self, entry: Entry) -> List[Entry]:
        n = len(entry.id)
        return [e for e in self.entries if len(e.id) > n and e.id[:n] == entry.id]

    def blockers(self, entry: Entry) -> List[Entry]:
        """Open entries that keep `entry` from being ticked: its sub-entries and those raised from it."""
        return [e for e in self.entries if not e.closed and e is not entry
                and (e in self.children(entry) or e.source == entry.key)]

    def phases(self) -> List[Entry]:
        return [e for e in self.entries if len(e.id) == 2 and e.id[0] == 3 and e.text.startswith(PHASE)]

    def leaves(self, entry: Entry) -> List[Entry]:
        kids = self.children(entry)
        return [k for k in kids if not self.children(k)]

    def phase_line(self) -> str:
        """'Phase 1 ✅ · Phase 2 3/7 · Phase 3 0/7' (steps, not groups) — '' without phases."""
        parts = []
        for ph in self.phases():
            kids = self.leaves(ph)
            done = sum(1 for k in kids if k.closed)
            n = self.phase_info(ph)[0]
            parts.append(f"Phase {n} ✅" if ph.closed else f"Phase {n} {done}/{len(kids)}")
        return " · ".join(parts)

    def open(self) -> List[Entry]:
        return [e for e in self.entries if not e.closed]

    def flagged(self) -> List[Entry]:
        return [e for e in self.entries if e.flagged and not e.closed]

    def progress(self) -> Dict[str, int]:
        total = len(self.entries)
        done = sum(1 for e in self.entries if e.closed)
        return {"total": total, "done": done, "open": total - done,
                "percent": round(100 * done / total) if total else 0}

    def summary(self) -> str:
        p = self.progress()
        if not p["total"]:
            return "—"
        return f"{p['total']} items · {p['done']} done · {p['open']} left · {p['percent']}%"

    def view(self, everything: bool = False) -> List[Entry]:
        """Flagged first, then the rest in checklist order; open entries only unless `everything`."""
        rows = self.entries if everything else self.open()
        return [e for e in rows if e.flagged and not e.closed] + \
               [e for e in rows if not (e.flagged and not e.closed)]

    # --- writing -----------------------------------------------------------------------

    def seed(self, noun: str, tool: str) -> None:
        if self.entries:
            raise ChecklistError("the checklist already has entries")
        self.entries = defaults(noun, tool)

    def add(self, under: str, text: str, flag: bool = False, source: Optional[str] = None) -> Entry:
        parent = parse_id(under)
        if len(parent) > 1:
            self.get(under)  # sub-entry: the parent must exist
        if source:
            self.get(source)
        text = " ".join(text.split())
        if not text:
            raise ChecklistError("an entry needs text")
        if flag and not text.startswith(FLAG):
            text = f"{FLAG} {text}"
        if source and not _FROM.search(text):
            text = f"{text} (from {source})"
        siblings = [e.id[len(parent)] for e in self.entries
                    if len(e.id) == len(parent) + 1 and e.id[:len(parent)] == parent]
        cap = PINNED if len(parent) == 1 else None  # new section entries sort before the pinned defaults
        used = [n for n in siblings if cap is None or n < cap]
        nxt = max(used, default=0) + 1
        if cap is not None and nxt >= cap:
            raise ChecklistError(f"section {under} is full below {cap}")
        entry = Entry(parent + (nxt,), OPEN, text)
        self.entries = sorted(self.entries + [entry], key=lambda e: e.id)
        return entry

    def add_phase(self, title: str, repo: str = "") -> List[Entry]:
        """Phase N in Phases: Building, Testing and Closing groups with their fixed steps."""
        title = " ".join(title.split())
        if not title:
            raise ChecklistError("a phase needs a title")
        if not self.approved():
            raise ChecklistError("the plan isn't approved yet: phases are created after /sprint:approve")
        n = len(self.phases()) + 1
        head = self.add("3", f"{PHASE}{n}" + (f" ({repo})" if repo else "") + f": {title}")
        made = [head]
        for group, steps in PHASE_STEPS:
            g = self.add(head.key, group)
            made += [g] + [self.add(g.key, step) for step in steps]
        return made

    @staticmethod
    def phase_info(entry: Entry) -> Tuple[int, str, str]:
        """(number, repo or '', title) of a phase entry."""
        m = _PHASE.match(entry.text)
        return (int(m.group(1)), m.group(2) or "", m.group(3).strip()) if m else (0, "", entry.text)

    def testing_phase(self, repo: str = "") -> Optional[Entry]:
        """The open phase titled Testing for that repo, if any."""
        for ph in reversed(self.phases()):
            _, r, title = self.phase_info(ph)
            if not ph.closed and title == TESTING_PHASE and r == repo:
                return ph
        return None

    def add_testing_finding(self, text: str, source: str, repo: str = "") -> Tuple[Entry, bool]:
        """A finding from the global Testing (section 4): a fix in the Building of the open Testing
        phase of that repo, created when there is none. Returns (entry, phase created)."""
        if parse_id(source)[0] != 4:
            raise ChecklistError("testing findings come from a section 4 entry (e.g. 4.1001)")
        ph = self.testing_phase(repo)
        created = ph is None
        if created:
            ph = self.add_phase(TESTING_PHASE, repo)[0]
        building = fmt_id(ph.id + (1,))
        return self.add(building, text, source=source), created

    def approved(self) -> bool:
        try:
            return self.get(APPROVAL).closed
        except ChecklistError:
            return True  # no default plan entry (an older or hand-made checklist): don't block

    def close(self, key: str, na: bool = False, approval: bool = False,
              note: str = "", commits: Optional[Dict[str, str]] = None) -> Entry:
        """Tick (or n/a) an entry. A review step needs `note` (skills, level, rules, findings) and
        `commits` ({repo: sha} reviewed); both are kept on the entry."""
        e = self.get(key)
        note = " ".join((note or "").split())
        if e.key == APPROVAL and not approval:
            raise ChecklistError(f"{APPROVAL} is ticked only when the person approves the plan "
                                 "(/sprint:approve)")
        if na and (MANDATORY.match(e.text) or e.review):
            raise ChecklistError(f"{key} ({e.text}) is mandatory: it can't be marked n/a")
        if not na:
            blocking = self.blockers(e)
            if blocking:
                raise ChecklistError(f"{key} can't be ticked while these are open: "
                                     + ", ".join(b.key for b in blocking))
        if e.review and not na:
            if not note or not commits:
                raise ChecklistError(
                    f"{key} is a review: tick it with --note (the skills and level that ran, the rule "
                    "files checked, the findings) and --commit <repo>=<sha> for every repo reviewed")
            bad = [f"{r}={s}" for r, s in commits.items() if not _SHA.match(s) or not r or ":" in r]
            if bad:
                raise ChecklistError(f"not a repo=sha pair: {', '.join(bad)}")
        e.state = NA if na else DONE
        if e.review and not na:
            record = " ".join(f"{r}:{s}" for r, s in sorted(commits.items()))
            e.text = f"{e.base_text} — reviewed: {note.replace(' @ ', ' at ')} @ {record}"
        return e

    def reopen(self, key: str) -> Entry:
        e = self.get(key)
        e.state = OPEN
        e.text = e.base_text  # a reopened review runs again and records again
        return e

    def stale_reviews(self, heads: Dict[str, str]) -> List[Entry]:
        """Ticked final reviews whose recorded commit isn't the repo's current HEAD any more
        (`heads`: {repo: sha}); a repo now in the item but missing from the record counts too."""
        out = []
        for e in self.entries:
            if not (e.final_review and e.state == DONE):
                continue
            rec = (e.record or {}).get("commits", {})
            for repo, head in heads.items():
                seen = rec.get(repo, "")
                if not seen or not (head.startswith(seen) or seen.startswith(head)):
                    out.append(e)
                    break
        return out

    def edit(self, key: str, text: str) -> Entry:
        e = self.get(key)
        text = " ".join(text.split())
        if not text:
            raise ChecklistError("an entry needs text")
        e.text = text
        return e
