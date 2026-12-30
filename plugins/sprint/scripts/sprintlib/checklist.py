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
An entry whose text starts with `⏳ (on <who>)` is open but waiting on an outside party (a PR review,
CI, a person): counted apart from the open work.
`(from N)` at the end of an entry ties it to entry N: N can't be ticked while it is open.
` — evidence: <sha | PR | command>` (before any `(from N)`) records what showed it was done.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

SECTIONS = {1: "Understanding", 2: "Planning", 3: "Phases", 4: "Testing", 5: "Closing"}
PINNED = 1000  # first number of the defaults that stay last in their section

OPEN, DONE, NA = " ", "x", "-"
FLAG = "⚠️"
WAIT = "⏳"

_LINE = re.compile(r"^\s*- \[([ xX-])\] (\d+(?:\.\d+)+) (.*)$")
_PHASE = re.compile(r"^Phase (\d+)(?: \(([^)]+)\))?: (.*)$")
_FROM = re.compile(r"\(from (\d+(?:\.\d+)+)\)\s*$")
_WAITING = re.compile(r"^⏳ \(on ([^)]*)\) ")
_EVIDENCE = re.compile(r" — evidence: (.*?)(?= \(from \d[\d.]*\)\s*$|$)")

# Text that reads as finished work: a record, not something still to do.
_DONE_WORDS = (r"built|committed|merged|pushed|decided|decision|verified|sent|opened|fixed|done|"
               r"resolved|reviewed|ran|deployed|published|closed|approved|rebased|completed|finished|"
               r"passed|added|removed|created|tested")
_RECORD_START = re.compile(rf"^(?:{_DONE_WORDS})\b", re.I)
_RECORD_LABEL = re.compile(rf"^[^:]{{0,40}}?\b({_DONE_WORDS})\s*:", re.I)  # "Round 2 verified: …"
_RECORD_AFTER = re.compile(rf"^[^:]{{0,40}}:\s*({_DONE_WORDS})\b", re.I)  # "Phase 6 branch: merged …"
_RECORD_RESULT = re.compile(r"\b(passed|succeeded)\b|\b(tests?|suites?|checks?|builds?)\s+pass(es)?\W*$", re.I)


def record_word(text: str) -> str:
    """The word that makes `text` read as finished work ('Merged', 'passed'…), or ''."""
    t = _WAITING.sub("", text.lstrip(FLAG).strip())
    for rx in (_RECORD_START, _RECORD_LABEL, _RECORD_AFTER, _RECORD_RESULT):
        m = rx.search(t)
        if m:
            return (m.group(1) if rx in (_RECORD_LABEL, _RECORD_AFTER) else m.group(0)).strip()
    return ""


def with_evidence(text: str, evidence: str) -> str:
    evidence = " ".join((evidence or "").split())
    if not evidence:
        return text
    m = _FROM.search(text)
    if m:
        return f"{text[:m.start()].rstrip()} — evidence: {evidence} {m.group(0).strip()}"
    return f"{text} — evidence: {evidence}"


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
    def waiting(self) -> bool:
        return not self.closed and bool(_WAITING.match(self.text))

    @property
    def waiting_on(self) -> str:
        m = _WAITING.match(self.text)
        return m.group(1) if m else ""

    @property
    def plain(self) -> str:
        """The text without markers: ⚠️, ⏳ (on …), review record, evidence, (from N)."""
        t = _WAITING.sub("", self.text)
        t = t[len(FLAG):].strip() if t.startswith(FLAG) else t
        t = _FROM.sub("", _RECORD.sub("", t)).strip()
        return _EVIDENCE.sub("", t).strip()

    @property
    def evidence(self) -> str:
        m = _EVIDENCE.search(self.text)
        return m.group(1) if m else ""

    @property
    def review(self) -> bool:
        return bool(REVIEW.match(_WAITING.sub("", self.text)))

    @property
    def final_review(self) -> bool:
        return bool(FINAL_REVIEW.match(_WAITING.sub("", self.text)))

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
                "review": self.review, "record": self.record, "waiting": self.waiting_on if self.waiting else "",
                "evidence": self.evidence}


