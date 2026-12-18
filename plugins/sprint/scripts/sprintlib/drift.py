"""Drift: open checklist entries that look finished.

`find()` lists the open entries with evidence that the work is done, so they get ticked (`check
reconcile`), `log` can refuse while they stay open, and the hook can warn on every prompt.

A candidate is **strong** when the evidence is close to certain (the text reads as a record of
finished work, a PR it names is merged, its decision is in ## Decisions, every step of a phase group is
closed, a descriptive copy of a phase's fixed step is closed or reads as done) and **weak** otherwise (a
commit it names exists, a PR it names is open). `log` and the hook count strong candidates only.
"""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from typing import Dict, List, Optional

from .checklist import APPROVAL, PINNED, Checklist, Entry, record_word, step_key
from .repos import Repo

_SHA = re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b")
_PR = re.compile(r"https://github\.com/[^\s/]+/[^\s/]+/pull/\d+|(?<![\w/])#(\d+)\b")
_DEFAULT_IDS = {(1, 1), (1, 2), (1, 3)}


@dataclass
class Candidate:
    entry: Entry
    evidence: str
    strong: bool
    applicable: bool = True
    hint: str = ""

    def to_dict(self, n: int) -> dict:
        return {"n": n, "id": self.entry.key, "text": self.entry.text, "evidence": self.evidence,
                "strong": self.strong, "applicable": self.applicable, "hint": self.hint}


class Probe:
    """Looks things up in the item's repos: commits with git, PRs with gh (`network`)."""

    def __init__(self, repos: List[Repo], network: bool = True, timeout: int = 10):
        self.repos = [r for r in repos if r.exists()]
        self.network = network
        self.timeout = timeout
        self._commits: Dict[str, str] = {}
        self._prs: Dict[str, str] = {}

    def commit(self, sha: str) -> str:
        """The repo holding commit `sha`, or ''."""
        if sha not in self._commits:
            found = ""
            for r in self.repos:
                c = subprocess.run(["git", "-C", str(r.path()), "cat-file", "-e", f"{sha}^{{commit}}"],
                                   capture_output=True, text=True)
                if c.returncode == 0:
                    found = r.repo
                    break
            self._commits[sha] = found
        return self._commits[sha]

    def pr(self, ref: str) -> str:
        """MERGED / OPEN / CLOSED for a PR ('#12' or its URL), or '' when unknown or offline."""
        if not self.network:
            return ""
        if ref not in self._prs:
            state = ""
            places = [None] if ref.startswith("http") else [r.path() for r in self.repos]
            for cwd in places:
                try:
                    c = subprocess.run(["gh", "pr", "view", ref.lstrip("#"), "--json", "state"],
                                       capture_output=True, text=True, cwd=cwd, timeout=self.timeout)
                except (OSError, subprocess.TimeoutExpired):
                    break
                if c.returncode == 0:
                    state = json.loads(c.stdout or "{}").get("state", "")
                    break
            self._prs[ref] = state
        return self._prs[ref]


def shas(text: str) -> List[str]:
    return list(dict.fromkeys(_SHA.findall(text)))[:10]


def prs(text: str) -> List[str]:
    out = []
    for m in _PR.finditer(text):
        out.append(m.group(0) if m.group(0).startswith("http") else f"#{m.group(1)}")
    return list(dict.fromkeys(out))[:10]


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def _is_default(e: Entry) -> bool:
    return len(e.id) == 2 and (e.id in _DEFAULT_IDS or e.id[1] >= PINNED)


