"""Run: python3 -m unittest discover -s plugins/sprint/tests"""
import contextlib
import subprocess
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sprint as cli  # noqa: E402
from sprintlib import connectors  # noqa: E402
from sprintlib import drift  # noqa: E402
from sprintlib.checklist import Checklist, ChecklistError, record_word, render_view  # noqa: E402
from sprintlib.item import FormatError, Item, parse, render  # noqa: E402

SAMPLE = """# PROJ-1 — Fix the thing

<!-- Managed by the sprint plugin (format v1). Edit the sections freely; keep the field table and the section headings. -->

| Field | Value |
|---|---|
| Link | https://acme.atlassian.net/browse/PROJ-1 |
| Type | Bug |
| Local status | In progress |
| Where it stopped | a \\| pipe |

## Summary

Two lines
of summary.

## Plan

## Decisions

## Log

- 2026-12-01 10:00 — Started.

## Notes

Kept verbatim.
"""


def run(*args):
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        try:
            cli.main(list(args))
            code = 0
        except SystemExit as e:
            code = e.code or 0
    return code, buf.getvalue(), err.getvalue()


class ItemFormat(unittest.TestCase):
    def test_round_trip(self):
        item = parse(SAMPLE)
        self.assertEqual(item.id, "PROJ-1")
        self.assertEqual(item.title, "Fix the thing")
        self.assertEqual(item.get("Type"), "Bug")
        self.assertEqual(item.sections["Summary"], "Two lines\nof summary.")
        self.assertEqual(item.extra, ["## Notes\n\nKept verbatim."])
        again = parse(render(item))
        self.assertEqual(again.to_dict(), item.to_dict())
        self.assertIn("## Notes\n\nKept verbatim.", render(item))

    def test_unknown_field_and_status(self):
        item = parse(SAMPLE)
        with self.assertRaises(FormatError):
            item.set("Colour", "red")
        with self.assertRaises(FormatError):
            item.set("Local status", "Doing")

    def test_bad_heading(self):
        with self.assertRaises(FormatError):
            parse("no heading")

    def test_pipes_escaped(self):
        item = Item(id="PROJ-2", title="t")
        item.set("Next step", "a | b\nc")
        self.assertIn("| Next step | a \\| b c |", render(item))


class ChecklistModel(unittest.TestCase):
    def seeded(self):
        cl = Checklist()
        cl.seed("ticket", "Jira")
        return cl

    def test_defaults_and_numbering(self):
        cl = self.seeded()
        self.assertEqual([e.key for e in cl.entries],
                         ["1.1", "1.2", "1.3", "2.1000", "2.1001", "4.1000", "4.1001", "4.1002", "4.1003",
                          "4.1004", "4.1005", "5.1000", "5.1001", "5.1002", "5.1003", "5.1004", "5.1005"])
        self.assertEqual(cl.add("5", "Tell Sam").key, "5.1")  # before the pinned defaults
        self.assertEqual(cl.add("1", "Read the design").key, "1.4")
        self.assertEqual(cl.add("1.3", "Where is the PR policy?", flag=True).key, "1.3.1")
        self.assertEqual(cl.add("1.3.1", "Ask Alex").key, "1.3.1.1")
        keys = [e.key for e in cl.entries]
        self.assertLess(keys.index("5.1"), keys.index("5.1000"))
        self.assertLess(keys.index("1.3.1"), keys.index("1.4"))
        with self.assertRaises(ChecklistError):
            cl.add("6", "no such section")
        with self.assertRaises(ChecklistError):
            cl.add("3.7", "no such parent")
        with self.assertRaises(ChecklistError):
            cl.add("3", "x", source="9.9")
        with self.assertRaises(ChecklistError):
            cl.seed("ticket", "Jira")

    def test_round_trip_and_render(self):
        cl = self.seeded()
        cl.add("1.3", "Where is the PR policy?", flag=True)
        cl.close("1.1")
        cl.close("5.1003", na=True)
        text = cl.render()
        self.assertIn("### 3. Phases\n### 4. Testing", text)  # empty sections keep their heading
        self.assertIn("  - [ ] 1.3.1 ⚠️ Where is the PR policy?", text)
        self.assertIn("- [x] 1.1 Read the ticket", text)
        self.assertIn("- [-] 5.1003 Jira status moved to on stage", text)
        again = Checklist.parse(text)
        self.assertEqual([e.to_dict() for e in again.entries], [e.to_dict() for e in cl.entries])

    def test_close_rules_and_progress(self):
        cl = self.seeded()
        cl.add("3", "Handle the empty state", source="4.1001")  # a plain entry still works
        cl.add("1.3", "Where is the PR policy?", flag=True)
        with self.assertRaisesRegex(ChecklistError, "3.1"):
            cl.close("4.1001")
        with self.assertRaisesRegex(ChecklistError, "1.3.1"):
            cl.close("1.3")
        self.assertEqual([e.key for e in cl.view()][0], "1.3.1")  # flagged first
        cl.close("3.1")
        cl.close("4.1001", note="code-review high + rules: 0 findings", commits={"api": "abc1234"})
        cl.close("1.3.1")
        cl.close("1.3")
        self.assertEqual(cl.flagged(), [])
        self.assertEqual(cl.progress(), {"total": 19, "done": 4, "open": 15, "waiting": 0, "percent": 21})
        self.assertEqual(cl.summary(), "19 items · 4 done · 15 left · 21%")
        self.assertEqual(len(cl.view(everything=True)), 19)
        cl.reopen("3.1")
        self.assertIn("3.1", [e.key for e in cl.open()])
        self.assertEqual(Checklist().summary(), "—")