def defaults(noun: str, tool: str) -> List[Entry]:
    rows = [
        ("1.1", f"Read the {noun}, its attachments and linked artifacts"),
        ("1.2", f"Write down the requirements, in this file and in {tool}"),
        ("1.3", "Read the PR policy, company policies and code standards"),
        ("2.1000", "Plan split into phases (one thing each, within the PR size limits) and approved by the person"),
        ("2.1001", "Worktrees created (one per repo in the plan) and their local environments set up"),
        ("4.1000", "Requirements reviewed: what was built meets every one (before anything merges)"),
        ("4.1001", "Final code review of the whole change"),
        ("4.1002", "Final security review of the whole change"),
        ("4.1003", "Final unneeded-comment cleanup"),
        ("4.1004", "Full build and full test suite pass on the top of the stack"),
        ("4.1005", "Local browser / manual tests, run only on the person's go"),
        ("5.1000", "PR approvals requested from the reviewers"),
        ("5.1001", "Every PR merged (by the person or the repo's process)"),
        ("5.1002", "Browser tests on staging, run only on the person's go"),
        ("5.1003", f"{tool} status moved to on stage / ready for QA, with a comment mentioning the reporter"),
        ("5.1004", "Worktrees, branches and local environments removed (on the person's go)"),
        ("5.1005", "Work documented in the project's files; the person told whether the session can be "
                   "closed"),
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
                 "PR review comments resolved",
                 "PR merged (closes the phase)"]),
]
GROUPS = [g for g, _ in PHASE_STEPS]
STEPS = [s for _, steps in PHASE_STEPS for s in steps]
TESTING_PHASE = "Testing"  # the phase that takes the global Testing findings
APPROVAL = "2.1000"  # ticked only by `approve` (the person's /sprint:approve)
POINTS_ESTIMATE = ("2.1000", "Story points estimated (or skipped by the person)")
POINTS_FINAL = ("5.1005", "Story points reviewed: final value set (or skipped by the person)")
STAGING = "5.1002"  # browser tests on staging: their findings go to a Testing phase too
CLOSING_GATE = "5.1000"  # nothing goes out for approval, merge or staging before section 4 is closed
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
        """'Phase 1 ✅ · Phase 2 3/8 · Phase 3 0/8' (steps, not groups) — '' without phases."""
        parts = []
        for ph in self.phases():
            kids = self.leaves(ph)
            done = sum(1 for k in kids if k.closed)
            waiting = [k for k in kids if k.waiting]
            n = self.phase_info(ph)[0]
            if ph.closed:
                parts.append(f"Phase {n} ✅")
            elif waiting and done + len(waiting) == len(kids):
                who = ", ".join(dict.fromkeys(k.waiting_on for k in waiting))
                parts.append(f"Phase {n} done, waiting on {who}")
            else:
                parts.append(f"Phase {n} {done}/{len(kids)}" + (f" ({len(waiting)} waiting)" if waiting else ""))
        return " · ".join(parts)

    def open(self) -> List[Entry]:
        return [e for e in self.entries if not e.closed]

    def flagged(self) -> List[Entry]:
        return [e for e in self.entries if e.flagged and not e.closed]

    def waiting(self) -> List[Entry]:
        return [e for e in self.entries if e.waiting]

    def progress(self) -> Dict[str, int]:
        """`open` is the work left to do; entries waiting on someone else are counted in `waiting`."""
        total = len(self.entries)
        done = sum(1 for e in self.entries if e.closed)
        waiting = len(self.waiting())
        return {"total": total, "done": done, "open": total - done - waiting, "waiting": waiting,
                "percent": round(100 * done / total) if total else 0}

    def summary(self) -> str:
        p = self.progress()
        if not p["total"]:
            return "—"
        wait = f" · {p['waiting']} waiting" if p["waiting"] else ""
        return f"{p['total']} items · {p['done']} done · {p['open']} left{wait} · {p['percent']}%"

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

    def add(self, under: str, text: str, flag: bool = False, source: Optional[str] = None,
            done: bool = False, evidence: str = "") -> Entry:
        """A new entry, open (work to do) or, with `done`, already ticked (a result recorded after
        the fact, with its `evidence`)."""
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
        if done and (REVIEW.match(text) or flag):
            raise ChecklistError("a review step or a ⚠️ entry can't be added already ticked")
        if done:
            text = with_evidence(text, evidence)
        if source and not _FROM.search(text):
            text = f"{text} (from {source})"
        siblings = [e.id[len(parent)] for e in self.entries
                    if len(e.id) == len(parent) + 1 and e.id[:len(parent)] == parent]
        cap = PINNED if len(parent) == 1 else None  # new section entries sort before the pinned defaults
        used = [n for n in siblings if cap is None or n < cap]
        nxt = max(used, default=0) + 1
        if cap is not None and nxt >= cap:
            raise ChecklistError(f"section {under} is full below {cap}")
        entry = Entry(parent + (nxt,), DONE if done else OPEN, text)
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

    def add_testing_finding(self, text: str, source: str, repo: str = "", done: bool = False,
                            evidence: str = "") -> Tuple[Entry, bool]:
        """A finding from the global Testing (section 4): a fix in the Building of the open Testing
        phase of that repo, created when there is none. Returns (entry, phase created)."""
        if parse_id(source)[0] != 4 and source != STAGING:
            raise ChecklistError(f"testing findings come from a section 4 entry (e.g. 4.1004) or {STAGING}")
        ph = self.testing_phase(repo)
        created = ph is None
        if created:
            ph = self.add_phase(TESTING_PHASE, repo)[0]
        building = fmt_id(ph.id + (1,))
        return self.add(building, text, source=source, done=done, evidence=evidence), created

    def approved(self) -> bool:
        try:
            return self.get(APPROVAL).closed
        except ChecklistError:
            return True  # no default plan entry (an older or hand-made checklist): don't block

    def close(self, key: str, na: bool = False, approval: bool = False,
              note: str = "", commits: Optional[Dict[str, str]] = None, evidence: str = "") -> Entry:
        """Tick (or n/a) an entry. A review step needs `note` (skills, level, rules, findings) and
        `commits` ({repo: sha} reviewed); both are kept on the entry."""
        e = self.get(key)
        note = " ".join((note or "").split())
        if e.key == APPROVAL and not approval:
            raise ChecklistError(f"{APPROVAL} is ticked only when the person approves the plan "
                                 "(/sprint:approve)")
        if na and (MANDATORY.match(e.text) or e.review):
            raise ChecklistError(f"{key} ({e.text}) is mandatory: it can't be marked n/a")
        if e.key == CLOSING_GATE and not na:
            left = [x.key for x in self.entries if x.id[0] == 4 and not x.closed]
            if left:
                raise ChecklistError(f"{key} comes after the requirements review and the global Testing: "
                                     "close these first: " + ", ".join(left))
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
        e.text = _WAITING.sub("", e.text)
        if evidence and not e.review:
            e.text = with_evidence(e.text, evidence)
        if e.review and not na:
            record = " ".join(f"{r}:{s}" for r, s in sorted(commits.items()))
            e.text = f"{e.base_text} — reviewed: {note.replace(' @ ', ' at ')} @ {record}"
        return e

    def reopen(self, key: str) -> Entry:
        e = self.get(key)
        e.state = OPEN
        e.text = e.base_text  # a reopened review runs again and records again
        return e

    def points_entry(self, kind: str) -> Optional[Entry]:
        """The story-points entry ('estimate' under 2.1000, 'final' under 5.1005), if it's there."""
        parent, text = POINTS_ESTIMATE if kind == "estimate" else POINTS_FINAL
        try:
            p = self.get(parent)
        except ChecklistError:
            return None
        return next((e for e in self.children(p) if e.plain.startswith(text.split(":")[0].split(" (")[0])), None)

    def add_points(self) -> List[Entry]:
        """The two story-points entries, under the plan approval and under the last entry."""
        made = []
        for kind, (parent, text) in (("estimate", POINTS_ESTIMATE), ("final", POINTS_FINAL)):
            if self.points_entry(kind) is None:
                try:
                    self.get(parent)
                except ChecklistError:
                    continue
                made.append(self.add(parent, text))
        return made

    def wait(self, key: str, on: str) -> Entry:
        """Mark an open entry as waiting on an outside party (a PR review, CI, a person)."""
        e = self.get(key)
        on = " ".join((on or "").split()).replace("(", "").replace(")", "")
        if e.closed:
            raise ChecklistError(f"{key} is closed: nothing to wait for")
        if not on:
            raise ChecklistError("say who or what it waits on (--on \"PR review\")")
        e.text = f"{WAIT} (on {on}) {_WAITING.sub('', e.text)}"
        return e

    def unwait(self, key: str) -> Entry:
        e = self.get(key)
        e.text = _WAITING.sub("", e.text)
        return e

    def in_phase(self, entry: Entry) -> Optional[Entry]:
        """The phase an entry belongs to (the phase itself included), if any."""
        if entry.id[0] != 3 or len(entry.id) < 2:
            return None
        head = [p for p in self.phases() if p.id == entry.id[:2]]
        return head[0] if head else None

    def is_template(self, entry: Entry) -> bool:
        """A phase's fixed group (3.N.g) or step (3.N.g.s)."""
        if not self.in_phase(entry):
            return False
        if len(entry.id) == 3:
            return entry.plain in GROUPS
        return len(entry.id) == 4 and entry.plain in STEPS

    def duplicate_of(self, under: str, text: str) -> Optional[Entry]:
        """An open fixed step of the same phase that a new entry under `under` repeats
        ('Built: widget runner' when 3.1.1.1 'Built' is open)."""
        try:
            parent = self.get(under)
        except ChecklistError:
            return None
        ph = self.in_phase(parent)
        if not ph:
            return None
        t = _WAITING.sub("", text).lstrip(FLAG).strip().lower()
        for e in self.children(ph):
            if len(e.id) == 4 and not e.closed and e.plain in STEPS and self.is_template(e):
                if t.startswith(step_key(e.plain)):
                    return e
        return None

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