def find(cl: Checklist, decisions: str, probe: Probe) -> List[Candidate]:
    """Open entries with evidence that they're finished, in checklist order."""
    found: Dict[str, Candidate] = {}

    def hit(e: Entry, ev: str, strong: bool, applicable: bool = True, hint: str = ""):
        c = found.get(e.key)
        if c:
            if ev not in c.evidence:
                c.evidence += f"; {ev}"
            c.strong = c.strong or strong
            c.applicable = c.applicable and applicable
            c.hint = c.hint or hint
        else:
            found[e.key] = Candidate(e, ev, strong, applicable, hint)

    review_hint = "a review is ticked with `check done --note … --commit …`, after it really ran"
    dec = _norm(decisions)

    heads = cl.phases()
    for e in cl.open():
        if e.key == APPROVAL or cl.is_template(e) or _is_default(e) or e in heads:
            continue
        text = e.plain
        for ref in prs(e.text):
            st = probe.pr(ref)
            if st == "MERGED":
                hit(e, f"PR {ref} is merged", True)
            elif st == "OPEN" and not e.waiting and re.search(r"\bopen", text, re.I):
                hit(e, f"PR {ref} is open", False)
        if e.waiting or e.flagged:
            continue
        word = record_word(text)
        if word:
            hit(e, f"reads as finished work (“{word}”)", True, not e.review,
                review_hint if e.review else "")
        body = _norm(re.sub(r"^(decided|decision)\s*:?", "", text, flags=re.I))
        if len(body) >= 15 and body in dec:
            hit(e, "already in ## Decisions", True)
        for sha in shas(e.text):
            repo = probe.commit(sha)
            if repo:
                hit(e, f"commit {sha} exists in {repo}", False)

    for ph in cl.phases():
        if ph.closed:
            continue
        members = cl.children(ph)
        extra = [m for m in members if not cl.is_template(m)]
        done_like = [m for m in extra if m.closed or (record_word(m.plain) and not m.flagged)]
        pr_states = {ref: probe.pr(ref) for m in [ph] + members for ref in prs(m.text)}
        merged = [r for r, s in pr_states.items() if s == "MERGED"]
        opened = [r for r, s in pr_states.items() if s in ("OPEN", "MERGED")]
        for t in members:
            if t.closed or not (len(t.id) == 4 and cl.is_template(t)):
                continue
            key = step_key(t.plain)
            twin = [m for m in done_like if _matches(key, m.plain)]
            review = t.review
            if twin:
                hit(t, f"{', '.join(m.key for m in twin)} records it", True, not review,
                    review_hint if review else "")
            if key == "pr opened" and opened:
                hit(t, f"PR {opened[0]} exists", True)
            if key in ("review comments resolved", "pr merged") and merged:
                hit(t, f"PR {merged[0]} is merged", True)
        for g in [ph] + [m for m in members if len(m.id) == 3 and cl.is_template(m)]:
            kids = cl.children(g)
            if not g.closed and kids and all(k.closed for k in kids):
                hit(g, "every step under it is closed", True)

    return sorted(found.values(), key=lambda c: c.entry.id)


def _matches(key: str, text: str) -> bool:
    t = _norm(text)
    if key == "tests pass":
        return bool(re.search(r"\b(tests?|suite)\b.*\bpass", t))
    if key == "comments removed":
        return "comment" in t and bool(re.search(r"\b(removed|cleaned|cleanup|clean up)\b", t))
    if key == "pr merged":
        return bool(re.search(r"\bmerged\b", t)) and bool(re.search(r"\bpr\b|#\d", text.lower()))
    if key == "pr opened":
        return bool(re.search(r"\b(opened|open)\b.*\bpr\b|\bpr\b.*\bopened\b", t))
    if key in ("code review", "security review"):
        return t.startswith(key)
    return t.startswith(_norm(key))


def strong(cands: List[Candidate]) -> List[Candidate]:
    return [c for c in cands if c.strong]


def apply(cl: Checklist, cands: List[Candidate], picks: List[int]):
    """Tick the picked candidates (1-based numbers of `cands`), deepest first so a group closes after
    its steps; then every phase group and phase whose steps are now all closed.
    Returns (ticked [(key, evidence)], skipped [(key, reason)])."""
    chosen = [cands[n - 1] for n in picks]
    todo = sorted(chosen, key=lambda c: (-len(c.entry.id), c.entry.id))
    ticked, skipped = [], {}
    progress = True
    while todo and progress:
        progress = False
        for c in list(todo):
            if not c.applicable:
                skipped[c.entry.key] = c.hint or "can't be ticked from here"
                todo.remove(c)
                continue
            try:
                cl.close(c.entry.key, evidence=c.evidence)
            except Exception as err:  # noqa: BLE001 — reported per entry
                skipped[c.entry.key] = str(err)
                continue
            skipped.pop(c.entry.key, None)
            ticked.append((c.entry.key, c.evidence))
            todo.remove(c)
            progress = True
    changed = True
    while changed:
        changed = False
        for ph in cl.phases():
            for g in sorted([m for m in cl.children(ph) if len(m.id) == 3 and cl.is_template(m)] + [ph],
                            key=lambda e: -len(e.id)):
                kids = cl.children(g)
                if not g.closed and kids and all(k.closed for k in kids):
                    cl.close(g.key)
                    ticked.append((g.key, "every step under it is closed"))
                    changed = True
    return ticked, sorted(skipped.items())


def parse_picks(text: str, count: int) -> List[int]:
    if text.strip().lower() == "all":
        return list(range(1, count + 1))
    picks = []
    for part in re.split(r"[,\s]+", text.strip()):
        if not part:
            continue
        if not part.isdigit() or not 1 <= int(part) <= count:
            raise ValueError(f"{part!r} isn't a candidate number (1–{count})")
        picks.append(int(part))
    return list(dict.fromkeys(picks))