class Phases(unittest.TestCase):
    def seeded(self, approve=True):
        cl = Checklist()
        cl.seed("ticket", "Jira")
        if approve:
            cl.close("2.1000", approval=True)
        return cl

    def test_plan_approval_gate(self):
        cl = self.seeded(approve=False)
        with self.assertRaisesRegex(ChecklistError, "approve"):
            cl.add_phase("Data model")
        with self.assertRaisesRegex(ChecklistError, "/sprint:approve"):
            cl.close("2.1000")
        cl.close("2.1000", approval=True)
        self.assertEqual(cl.add_phase("Data model", "api")[0].text, "Phase 1 (api): Data model")
        self.assertEqual(Checklist.phase_info(cl.get("3.1")), (1, "api", "Data model"))
        e, created = cl.add_testing_finding("Fix the date", "4.1004", "web")
        self.assertEqual((cl.get("3.2").text, created), ("Phase 2 (web): Testing", True))
        self.assertFalse(cl.add_testing_finding("Fix the time", "4.1004", "web")[1])
        self.assertTrue(cl.add_testing_finding("Fix the API", "4.1004", "api")[1])  # per repo
        self.assertEqual(cl.phase_line(), "Phase 1 0/8 · Phase 2 0/10 · Phase 3 0/9")  # fixes count

    def test_phase_groups_and_line(self):
        cl = self.seeded()
        made = cl.add_phase("Data model")
        self.assertEqual([e.key for e in made],
                         ["3.1", "3.1.1", "3.1.1.1", "3.1.2", "3.1.2.1", "3.1.2.2", "3.1.2.3",
                          "3.1.3", "3.1.3.1", "3.1.3.2", "3.1.3.3", "3.1.3.4"])
        self.assertEqual(made[0].text, "Phase 1: Data model")
        self.assertEqual([made[i].text for i in (1, 3, 7)], ["Building", "Testing", "Closing"])
        self.assertEqual(made[6].text, "Security review run; every finding fixed")
        self.assertEqual(cl.add_phase("API")[0].key, "3.2")
        cl.add("3", "Not a phase")  # a plain entry doesn't count as a phase
        self.assertEqual(cl.add_phase("UI")[0].text, "Phase 3: UI")
        # a finding inside phase 1: a fix in its Building, tied to the step
        fix = cl.add("3.1.1", "Escape the input", source="3.1.2.3")
        self.assertEqual(fix.key, "3.1.1.2")
        with self.assertRaisesRegex(ChecklistError, "3.1.1.2"):
            cl.close("3.1.2.3")
        for k in ["3.1.1.1", "3.1.1.2", "3.1.1", "3.1.2.1", "3.1.2.2", "3.1.2.3", "3.1.2",
                  "3.1.3.1", "3.1.3.2", "3.1.3.3", "3.1.3.4", "3.1.3", "3.1"]:
            if cl.get(k).review:
                cl.close(k, note="review high + rules: 0 findings", commits={"api": "abc1234"})
            else:
                cl.close(k)
        cl.close("3.2.1.1")
        self.assertEqual(cl.phase_line(), "Phase 1 ✅ · Phase 2 1/8 · Phase 3 0/8")
        with self.assertRaisesRegex(ChecklistError, "3.2.1"):
            cl.close("3.2")
        self.assertEqual(Checklist.parse(cl.render()).phase_line(), cl.phase_line())

    def test_global_testing_findings_go_to_a_testing_phase(self):
        cl = self.seeded()
        cl.add_phase("Data model")
        e, created = cl.add_testing_finding("Fix the date format", "4.1004")
        self.assertTrue(created)
        self.assertEqual(e.key, "3.2.1.2")  # after the phase's own "Built"
        self.assertEqual(cl.get("3.2").text, "Phase 2: Testing")
        e2, created = cl.add_testing_finding("Fix the empty state", "4.1005")
        self.assertFalse(created)
        self.assertEqual(e2.key, "3.2.1.3")
        with self.assertRaisesRegex(ChecklistError, "3.2.1.2"):
            cl.close("4.1004")
        with self.assertRaises(ChecklistError):
            cl.add_testing_finding("x", "3.1.2.1")  # not a section 4 entry

    def test_review_record(self):
        cl = self.seeded()
        cl.add_phase("Data model", "api")
        with self.assertRaisesRegex(ChecklistError, "--note"):
            cl.close("3.1.2.2")
        with self.assertRaisesRegex(ChecklistError, "--note"):
            cl.close("3.1.2.2", note="looked at it")  # no commit
        with self.assertRaisesRegex(ChecklistError, "repo=sha"):
            cl.close("3.1.2.2", note="x", commits={"api": "not-a-sha"})
        with self.assertRaisesRegex(ChecklistError, "mandatory"):
            cl.close("3.1.2.2", na=True)  # every review, code included, is never n/a
        e = cl.close("3.1.2.2", note="code-review high + rules (CLAUDE.md): 0 findings",
                     commits={"api": "653ada2"})
        self.assertEqual(e.record, {"note": "code-review high + rules (CLAUDE.md): 0 findings",
                                    "commits": {"api": "653ada2"}})
        again = Checklist.parse(cl.render()).get("3.1.2.2")
        self.assertEqual((again.record, again.base_text), (e.record, "Code review run; every finding fixed"))
        cl.reopen("3.1.2.2")
        self.assertEqual((cl.get("3.1.2.2").text, cl.get("3.1.2.2").record),
                         ("Code review run; every finding fixed", None))

    def test_stale_final_reviews(self):
        cl = self.seeded()
        cl.close("4.1001", note="code-review high", commits={"api": "aaaaaaa", "web": "bbbbbbb"})
        cl.close("4.1002", note="security-review", commits={"api": "aaaaaaa"})
        self.assertEqual(cl.stale_reviews({"api": "aaaaaaa111", "web": "bbbbbbb222"}), [cl.get("4.1002")])
        self.assertEqual([e.key for e in cl.stale_reviews({"api": "ccccccc"})], ["4.1001", "4.1002"])

    def test_closing_waits_for_the_requirements_review_and_testing(self):
        cl = self.seeded()
        with self.assertRaisesRegex(ChecklistError, "4.1000, 4.1001"):
            cl.close("5.1000")  # no approvals, merge or staging before the requirements review
        cl.close("4.1000")
        for k in ("4.1001", "4.1002"):
            cl.close(k, note="ran", commits={"api": "abc1234"})
        for k in ("4.1003", "4.1004", "4.1005"):
            cl.close(k)
        cl.close("5.1000")
        e, created = cl.add_testing_finding("Fix the staging redirect", "5.1002", "web")  # staging findings
        self.assertTrue(created)
        with self.assertRaises(ChecklistError):
            cl.add_testing_finding("x", "5.1003")

    def test_security_reviews_are_never_na(self):
        cl = self.seeded()
        cl.add_phase("Data model")
        for key in ("3.1.2.3", "4.1002"):
            with self.assertRaisesRegex(ChecklistError, "mandatory"):
                cl.close(key, na=True)
        cl.close("4.1005", na=True)  # other entries can be n/a


class FakeProbe(drift.Probe):
    def __init__(self, commits=None, prs=None):
        super().__init__([], network=True)
        self.c, self.p = commits or {}, prs or {}

    def commit(self, sha):
        return self.c.get(sha, "")

    def pr(self, ref):
        return self.p.get(ref, "")