def step_key(step: str) -> str:
    """The words a descriptive copy of a fixed phase step starts with."""
    return {
        "Built": "built",
        "Automated tests pass": "tests pass",
        "Code review run; every finding fixed": "code review",
        "Security review run; every finding fixed": "security review",
        "Unneeded comments removed, tests run again": "comments removed",
        "Size checked against the limits; stacked PR opened": "pr opened",
        "PR review comments resolved": "review comments resolved",
        "PR merged (closes the phase)": "pr merged",
    }.get(step, step.lower())


# --- the /sprint:checklist view (Markdown) --------------------------------------------------------

def bar(done: int, total: int, width: int = 10) -> str:
    full = round(width * done / total) if total else 0
    return "█" * full + "░" * (width - full)


def _label(e: Entry) -> str:
    t = (f"{FLAG} " if e.flagged else "") + e.plain
    if e.source:
        t += f" ← {e.source}"
    if e.waiting:
        t += f" · ⏳ waiting on {e.waiting_on}"
    return t.replace("|", "\\|")


def _row(e: Entry, indent: int, prefix: str = "") -> str:
    pad = "  " * max(indent, 0)
    if e.state == NA:
        return f"{pad}- [x] `{e.key}` ~~{prefix}{_label(e)}~~ (n/a)"
    box = "x" if e.state == DONE else " "
    return f"{pad}- [{box}] `{e.key}` {prefix}{_label(e)}"


