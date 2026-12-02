"""Run: python3 -m unittest discover -s plugins/sprint/tests"""
import contextlib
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

        self.C("set", "PROJ-1", "--field", "Local status=Done")
        status = (Path(self.root) / "sprints/2026-12-01/STATUS.md").read_text()
        self.assertIn("## History", status)
        self.assertIn("| Done | 2026-12-02 |", status)
        self.assertEqual(self.C("sessions")[1].strip(), "No tickets in progress.")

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