class Drift(unittest.TestCase):
    def phased(self):
        cl = Checklist()
        cl.seed("ticket", "Jira")
        cl.close("2.1000", approval=True)
        cl.add_phase("Widget runner", "app")
        return cl

    def test_record_word(self):
        for text, word in [("Merged by Sam (#42) on 2026-01-02", "Merged"), ("Decided: option 2", "Decided"),
                           ("Round 2 verified: full suite", "verified"), ("Phase 1 branch: merged main", "merged"),
                           ("Live run: the example succeeded end to end", "succeeded"),
                           ("Built locally; 85 tests pass", "Built"), ("⚠️ Committed abc1234", "Committed")]:
            self.assertEqual(record_word(text), word, text)
        for text in ("Fix the login timeout", "Rebase api on main (3 behind)", "Add a test for X",
                     "Check the CI run"):
            self.assertEqual(record_word(text), "", text)

    def test_add_done_with_evidence_and_waiting(self):
        cl = self.phased()
        e = cl.add("3.1.1", "Runner wired in", source="3.1.2.2", done=True, evidence="abc1234")
        self.assertEqual((e.state, e.text), ("x", "Runner wired in — evidence: abc1234 (from 3.1.2.2)"))
        again = Checklist.parse(cl.render()).get(e.key)
        self.assertEqual((again.source, again.evidence, again.plain), ("3.1.2.2", "abc1234", "Runner wired in"))
        with self.assertRaises(ChecklistError):
            cl.add("3.1.2", "Code review round 3", done=True)  # reviews are ticked with a record
        for k in ("3.1.1.1", "3.1.2.1", "3.1.3.1", "3.1.3.2"):
            cl.close(k)
        for k in ("3.1.2.2", "3.1.2.3"):
            cl.close(k, note="ran", commits={"app": "abc1234"})
        cl.close("3.1.1"); cl.close("3.1.2")
        w = cl.wait("3.1.3.3", "PR review")
        self.assertEqual(w.text, "⏳ (on PR review) PR review comments resolved")
        self.assertEqual(cl.phase_line(), "Phase 1 7/9 (1 waiting)")  # the merge is open work
        cl.wait("3.1.3.4", "PR review")
        self.assertEqual(cl.phase_line(), "Phase 1 done, waiting on PR review")
        p = cl.progress()
        self.assertEqual((p["waiting"], p["open"]), (2, p["total"] - p["done"] - 2))
        self.assertIn(" · 2 waiting · ", cl.summary())
        cl.close("3.1.3.3")
        cl.wait("3.1.3.4", "merge")
        self.assertEqual(cl.phase_line(), "Phase 1 done, waiting on merge")
        self.assertEqual(cl.get("3.1.3.3").text, "PR review comments resolved")  # marker gone once done

    def test_duplicate_of_a_phase_step(self):
        cl = self.phased()
        self.assertEqual(cl.duplicate_of("3.1", "Built: widget runner").key, "3.1.1.1")
        self.assertEqual(cl.duplicate_of("3.1.2", "Tests pass: 85").key, "3.1.2.1")
        self.assertIsNone(cl.duplicate_of("3.1", "Escape the input"))
        cl.close("3.1.1.1")
        self.assertIsNone(cl.duplicate_of("3.1", "Built: again"))  # the step is already ticked

    def test_find_and_apply(self):
        cl = self.phased()
        # the repro: records added open, next to the phase's own steps
        cl.add("3.1", "Built: widget runner; committed abc1234 locally")       # 3.1.4
        cl.add("3.1", "Merged by Sam (#42) on 2026-01-02")                    # 3.1.5
        cl.add("3.1", "Decided: option 2 for the PR base")                    # 3.1.6
        cl.add("3.1", "Look at the slow query in f00ba47")                    # 3.1.7: work, weak
        cl.add("3.1", "Fix the empty state")                                  # 3.1.8: work
        cands = drift.find(cl, "- 2026-01-02 — option 2 for the PR base",
                           FakeProbe({"abc1234": "app", "f00ba47": "app"}, {"#42": "MERGED"}))
        got = {c.entry.key: c for c in cands}
        self.assertTrue(all(got[k].strong for k in ("3.1.4", "3.1.5", "3.1.6", "3.1.1.1")))
        self.assertIn("PR #42 is merged", got["3.1.5"].evidence)
        self.assertIn("already in ## Decisions", got["3.1.6"].evidence)
        self.assertIn("3.1.4 records it", got["3.1.1.1"].evidence)
        self.assertTrue(got["3.1.3.2"].strong and got["3.1.3.3"].strong and got["3.1.3.4"].strong)  # PR exists / merged
        self.assertFalse(got["3.1.7"].strong)
        self.assertNotIn("3.1.8", got)
        self.assertNotIn("3.1.2.1", got)  # no proof the tests ran
        picks = [n for n, c in enumerate(cands, 1) if c.strong]
        ticked, skipped = drift.apply(cl, cands, picks)
        keys = [k for k, _ in ticked]
        self.assertTrue({"3.1.4", "3.1.5", "3.1.6", "3.1.1.1", "3.1.1"} <= set(keys))
        self.assertEqual(skipped, [])
        self.assertIn("evidence: PR #42 is merged", cl.get("3.1.5").text)
        self.assertEqual(drift.strong(drift.find(cl, "", FakeProbe())), [])
        self.assertEqual(drift.parse_picks("1, 3", 3), [1, 3])
        with self.assertRaises(ValueError):
            drift.parse_picks("4", 3)

    def test_reviews_are_reported_not_ticked(self):
        cl = self.phased()
        cl.add("3.1.2", "Code review round 2 ran: 0 findings")
        cands = drift.find(cl, "", FakeProbe())
        rv = next(c for c in cands if c.entry.key == "3.1.2.2")
        self.assertFalse(rv.applicable)
        ticked, skipped = drift.apply(cl, cands, list(range(1, len(cands) + 1)))
        self.assertIn("3.1.2.2", dict(skipped))
        self.assertFalse(cl.get("3.1.2.2").closed)

    def test_view(self):
        cl = self.phased()
        cl.add_phase("Second")
        cl.add("1.1", "Where is the design?", flag=True)
        cl.close("3.1.1.1")
        out = "\n".join(render_view(cl))
        self.assertIn("### ⚠️ Needs you", out)
        self.assertIn("- [ ] `1.1.1` ⚠️ Where is the design?", out)
        self.assertIn("### 2. Planning · 1/2", out)
        self.assertIn("**Phase 1 (app): Widget runner** — 1/8", out)
        self.assertIn("`3.1.2.1` Testing › Automated tests pass", out)
        self.assertIn("**Phase 2: Second** — 0/8 · not started", out)
        self.assertNotIn("3.2.1.1", out)  # a later phase stays one line
        full = "\n".join(render_view(cl, everything=True))
        self.assertIn("    - [x] `3.1.1.1` Built", full)
        self.assertIn("3.2.1.1", full)