def render_view(cl: "Checklist", everything: bool = False) -> List[str]:
    """The checklist as Markdown: ⚠️ entries first, then one block per section with its counts;
    each phase is one line with its progress and, below it, its open steps (every step with
    `everything`). Sections and phases with nothing open collapse to one line."""
    lines: List[str] = []
    flagged = cl.flagged()
    if flagged:
        lines += ["### ⚠️ Needs you", ""] + [_row(e, 0) for e in flagged] + [""]
    skip = set() if everything else {e.key for e in flagged}
    for n, name in SECTIONS.items():
        rows = [e for e in cl.entries if e.id[0] == n]
        done = sum(1 for e in rows if e.closed)
        phases = cl.phases() if n == 3 else []
        if phases:
            closed = sum(1 for p in phases if p.closed)
            lines += [f"### 3. Phases · {closed}/{len(phases)} done", ""]
            in_phase = set()
            first_open = next((p for p in phases if not p.closed), None)
            for ph in phases:
                kids = cl.children(ph)
                in_phase |= {k.key for k in kids}
                leaves = cl.leaves(ph)
                d = sum(1 for k in leaves if k.closed)
                _, repo, title = cl.phase_info(ph)
                num = cl.phase_info(ph)[0]
                label = f"Phase {num}" + (f" ({repo})" if repo else "") + f": {title}"
                waiting = [k for k in leaves if k.waiting]
                if ph.closed:
                    lines.append(f"- ✅ **{label}**")
                elif waiting and d + len(waiting) == len(leaves):
                    lines.append(f"- ⏳ **{label}** — built and checked, waiting on "
                                 + ", ".join(dict.fromkeys(k.waiting_on for k in waiting)))
                else:
                    later = not everything and d == 0 and ph is not first_open
                    lines.append(f"- {bar(d, len(leaves), 7)} **{label}** — {d}/{len(leaves)}"
                                 + (" · not started" if later else ""))
                show = kids if everything else [k for k in leaves if not k.closed and k.key not in skip]
                if not everything and (ph.closed or (d == 0 and ph is not first_open)):
                    show = []  # done, or not started yet: one line
                for k in show:
                    group = ""
                    if not everything and len(k.id) >= 4:
                        g = next((x for x in kids if x.id == k.id[:3]), None)
                        group = f"{g.plain} › " if g else ""
                    depth = (len(k.id) - 3) if everything else (len(k.id) - 4)
                    lines.append(_row(k, depth + 1, group))
            other = [e for e in rows if e not in phases and e.key not in in_phase
                     and (everything or (not e.closed and e.key not in skip))]
            lines += [_row(e, len(e.id) - 2) for e in other]
            lines.append("")
            continue
        show = rows if everything else [e for e in rows if not e.closed and e.key not in skip]
        if n == 3 and not rows:
            lines += ["### 3. Phases", "", "_No phases yet: they're created after /sprint:approve._", ""]
            continue
        mark = " ✅" if rows and done == len(rows) else ""
        lines.append(f"### {n}. {name} · {done}/{len(rows)}{mark}")
        if show:
            lines += [""] + [_row(e, len(e.id) - 2) for e in show]
        lines.append("")
    while lines and not lines[-1]:
        lines.pop()
    return lines