class Connectors(unittest.TestCase):
    def test_nouns_and_urls(self):
        jira, linear = connectors.get("jira"), connectors.get("linear")
        self.assertEqual((jira.noun, linear.noun), ("ticket", "issue"))
        self.assertEqual(jira.url({"site": "acme.atlassian.net"}, "PROJ-1"),
                         "https://acme.atlassian.net/browse/PROJ-1")
        self.assertEqual(linear.url({"workspace": "acme"}, "ENG-9"), "https://linear.app/acme/issue/ENG-9")
        self.assertIsNone(jira.url({}, "PROJ-1"))
        self.assertTrue(jira.valid_id("PROJ-1234"))
        self.assertFalse(jira.valid_id("tech 1"))
        with self.assertRaises(KeyError):
            connectors.get("trello")


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.env = mock.patch.dict(os.environ, {"SPRINT_NOW": "2026-12-02T09:30:00"})
        self.env.start()
        os.environ.pop("CLAUDE_CODE_SESSION_ID", None)  # restored by the patch

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def C(self, *args):
        return run("-C", self.root, *args)

    def setup_sprint(self):
        code, _, err = self.C("init", "jira", "--set", "site=acme.atlassian.net", "--set", "project=PROJ",
                              "--set", "board=12", "--worktree", "/w/{repo}-{id}")
        self.assertEqual(code, 0, err)
        code, _, err = self.C("sprint-new", "--name", "Sprint 42", "--start", "2026-12-01", "--end", "2026-12-15")
        self.assertEqual(code, 0, err)

    def test_init_requires_settings(self):
        code, _, err = self.C("init", "jira", "--set", "site=x")
        self.assertEqual(code, 1)
        self.assertIn("project, board", err)

    def test_reinit_keeps_folder_and_templates(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "Keep me")
        code, _, err = self.C("init", "jira", "--set", "site=acme.atlassian.net", "--set", "project=PROJ",
                              "--set", "board=13")
        self.assertEqual(code, 0, err)
        cfg = json.loads(self.C("config")[1])
        self.assertEqual((cfg["settings"]["board"], cfg["worktree"]), ("13", "/w/{repo}-{id}"))
        self.assertEqual(self.C("show", "PROJ-1")[0], 0)

    def test_pipes_in_fields_read_back_plain(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "t")
        self.C("log", "PROJ-1", "x", "--stopped", "a | b", "--status", "In progress")
        self.assertEqual(json.loads(self.C("show", "PROJ-1")[1])["fields"]["Where it stopped"], "a | b")
        self.assertIn("| a \\| b |", self.C("sessions")[1])

    def test_no_project(self):
        code, _, err = self.C("status")
        self.assertEqual(code, 1)
        self.assertIn("/sprint:connect", err)

    def test_full_flow(self):
        self.setup_sprint()
        code, _, err = self.C("add", "PROJ-1", "--title", "Fix the login timeout", "--type", "Bug",
                              "--tool-status", "Open", "--repo", "platform", "--summary", "Timeout too short.")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.C("add", "PROJ-2", "--title", "Second")[0], 0)
        code, _, err = self.C("add", "PROJ-1", "--title", "dup")
        self.assertEqual(code, 1)
        self.assertIn("already has a file", err)
        self.assertEqual(self.C("add", "bad id", "--title", "x")[0], 1)

        self.C("order", "PROJ-2")
        code, out, _ = self.C("sprint", "--json")
        self.assertEqual([i["id"] for i in json.loads(out)["items"]], ["PROJ-2", "PROJ-1"])

        code, out, err = self.C("log", "PROJ-1", "Plan", "agreed.", "--status", "In progress",
                                "--stopped", "plan agreed", "--next", "write the test")
        self.assertEqual(code, 0, err)
        self.C("decide", "PROJ-1", "Raise the timeout to 30s.")
        self.C("set", "PROJ-1", "--field", "PR=https://github.com/acme/platform/pull/15")
        item = json.loads(self.C("show", "PROJ-1")[1])
        self.assertEqual(item["fields"]["Local status"], "In progress")
        self.assertEqual(item["fields"]["Started"], "2026-12-02")
        self.assertEqual(item["fields"]["Link"], "https://acme.atlassian.net/browse/PROJ-1")
        self.assertIn("2026-12-02 09:30 — Plan agreed.", item["sections"]["Log"])
        self.assertIn("Decision: Raise the timeout", item["sections"]["Log"])
        self.assertIn("2026-12-02 — Raise the timeout", item["sections"]["Decisions"])

        status = (Path(self.root) / "sprints/2026-12-01/STATUS.md").read_text()
        self.assertIn('# Sprint "Sprint 42" — 2026-12-01 to 2026-12-15', status)
        self.assertIn("## Tickets (agreed order)", status)
        self.assertIn("| Jira status |", status)
        self.assertIn("- Where it stopped: plan agreed", status)
        self.assertIn("[#15](https://github.com/acme/platform/pull/15)", status)

        code, out, _ = self.C("sessions")
        self.assertIn("[PROJ-1](https://acme.atlassian.net/browse/PROJ-1)", out)
        self.assertIn("plan agreed", out)
        self.assertNotIn("PROJ-2", out)

        plan = json.loads(self.C("worktree", "PROJ-1", "--repo", "platform", "--slug", "login-timeout")[1])
        self.assertEqual(plan["worktree"], "/w/platform-PROJ-1")
        self.assertEqual(plan["branch"], "PROJ-1/login-timeout")

        code, _, err = self.C("set", "PROJ-1", "--field", "Local status=Done")
        self.assertEqual(code, 1)
        self.assertIn("open checklist entries", err)
        self.C("set", "PROJ-1", "--field", "Local status=Done", "--force")
        status = (Path(self.root) / "sprints/2026-12-01/STATUS.md").read_text()
        self.assertIn("## History", status)
        self.assertIn("| Done | 2026-12-02 |", status)
        self.assertEqual(self.C("sessions")[1].strip(), "No tickets in progress.")

    def U(self, *args):
        code, out, err = self.C("update", "PROJ-1", *args)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_update_flags_an_item_unassigned_from_the_person(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "Fix the login timeout", "--assignee", "Alex", "--tool-status", "Open")
        self.C("set", "PROJ-1", "--field", "Local status=In progress")
        # nothing changed: no changes, no log line
        log_before = json.loads(self.C("show", "PROJ-1")[1])["sections"]["Log"]
        r = self.U("--tool-status", "Open", "--assignee", "Alex", "--mine", "yes", "--in-sprint", "yes")
        self.assertEqual((r["changes"], r["attention"]), ([], ""))
        self.assertEqual(json.loads(self.C("show", "PROJ-1")[1])["sections"]["Log"], log_before)
        # unassigned in the tool, status unchanged
        r = self.U("--tool-status", "Open", "--assignee", "", "--mine", "no", "--in-sprint", "yes",
                   "--by", "Sam", "--at", "2026-12-02 10:15")
        self.assertEqual(r["attention"], "Unassigned from you on 2026-12-02 10:15 by Sam: pause or drop?")
        self.assertIn("Assignee: Alex → Unassigned on 2026-12-02 10:15 by Sam", r["changes"])
        item = json.loads(self.C("show", "PROJ-1")[1])
        self.assertEqual(item["fields"]["Assignee"], "Unassigned")
        self.assertIn("⚠️ Unassigned from you", item["sections"]["Log"])
        status = (Path(self.root) / "sprints/2026-12-01/STATUS.md").read_text()
        self.assertIn("## Needs attention", status)
        self.assertIn("⚠️ [PROJ-1](https://acme.atlassian.net/browse/PROJ-1) — Unassigned from you", status)
        self.assertIn("⚠️ Unassigned from you", self.C("sessions")[1])
        # the next sync (no who/when read again) keeps the flag as it was
        r = self.U("--tool-status", "Open", "--assignee", "", "--mine", "no", "--in-sprint", "yes")
        self.assertEqual((r["changes"], r["attention"]),
                         ([], "Unassigned from you on 2026-12-02 10:15 by Sam: pause or drop?"))
        # the person pauses it: the flag clears and stays clear
        self.C("set", "PROJ-1", "--field", "Local status=Paused")
        self.assertEqual(json.loads(self.C("show", "PROJ-1")[1])["fields"]["Attention"], "")
        r = self.U("--assignee", "", "--mine", "no", "--in-sprint", "yes")
        self.assertEqual(r["attention"], "")

    def test_update_reassigned_out_of_sprint_and_back(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "t", "--assignee", "Alex")
        r = self.U("--assignee", "Sam", "--mine", "no", "--in-sprint", "no", "--at", "2026-12-02")
        self.assertEqual(r["attention"], "Reassigned to Sam; Moved out of the sprint on 2026-12-02: pause or drop?")
        r = self.U("--assignee", "Alex", "--mine", "yes", "--in-sprint", "yes")
        self.assertEqual(r["attention"], "")
        self.assertIn("Attention cleared", r["changes"])
        self.assertIn("Assignee: Sam → Alex", r["changes"])

    def test_update_status_and_first_assignee_record(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "t", "--tool-status", "Open")  # a 0.1.0 file: no Assignee yet
        r = self.U("--tool-status", "In Progress", "--assignee", "Alex", "--mine", "yes", "--in-sprint", "yes",
                   "--priority", "High")
        self.assertEqual(r["changes"], ["Priority: — → High", "Jira status: Open → In Progress"])
        item = json.loads(self.C("show", "PROJ-1")[1])
        self.assertEqual(item["fields"]["Assignee"], "Alex")
        self.assertNotIn("Assignee:", item["sections"]["Log"])  # first record: no change to log
        self.assertIn("Jira status: Open → In Progress", item["sections"]["Log"])
        # an old file that is already someone else's gets flagged on its first sync
        self.C("add", "PROJ-2", "--title", "u")
        code, out, _ = self.C("update", "PROJ-2", "--assignee", "Sam", "--mine", "no", "--in-sprint", "yes")
        self.assertEqual(json.loads(out)["attention"], "Reassigned to Sam: pause or drop?")

    def test_questions(self):
        self.setup_sprint()
        self.C("question", "add", "Confirm", "drafts")
        self.assertIn("1. Confirm drafts", self.C("status")[1])
        self.C("question", "resolve", "1")
        self.assertIn("## Open questions\n\nNone.", self.C("status")[1])

    def test_carry_to_next_sprint(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "Carry me")
        self.C("set", "PROJ-1", "--field", "Local status=In progress")
        self.C("sprint-new", "--name", "Z", "--start", "2026-12-16")
        code, _, err = self.C("add", "PROJ-1", "--title", "again")
        self.assertIn("use `carry`", err)
        code, _, err = self.C("carry", "PROJ-1")
        self.assertEqual(code, 0, err)
        self.assertTrue((Path(self.root) / "sprints/2026-12-16/PROJ-1.md").exists())
        self.assertFalse((Path(self.root) / "sprints/2026-12-01/PROJ-1.md").exists())
        self.assertIn("Carried over from sprint 2026-12-01", json.loads(self.C("show", "PROJ-1")[1])["sections"]["Log"])

    def test_checklist_cli(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "Fix the login timeout")
        code, out, err = self.C("check", "add", "PROJ-1", "3", "Handle", "the", "empty", "state", "--from", "4.1001")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["entry"]["id"], "3.1")
        code, _, err = self.C("check", "done", "PROJ-1", "4.1001")
        self.assertEqual(code, 1)
        self.assertIn("3.1", err)
        self.C("check", "add", "PROJ-1", "1.1", "Design file missing", "--flag")
        self.C("check", "done", "PROJ-1", "3.1")
        code, out, _ = self.C("check", "done", "PROJ-1", "4.1001", "--note", "code-review high: 0 findings", "--commit", "api=abc1234")
        self.assertEqual(json.loads(out)["summary"], "19 items · 2 done · 17 left · 11%")
        item = json.loads(self.C("show", "PROJ-1")[1])
        self.assertIn("- [x] 4.1001", item["sections"]["Checklist"])
        self.assertIn("Checklist: ticked 4.1001", item["sections"]["Log"])
        # view: needs an id or a bound session
        code, _, err = self.C("checklist")
        self.assertEqual(code, 1)
        self.assertIn("isn't bound", err)
        self.C("bind", "PROJ-1", "--session", "s-1")
        code, out, _ = self.C("checklist", "--session", "s-1")
        self.assertIn("**PROJ-1 — Fix the login timeout**", out)
        self.assertIn("**11%** · 2 of 19 done · 17 left", out)
        lines = [l for l in out.splitlines() if l.startswith("- [")]
        self.assertEqual(lines[0], "- [ ] `1.1.1` ⚠️ Design file missing")
        self.assertNotIn("`4.1001`", out)
        self.assertIn("- [x] `4.1001`", self.C("checklist", "PROJ-1", "--all")[1])
        # counts and flags in the generated views
        self.C("set", "PROJ-1", "--field", "Local status=In progress")
        self.assertIn("| 2/19 · 11% · ⚠️ 1 |", self.C("sessions")[1])
        status = (Path(self.root) / "sprints/2026-12-01/STATUS.md").read_text()
        self.assertIn("- Checklist: 19 items · 2 done · 17 left · 11%", status)
        self.assertIn("1.1.1 — ⚠️ Design file missing", status)
        index = (Path(self.root) / "sprints/INDEX.md").read_text()
        self.assertIn("| 2026-12-02 | [PROJ-1](https://acme.atlassian.net/browse/PROJ-1) "
                      "[Fix the login timeout](2026-12-01/PROJ-1.md) | In progress | 2/19 · 11% |", index)

    def hook(self, payload):
        buf = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(payload)):
            with contextlib.redirect_stdout(buf):
                cli.main(["hook"])
        return buf.getvalue()

    def test_hook(self):
        self.assertEqual(self.hook(json.dumps({"session_id": "s", "cwd": self.root})), "")  # no project
        self.assertEqual(self.hook("not json"), "")
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "Fix the login timeout")
        self.assertEqual(self.hook(json.dumps({"session_id": "s", "cwd": self.root})), "")  # not bound
        p = Path(self.root) / "sprints/2026-12-01/PROJ-1.md"
        p.write_text(p.read_text().replace("## Requirements\n", "## Requirements\n\n1. Sessions last 30 minutes.\n"))
        self.C("check", "add", "PROJ-1", "3", "Remember-me checkbox", "--flag")
        self.C("bind", "PROJ-1", "--session", "s")
        out = json.loads(self.hook(json.dumps({"session_id": "s", "cwd": self.root,
                                               "hook_event_name": "UserPromptSubmit"})))
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("PROJ-1 — Fix the login timeout", ctx)
        self.assertIn("1. Sessions last 30 minutes.", ctx)
        self.assertIn("(none written yet: checklist 1.3)", ctx)
        self.assertIn("3.1 ⚠️ Remember-me checkbox", ctx)
        self.assertIn("one stacked PR per phase", ctx)
        self.assertIn("about 400 lines and 15 files", ctx)
        self.assertIn("only on the person's go", ctx)
        self.assertIn("The plan is NOT approved", ctx)
        # an unbound session inside the item's worktree gets it too
        wt = Path(self.root) / "wt"
        wt.mkdir()
        self.C("set", "PROJ-1", "--field", f"Worktree={wt}")
        out = self.hook(json.dumps({"session_id": "other", "cwd": str(wt / "src"),
                                    "hook_event_name": "SessionStart"}))
        self.assertIn("1. Sessions last 30 minutes.", out)
        # closed item: nothing
        self.C("set", "PROJ-1", "--field", "Local status=Dropped")
        self.assertEqual(self.hook(json.dumps({"session_id": "s", "cwd": self.root})), "")

    def test_old_files_without_checklist(self):
        self.setup_sprint()
        p = Path(self.root) / "sprints/2026-12-01/PROJ-9.md"
        p.write_text(SAMPLE.replace("PROJ-1", "PROJ-9"))
        code, _, err = self.C("set", "PROJ-9", "--field", "Local status=Done")  # no checklist: no gate
        self.assertEqual(code, 0, err)
        self.C("set", "PROJ-9", "--field", "Local status=In progress")
        self.assertIn("| — | ", self.C("sessions")[1])
        code, out, _ = self.C("check", "seed", "PROJ-9")
        self.assertEqual(json.loads(out)["progress"]["total"], 17)
        self.assertEqual(self.C("check", "seed", "PROJ-9")[0], 1)

    def test_statuses(self):
        self.setup_sprint()
        self.assertEqual(json.loads(self.C("statuses")[1]), {})
        self.assertEqual(json.loads(self.C("statuses", "--in-progress", "In  Development")[1]),
                         {"in_progress": "In Development"})
        cfg = json.loads((Path(self.root) / ".sprint.json").read_text())
        self.assertEqual(cfg["statuses"], {"in_progress": "In Development"})
        self.assertEqual(self.C("statuses", "--in-progress", " ")[0], 1)

    def test_phase_and_pr_config_cli(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "t")
        code, _, err = self.C("check", "phase", "PROJ-1", "Data", "model")
        self.assertEqual(code, 1)
        self.assertIn("approve", err)
        self.assertEqual(self.C("check", "done", "PROJ-1", "2.1000")[0], 1)
        code, out, err = self.C("approve", "PROJ-1", "--note", "two phases")
        self.assertEqual(code, 0, err)
        self.assertIn("Plan approved by the person", json.loads(self.C("show", "PROJ-1")[1])["sections"]["Decisions"])
        code, out, err = self.C("check", "phase", "PROJ-1", "Data", "model")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(json.loads(out)["steps"]), 11)
        self.C("bind", "PROJ-1", "--session", "s")
        self.assertIn("**Phase 1: Data model** — 0/8", self.C("checklist", "PROJ-1")[1])
        code, out, err = self.C("check", "finding", "PROJ-1", "Fix the button", "--from", "4.1005")
        self.assertEqual(code, 0, err)
        r = json.loads(out)
        self.assertEqual((r["entry"]["id"], r["new_phase"]), ("3.2.1.2", True))
        self.assertEqual(self.C("check", "finding", "PROJ-1", "x")[0], 1)  # --from required
        self.assertEqual(json.loads(self.C("pr-config")[1]),
                         {"stack": True, "max_lines": 400, "max_files": 15})
        self.assertEqual(json.loads(self.C("pr-config", "--max-lines", "300", "--stack", "no")[1]),
                         {"stack": False, "max_lines": 300, "max_files": 15})
        cfg = json.loads((Path(self.root) / ".sprint.json").read_text())
        self.assertEqual(cfg["pull_requests"], {"stack": False, "max_lines": 300})
        self.assertEqual(self.C("pr-config", "--max-files", "0")[0], 1)

    def test_size(self):
        import subprocess
        self.setup_sprint()
        repo = Path(self.root) / "repo"
        repo.mkdir()
        g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)
        g("init", "-q", "-b", "main")
        g("config", "user.email", "sam@example.com")
        g("config", "user.name", "Sam")
        (repo / "a.txt").write_text("one\n")
        g("add", "."); g("commit", "-qm", "base")
        g("checkout", "-qb", "phase-1")
        (repo / "a.txt").write_text("one\ntwo\nthree\n")
        g("commit", "-qam", "more")
        (repo / "b.txt").write_text("x\ny\n")  # untracked counts too
        self.C("pr-config", "--max-lines", "3")
        code, out, err = self.C("size", "--base", "main", "--path", str(repo))
        self.assertEqual(code, 0, err)
        r = json.loads(out)
        self.assertEqual((r["lines"], r["files"], r["within_limits"]), (4, 2, False))
        self.assertEqual(r["over"], ["4 lines > 3"])
        self.assertEqual(self.C("size", "--base", "nope", "--path", str(repo))[0], 1)

    def git_repo(self, name, branch="main"):
        import subprocess
        repo = Path(self.root) / name
        repo.mkdir()
        g = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)
        g("init", "-q", "-b", branch)
        g("config", "user.email", "sam@example.com")
        g("config", "user.name", "Sam")
        (repo / "a.txt").write_text("one\n")
        g("add", "."); g("commit", "-qm", "base")
        return repo, g

    def test_repos_fresh_env_and_cleanup_flag(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "Fix the login timeout")
        code, out, err = self.C("repo", "add", "PROJ-1", "--repo", "api", "--base", "main", "--slug", "login")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.C("repo", "add", "PROJ-1", "--repo", "web")[0], 1)  # --base required
        code, out, _ = self.C("repo", "add", "PROJ-1", "--repo", "web", "--base", "develop")
        rows = json.loads(out)["repos"]
        self.assertEqual([(r["repo"], r["worktree"], r["branch"], r["base"]) for r in rows],
                         [("api", "/w/api-PROJ-1", "PROJ-1/login", "main"),
                          ("web", "/w/web-PROJ-1", "PROJ-1/login", "develop")])  # one branch name
        item = json.loads(self.C("show", "PROJ-1")[1])
        self.assertIn("| web | /w/web-PROJ-1 | PROJ-1/login | develop |", item["sections"]["Repos"])
        self.assertEqual(item["fields"]["Repo"], "api")
        # a real worktree: freshness against its base
        repo, g = self.git_repo("apirepo")
        g("checkout", "-qb", "work")
        g("checkout", "-q", "main")
        (repo / "a.txt").write_text("two\n"); g("commit", "-qam", "upstream 1")
        (repo / "a.txt").write_text("three\n"); g("commit", "-qam", "upstream 2")
        g("checkout", "-q", "work")
        self.C("repo", "add", "PROJ-1", "--repo", "api", "--base", "main", "--worktree", str(repo))
        code, out, err = self.C("fresh", "PROJ-1", "--repo", "api", "--against", "main", "--no-fetch")
        self.assertEqual(code, 0, err)
        self.assertEqual((json.loads(out)[0]["behind"], json.loads(out)[0]["ahead"]), (2, 0))
        self.assertEqual(json.loads(self.C("fresh", "PROJ-1", "--repo", "web")[1])[0]["error"], "no worktree")
        # environments
        cfg = json.loads((Path(self.root) / ".sprint.json").read_text())
        cfg["environments"] = {"api": {"setup": ["make up {id} {branch}"], "teardown": "make down {id}"},
                               "web": {"setup": ["npm ci --prefix {worktree} {nope}"]}}
        (Path(self.root) / ".sprint.json").write_text(json.dumps(cfg))
        code, out, _ = self.C("env", "PROJ-1", "teardown", "--repo", "api")
        self.assertEqual(json.loads(out), [{"repo": "api", "commands": ["make down PROJ-1"]}])
        self.assertIn("make up PROJ-1 PROJ-1/login", self.C("env", "PROJ-1", "setup", "--repo", "api")[1])
        code, _, err = self.C("env", "PROJ-1", "setup", "--repo", "web")
        self.assertEqual(code, 1)
        self.assertIn("unknown placeholder", err)
        # merged with a worktree still on disk: flagged
        self.C("set", "PROJ-1", "--field", "Local status=In review")
        r = json.loads(self.C("update", "PROJ-1", "--merged", "yes")[1])
        self.assertIn("Every PR merged", r["changes"])
        self.assertIn("🧹 clean up", self.C("sessions")[1])
        status = (Path(self.root) / "sprints/2026-12-01/STATUS.md").read_text()
        self.assertIn("PRs merged on 2026-12-02; worktree still there (api): clean up (5.1004)", status)
        self.assertIn("- Worktree: web → /w/web-PROJ-1", status)
        self.C("repo", "drop", "PROJ-1", "--repo", "api")
        self.assertNotIn("clean up", self.C("sessions")[1])

    def test_review_cli(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "t")
        self.assertEqual(json.loads(self.C("review-config")[1]), {"level": "high", "rules": []})
        self.assertEqual(self.C("review-config", "--level", "huge")[0], 1)
        r = json.loads(self.C("review-config", "--level", "medium", "--add-rule", "policies/pr.md")[1])
        self.assertEqual(r, {"level": "medium", "rules": ["policies/pr.md"]})
        (Path(self.root) / "policies").mkdir()
        (Path(self.root) / "policies/pr.md").write_text("No comments.\n")
        repo, g = self.git_repo("apirepo")
        (repo / "CLAUDE.md").write_text("rules\n")
        (repo / ".ai").mkdir()
        (repo / ".ai/style.md").write_text("style\n")
        self.C("repo", "add", "PROJ-1", "--repo", "api", "--base", "main", "--worktree", str(repo))
        head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        ctx = json.loads(self.C("review-context", "PROJ-1")[1])
        self.assertEqual(ctx["skills"], ["/code-review medium", "/security-review"])
        self.assertEqual(ctx["repos"][0]["head"], head)
        self.assertEqual(ctx["repos"][0]["rule_files"], [str(repo / "CLAUDE.md"), str(repo / ".ai/style.md")])
        self.assertEqual(ctx["company_rules"], [{"path": str(Path(self.root).resolve() / "policies/pr.md"), "exists": True}])
        # final review: only on every repo's current HEAD
        code, _, err = self.C("check", "done", "PROJ-1", "4.1001", "--note", "code-review medium",
                              "--commit", "api=abc1234")
        self.assertEqual(code, 1)
        self.assertIn("latest commit", err)
        code, _, err = self.C("check", "done", "PROJ-1", "4.1001", "--note", "code-review medium + rules: 0",
                              "--commit", f"api={head[:7]}")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(self.C("reviews", "PROJ-1")[1])["stale"], [])
        (repo / "a.txt").write_text("later\n"); g("commit", "-qam", "later")
        self.assertEqual(json.loads(self.C("reviews", "PROJ-1")[1]), {"stale": ["4.1001"], "reopened": False})
        self.assertTrue(json.loads(self.C("reviews", "PROJ-1", "--reopen")[1])["reopened"])
        item = json.loads(self.C("show", "PROJ-1")[1])
        self.assertIn("- [ ] 4.1001 Final code review of the whole change\n", item["sections"]["Checklist"])
        self.assertIn("reopened 4.1001 (a commit landed after the review)", item["sections"]["Log"])

    def test_drift_cli(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "t")
        self.C("approve", "PROJ-1")
        self.C("check", "phase", "PROJ-1", "Widget runner", "--repo", "app")
        code, _, err = self.C("check", "add", "PROJ-1", "3.1", "Merged by Sam (#42) on 2026-01-02")
        self.assertEqual(code, 1)
        self.assertIn("--done", err)
        code, out, err = self.C("check", "add", "PROJ-1", "3.1", "Merged by Sam (#42)", "--done",
                                "--evidence", "#42")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["entry"]["state"], "done")
        code, out, err = self.C("check", "add", "PROJ-1", "3.1.1", "Built: the runner", "--open")
        self.assertIn("repeats the phase's own step 3.1.1.1", json.loads(out)["warning"])
        # the drift shows in the hook, blocks log, and reconcile ticks it
        self.C("bind", "PROJ-1", "--session", "s")
        ctx = self.hook(json.dumps({"session_id": "s", "cwd": self.root}))
        self.assertIn("look finished but are open (3.1.1.1, 3.1.1.2, 3.1.3.4)", ctx)
        code, _, err = self.C("log", "PROJ-1", "Stopped", "--stopped", "x")
        self.assertEqual(code, 1)
        self.assertIn("check reconcile PROJ-1", err)
        self.assertEqual(self.C("log", "PROJ-1", "Stopped", "--ack-open")[0], 0)
        cands = json.loads(self.C("check", "reconcile", "PROJ-1", "--offline")[1])["candidates"]
        self.assertEqual([c["id"] for c in cands], ["3.1.1.1", "3.1.1.2", "3.1.3.4"])
        r = json.loads(self.C("check", "reconcile", "PROJ-1", "--offline", "--apply", "all")[1])
        self.assertEqual([t["id"] for t in r["ticked"]], ["3.1.1.1", "3.1.1.2", "3.1.3.4", "3.1.1"])
        self.assertEqual(self.C("log", "PROJ-1", "Stopped")[0], 0)
        # waiting
        r = json.loads(self.C("check", "wait", "PROJ-1", "3.1.3.3", "--on", "PR review")[1])
        self.assertEqual(r["entry"]["waiting"], "PR review")
        out = self.C("checklist", "PROJ-1")[1]
        self.assertIn("⏳ 1 waiting", out)
        self.assertIn("· ⏳ waiting on PR review", out)
        self.C("check", "unwait", "PROJ-1", "3.1.3.3")
        self.assertNotIn("waiting", self.C("checklist", "PROJ-1")[1])

    def test_story_points(self):
        self.setup_sprint()
        self.C("add", "PROJ-1", "--title", "No points here")
        self.assertNotIn("Story points", json.loads(self.C("show", "PROJ-1")[1])["sections"]["Checklist"])
        self.assertEqual(self.C("points", "PROJ-1", "estimate", "3")[0], 1)  # no strategy: refused
        r = json.loads(self.C("points-config", "--enable", "--estimate-field", "customfield_1",
                              "--actual-field", "customfield_2", "--scale", "1,2,3,5,8,13,21",
                              "--meaning", "5=half a day to a day", "--split-from", "21",
                              "--guidance", "Points measure difficulty")[1])
        self.assertEqual((r["enabled"], r["scale"][-1], r["meanings"], r["split_from"]),
                         (True, 21, {"5": "half a day to a day"}, 21))
        self.C("add", "PROJ-2", "--title", "With points")
        cl = json.loads(self.C("show", "PROJ-2")[1])["sections"]["Checklist"]
        self.assertIn("  - [ ] 2.1000.1 Story points estimated (or skipped by the person)", cl)
        self.assertIn("  - [ ] 5.1005.1 Story points reviewed", cl)
        # approval waits for the answer; the hook asks for it
        code, _, err = self.C("approve", "PROJ-2")
        self.assertEqual(code, 1)
        self.assertIn("story points aren't answered yet (2.1000.1)", err)
        self.C("bind", "PROJ-2", "--session", "s")
        self.assertIn("Story points (2.1000.1, before the plan is approved)",
                      self.hook(json.dumps({"session_id": "s", "cwd": self.root})))
        self.assertEqual(self.C("points", "PROJ-2", "estimate", "4")[0], 1)  # not on the scale
        r = json.loads(self.C("points", "PROJ-2", "estimate", "5", "--reason", "two endpoints and a migration")[1])
        self.assertEqual(r["write"], {"field": "customfield_1", "value": "5"})
        self.assertEqual(self.C("approve", "PROJ-2")[0], 0)
        item = json.loads(self.C("show", "PROJ-2")[1])
        self.assertEqual(item["fields"]["Points"], "5")
        self.assertIn("- [x] 2.1000.1 Story points estimated (or skipped by the person) — evidence: 5: two "
                      "endpoints and a migration", item["sections"]["Checklist"])
        # final: two fields → the second; one field → kept unless overwrite
        self.assertEqual(json.loads(self.C("points", "PROJ-2", "final", "8")[1])["write"],
                         {"field": "customfield_2", "value": "8"})
        self.C("points-config", "--actual-field", "none")
        r = json.loads(self.C("points", "PROJ-2", "final", "8")[1])
        self.assertEqual((r["write"], r["kept_estimate"]), ({}, True))
        self.C("points-config", "--overwrite", "yes")
        self.assertEqual(json.loads(self.C("points", "PROJ-2", "final", "8")[1])["write"]["field"], "customfield_1")
        self.assertEqual(json.loads(self.C("points", "PROJ-2", "final", "skip")[1])["write"], {})
        # turning it off: open points entries of active items become n/a
        self.C("add", "PROJ-3", "--title", "Started with points")
        self.C("set", "PROJ-3", "--field", "Local status=In progress")
        r = json.loads(self.C("points-config", "--disable")[1])
        self.assertEqual((r["enabled"], r["marked_na"]), (False, ["PROJ-3 2.1000.1", "PROJ-3 5.1005.1"]))
        self.assertEqual(self.C("approve", "PROJ-3")[0], 0)
        self.C("add", "PROJ-4", "--title", "After turning it off")
        self.assertNotIn("Story points", json.loads(self.C("show", "PROJ-4")[1])["sections"]["Checklist"])

    def test_not_started_list(self):
        self.setup_sprint()
        rows = [{"id": "PROJ-5", "title": "Fix the export", "type": "Bug", "priority": "Low"},
                {"id": "PROJ-6", "title": "Add search", "type": "Story", "priority": ""},
                {"id": "PROJ-7", "title": "Crash on save", "type": "Bug", "priority": "Highest"},
                {"id": "PROJ-8", "title": "New report", "type": "Story", "priority": "Medium"},
                {"id": "PROJ-9", "title": "Odd one", "type": "Task", "priority": "None"}]
        def queue(*extra):
            with mock.patch("sys.stdin", io.StringIO(json.dumps(rows))):
                return self.C("queue", *extra)
        code, out, err = queue("--json")
        self.assertEqual(code, 0, err)
        self.assertEqual([r["id"] for r in json.loads(out)], ["PROJ-7", "PROJ-8", "PROJ-5", "PROJ-6", "PROJ-9"])
        # items without a priority sort as Medium, in board order with the Medium ones
        self.assertEqual(json.loads(self.C("priority-config", "--unset-as", "medium")[1]),
                         {"order": ["Highest", "High", "Medium", "Low", "Lowest"], "unset_as": "Medium"})
        self.assertEqual(self.C("priority-config", "--unset-as", "Huge")[0], 1)
        code, out, _ = queue()
        lines = [l for l in out.splitlines() if l.startswith("| ") and not l.startswith("| #")]
        self.assertEqual([l.split(" | ")[2].split("]")[0].strip("[") for l in lines],
                         ["PROJ-7", "PROJ-6", "PROJ-8", "PROJ-9", "PROJ-5"])
        self.assertIn("| 2 | Not set | [PROJ-6](https://acme.atlassian.net/browse/PROJ-6) | Story | Add search |", out)
        self.assertNotIn("Points", out)
        self.assertEqual(json.loads(self.C("queue-row", "2")[1])["id"], "PROJ-6")
        self.assertEqual(self.C("queue-row", "9")[0], 1)
        self.C("points-config", "--enable", "--scale", "1,2,3")
        rows[0]["points"] = 3
        out = queue()[1]
        self.assertIn("| Points |", out)
        self.assertIn("| Fix the export | 3 |", out)
        rows.clear()
        self.assertIn("No not-started tickets of yours in the current sprint.", queue()[1])

    def test_linear_nouns(self):
        self.C("init", "linear", "--set", "workspace=acme", "--set", "team=ENG")
        self.C("sprint-new", "--name", "Cycle 4", "--start", "2026-12-01")
        self.C("add", "ENG-3", "--title", "Issue")
        status = self.C("status")[1]
        self.assertIn('# Cycle "Cycle 4"', status)
        self.assertIn("## Issues (agreed order)", status)
        self.assertIn("[ENG-3](https://linear.app/acme/issue/ENG-3)", status)


if __name__ == "__main__":
    unittest.main()
