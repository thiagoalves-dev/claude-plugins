"""Run: python3 -m unittest discover -s plugins/todo/tests"""
import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import todo as cli  # noqa: E402
from todolib import integrations as integ  # noqa: E402
from todolib.model import FormatError, parse, render  # noqa: E402

SAMPLE = """# To-do

<!-- Managed by the todo plugin (format v1). Edit freely, but keep the item line format. -->

## Open

- [ ] #2 🔴 **Call the bank** 📅 2026-11-28 📌 `trello:abc123`
  Phone only: (555) 010-0100.
    Deeper note keeps its indent.
  - [ ] #2.1 **Close the old card** 📅 2026-11-30
    Sub detail.
  - [x] #2.2 **Cancel the trial** ✅ 2026-11-20
    - [ ] #2.2.1 🔴 **Third level** 📅 2026-12-01
      Third-level detail.
- [ ] #4 **Find an accountant**

## Waiting

- [ ] #5 🟢 **Tax letter** ⏳ accountant — trigger: accountant found

## Done

- [x] #1 **Open a savings account** ✅ 2026-09-20
"""


def run(*args):
    buf, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        try:
            cli.main(list(args))
        except SystemExit as e:
            code = e.code or 0
    text = buf.getvalue()
    try:
        data = json.loads(text) if text.strip().startswith(("{", "[")) else text
    except json.JSONDecodeError:
        data = text
    return code, data, err.getvalue()


class ModelTest(unittest.TestCase):
    def test_round_trip(self):
        self.assertEqual(render(parse(SAMPLE)), SAMPLE)

    def test_fields(self):
        t = parse(SAMPLE)
        it = t.find("2")
        self.assertEqual((it.priority, it.due, it.pinned, it.source), ("high", "2026-11-28", True, "trello:abc123"))
        self.assertEqual(it.details, ["Phone only: (555) 010-0100.", "  Deeper note keeps its indent."])
        self.assertEqual([c.id for c in it.children], ["2.1", "2.2"])
        self.assertTrue(t.find("2.2").done)
        self.assertEqual(t.find("2.1").details, ["Sub detail."])
        deep = t.find("2.2.1")
        self.assertEqual((deep.priority, deep.due, deep.details), ("high", "2026-12-01", ["Third-level detail."]))
        self.assertEqual(t.parent_of("2.2.1").id, "2.2")
        self.assertEqual(t.next_id(t.find("2.2")), "2.2.2")
        w = t.find("5")
        self.assertEqual((w.status, w.waiting), ("waiting", "accountant — trigger: accountant found"))
        self.assertEqual(t.find("1").status, "done")
        self.assertEqual(t.next_id(), "6")
        self.assertEqual(t.next_id(it), "2.3")

    def test_titles_with_bold_and_italics(self):
        text = ("## Open\n\n- [ ] #1 **Repo for MD files → **Notes** ✓** 📅 2026-12-01\n"
                "- [ ] #2 **Apryse changes *(Fathom recording)***\n"
                "- [ ] #3 **Fix `Foo::bar` and `a:b`** `linear:ENG-1`\n")
        t = parse(text)
        self.assertEqual(t.find("1").title, "Repo for MD files → **Notes** ✓")
        self.assertEqual(t.find("1").due, "2026-12-01")
        self.assertEqual(t.find("2").title, "Apryse changes *(Fathom recording)*")
        self.assertEqual((t.find("3").title, t.find("3").source), ("Fix `Foo::bar` and `a:b`", "linear:ENG-1"))
        self.assertEqual(render(t), "# To-do\n\n<!-- Managed by the todo plugin (format v1). Edit freely, but keep the item line format. -->\n\n" + text + "\n## Waiting\n\n## Done\n")

    def test_rejects_unknown_section(self):
        with self.assertRaises(FormatError):
            parse("# x\n\n## Someday\n")

    def test_rejects_duplicate_ids(self):
        with self.assertRaises(FormatError):
            parse("## Open\n\n- [ ] #1 **a**\n- [ ] #1 **b**\n")

    def test_rejects_stray_text(self):
        with self.assertRaises(FormatError):
            parse("## Open\n\nloose text\n")

    def test_checked_open_item_becomes_done(self):
        t = parse("## Open\n\n- [x] #1 **a** ✅ 2026-01-01\n")
        self.assertEqual(t.find("1").status, "done")
        self.assertIn("## Done\n\n- [x] #1", render(t))


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.getcwd()
        os.chdir(self.tmp.name)
        os.environ["TODO_TODAY"] = "2026-11-24"
        run("init", "--file", "lists/todo.md")

    def tearDown(self):
        os.chdir(self.old)
        os.environ.pop("TODO_TODAY", None)
        self.tmp.cleanup()

    def items(self):
        return run("list", "--json")[1]["items"]

    def test_no_project(self):
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            code, _, err = run("list")
            self.assertEqual(code, 2)
            self.assertIn("/todo:connect", err)
            os.chdir(self.tmp.name)

    def test_add_and_default_order(self):
        run("add", "--title", "No priority")
        run("add", "--title", "Low later", "--priority", "low", "--due", "2026-12-20")
        run("add", "--title", "High", "--priority", "high")
        run("add", "--title", "Overdue", "--due", "2026-11-20")
        run("add", "--title", "Pinned", "--pin")
        run("add", "--title", "Medium soon", "--priority", "medium", "--due", "2026-11-26")
        self.assertEqual([i["title"] for i in self.items()],
                         ["Pinned", "Overdue", "High", "Medium soon", "Low later", "No priority"])

    def test_due_and_priority_optional_and_clearable(self):
        _, d, _ = run("add", "--title", "X", "--priority", "high", "--due", "2026-12-01")
        run("set", d["added"], "--priority", "none", "--due", "none")
        it = self.items()[0]
        self.assertEqual((it["priority"], it["due"]), (None, None))

    def test_bad_input(self):
        self.assertEqual(run("add", "--title", "X", "--due", "tomorrow")[0], 1)
        self.assertEqual(run("add", "--title", "X", "--priority", "urgent")[0], 1)
        self.assertEqual(run("done", "99")[0], 1)

    def test_sub_items_done_wait_drop(self):
        _, d, _ = run("add", "--title", "Parent")
        pid = d["added"]
        _, s, _ = run("add", "--title", "Child", "--parent", pid)
        self.assertEqual(s["added"], f"{pid}.1")
        _, g, _ = run("add", "--title", "Grandchild", "--parent", s["added"])
        self.assertEqual(g["added"], f"{pid}.1.1")
        self.assertIn("|   ↳ Grandchild |", run("list")[1])
        run("done", s["added"])
        self.assertNotIn("Child", run("list")[1])
        run("wait", pid, "--reason", "Bank reply")
        self.assertEqual(self.items()[0]["status"], "waiting")
        self.assertIn("⏳ Parent — Bank reply", run("list")[1])
        run("unwait", pid)
        run("done", pid)
        self.assertEqual(self.items(), [])
        self.assertEqual(run("list", "--json", "--all")[1]["items"][0]["completed"], "2026-11-24")
        run("reopen", pid)
        run("drop", pid)
        self.assertEqual(run("list", "--json", "--all")[1]["items"], [])

    def test_wait_sets_a_chase_date(self):
        a = run("add", "--title", "Bank reply")[1]["added"]
        _, w, _ = run("wait", a, "--reason", "Rudy")
        self.assertEqual(w["chase"], "2026-11-29")  # today (11-24) + 5 days
        b = run("add", "--title", "Insurance", "--due", "2026-12-04")[1]["added"]
        self.assertEqual(run("wait", b, "--reason", "IMCovered")[1]["chase"], "2026-12-04")  # future due kept
        self.assertEqual(run("wait", b, "--reason", "IMCovered", "--until", "2026-12-09")[1]["chase"], "2026-12-09")
        self.assertEqual(run("wait", b, "--reason", "x", "--until", "2026-11-24")[0], 1)  # not after today
        c = run("add", "--title", "Form", "--waiting", "Clerk")[1]["item"]
        self.assertEqual(c["due"], "2026-11-29")

    def test_waiting_rows_always_last_and_never_row_one(self):
        w = run("add", "--title", "Waiting thing", "--priority", "high")[1]["added"]
        run("wait", w, "--reason", "Bank")
        run("add", "--title", "Open thing", "--priority", "low")
        cfg = Path(".todo.json"); c = json.loads(cfg.read_text()); c["show_waiting_first"] = True
        cfg.write_text(json.dumps(c))  # old setting is ignored now
        table = run("list")[1]
        self.assertLess(table.index("Open thing"), table.index("Waiting thing"))
        self.assertEqual(run("row", "1")[1]["title"], "Open thing")

    def test_waiting_item_resurfaces_on_its_chase_date(self):
        w = run("add", "--title", "Bank reply")[1]["added"]
        run("wait", w, "--reason", "Rudy call")
        self.assertEqual(run("order")[1]["resurfaced"], [])
        os.environ["TODO_TODAY"] = "2026-11-29"
        self.assertEqual(run("order")[1]["resurfaced"], [w])
        it = self.items()[0]
        self.assertEqual((it["status"], it["waiting"]), ("open", None))
        self.assertIn("2026-11-29: chase date reached, was waiting on: Rudy call", it["details"])
        self.assertIn("⚠️", run("list")[1])  # comes up as overdue

    def test_snooze_pushes_the_due_date(self):
        a = run("add", "--title", "Doorbell", "--due", "2026-11-20")[1]["added"]  # overdue
        self.assertEqual(run("snooze", a)[1]["due"], "2026-11-29")  # from today
        self.assertEqual(run("snooze", a, "--days", "3")[1]["due"], "2026-12-02")  # from the due date
        b = run("add", "--title", "No date")[1]["added"]
        self.assertEqual(run("snooze", b, "--days", "2")[1]["due"], "2026-11-26")
        self.assertEqual(run("snooze", b, "--days", "0")[0], 1)

    def test_reorder(self):
        ids = [run("add", "--title", t)[1]["added"] for t in ("a", "b", "c")]
        run("reorder", ids[2], ids[0])
        self.assertEqual([i["title"] for i in self.items()], ["c", "a", "b"])
        self.assertEqual(run("reorder", "42")[0], 1)

    def test_table(self):
        run("add", "--title", "Pay | bill", "--priority", "high", "--due", "2026-11-24", "--source", "trello:x1")
        table = run("list")[1]
        self.assertIn("| 1 | 🔴 | ⚠️ 11-24 | Pay \\| bill | Trello |", table)

    def test_row_numbers(self):
        a = run("add", "--title", "Later", "--due", "2026-12-20")[1]["added"]
        b = run("add", "--title", "Sooner", "--due", "2026-12-01")[1]
        self.assertEqual(b["row"], "1")  # numbered in display order, not by id
        run("add", "--title", "Child", "--parent", a)
        done = run("add", "--title", "Done child", "--parent", a)[1]["added"]
        run("done", done)
        kid = run("add", "--title", "Kid two", "--parent", a)[1]["added"]
        table = run("list")[1]
        self.assertIn("| 1 |  | 12-01 | Sooner |", table)
        self.assertIn("| 2 |  | 12-20 | Later |", table)
        self.assertIn("| 2.1 |  |  | ↳ Child |", table)
        self.assertIn("| 2.2 |  |  | ↳ Kid two |", table)  # hidden done child takes no number
        self.assertEqual(run("row", "#2.2")[1]["id"], kid)
        self.assertEqual(run("row", "2")[1]["id"], a)
        # rows keep meaning what was shown until the next table, even after changes
        run("add", "--title", "Now", "--due", "2026-11-01")
        self.assertEqual(run("row", "1")[1]["title"], "Sooner")
        self.assertIn("no row 9", run("row", "9")[2])
        run("drop", b["added"])
        self.assertIn("isn't on the list", run("row", "1")[2])
        run("list")
        self.assertEqual(run("row", "1")[1]["title"], "Now")

    def test_quiet_prints_one_line(self):
        code, data, _ = run("-q", "add", "--title", "Pay the bill", "--due", "2026-12-01")
        self.assertEqual((code, data), (0, "added #1 · row 1\n"))
        self.assertEqual(run("-q", "set", "1", "--priority", "high")[1], "updated #1\n")
        self.assertEqual(run("-q", "wait", "1", "--reason", "Sam", "--until", "2026-12-02")[1],
                         "waiting #1 · chase 2026-12-02\n")
        self.assertEqual(run("-q", "done", "1")[1], "done #1\n")
        self.assertIsInstance(run("done", "1")[1], dict)  # without -q: JSON as before

    def test_refresh_and_next(self):
        lines = run("refresh")[1].splitlines()
        self.assertEqual(lines, ["refreshed · no script integrations", "row 1: the list is empty"])
        self.assertEqual(run("next")[1], "the list is empty\n")
        later = run("add", "--title", "Later", "--due", "2026-12-20")[1]["added"]
        run("add", "--title", "Sooner", "--priority", "high", "--due", "2026-11-20", "--detail", "Call first",
            "--source", "trello:x1")
        run("add", "--title", "Kid", "--parent", later)
        self.assertEqual(run("refresh")[1].splitlines()[-1], "row 1: Sooner (id 2)")
        self.assertEqual(run("row", "1")[1]["title"], "Sooner")  # refresh records the row numbers
        self.assertEqual(run("next")[1].splitlines(),
                         ["#1 · 🔴 · due ⚠️ 11-20 · id 2", "Sooner", "source: trello:x1", "- Call first"])
        self.assertIn("  ↳ Kid (id 1.1)", run("next", "2")[1])
        self.assertEqual(run("next", "9")[1], "no row 9\n")
        res = run("refresh", "--json")[1]
        self.assertEqual((res["row1"]["id"], res["collect"]), ("2", []))
        for i in ("1", "2"):
            run("wait", i, "--reason", "Alex", "--until", "2026-12-25")
        self.assertEqual(run("next")[1], "nothing open: every item is waiting\n")
        self.assertIn("row 1: nothing open", run("refresh")[1])

    def test_booked_items_are_passed_over_until_their_day(self):
        a = run("add", "--title", "Pet insurance", "--priority", "high", "--due", "2026-11-26")[1]["added"]
        run("add", "--title", "Call Sam", "--priority", "low")
        self.assertEqual(run("-q", "set", a, "--booked", "2026-11-26")[1], "updated #1\n")
        it = run("show", a)[1]
        self.assertEqual(it["booked"], "2026-11-26")
        text = Path("lists/todo.md").read_text()
        self.assertIn("**Pet insurance** 📅 2026-11-26 🗓️ 2026-11-26", text)
        self.assertEqual(parse(text).items[0].booked, "2026-11-26")  # round trip
        self.assertIn("Pet insurance · 🗓️ 11-26", run("list")[1])
        self.assertEqual(run("next")[1].splitlines(),
                         ["#2 · 🟢 · no due date · id 2", "Call Sam",
                          "passed over, booked for later: Pet insurance (2026-11-26)"])
        self.assertIn("booked 11-26", run("next", "1")[1])  # asked by row: shown anyway
        lines = run("refresh")[1].splitlines()
        self.assertEqual(lines[-2:], ["booked for later, passed over: Pet insurance (id 1, 2026-11-26)",
                                      "next: row 2: Call Sam (id 2)"])
        run("wait", "2", "--reason", "Alex")
        self.assertEqual(run("next")[1].splitlines()[-1], "nothing open before its booked date")
        os.environ["TODO_TODAY"] = "2026-11-26"  # the booked day: it comes up again
        self.assertTrue(run("next")[1].startswith("#1 · 🔴"))
        self.assertNotIn("booked for later", run("refresh")[1])
        run("set", a, "--booked", "none")
        self.assertIsNone(run("show", a)[1]["booked"])
        self.assertEqual(parse("## Open\n\n- [ ] #3 **X** ⏳ Sam 🗓️ 2026-12-01\n").items[0].waiting, "Sam")

    def test_refresh_lists_what_the_agent_still_collects(self):
        self.on_account("me@example.com")
        run("connect", "phone-form", "--set", "url=https://claude.ai/artifact/me")
        run("connect", "gmail")  # through the connector: agent mode
        out_ = run("refresh")[1]
        self.assertIn("phone-form: read https://claude.ai/artifact/me", out_)
        self.assertIn("gmail: collect (references/agent-sync.md)", out_)
        self.on_account("other@example.com")  # no form on this account: nothing to read
        self.assertNotIn("phone-form", run("refresh")[1])

    def test_rules(self):
        run("rules", "add", "Shipping", "items", "first")
        run("rules", "add", "Bills before errands")
        self.assertEqual(run("rules")[1]["rules"][1]["rule"], "Bills before errands")
        run("rules", "remove", "1")
        self.assertEqual(run("rules")[1]["rules"], [{"n": 1, "rule": "Bills before errands"}])
        self.assertEqual(json.loads(Path(".todo.json").read_text())["rules"], ["Bills before errands"])

    def test_integration_names(self):
        self.assertIn("| Phone form | built-in | no |", run("integrations")[1])
        self.assertEqual(integ.resolve("phone form"), "phone-form")
        self.assertEqual(integ.resolve("Trello"), "trello")
        self.assertIn("credentials missing", run("connect", "Trello")[2])

    def test_gmail_reads_every_page_and_never_skips(self):
        from unittest import mock
        from todolib.integrations import gmail
        pages = [{"messages": [{"id": "a"}], "nextPageToken": "p2"}, {"messages": [{"id": "b"}]}]
        with mock.patch.object(gmail, "_get", side_effect=list(pages)):
            self.assertEqual(gmail._search("q", "tok", 10), ["a", "b"])
        with mock.patch.object(gmail, "_get", side_effect=list(pages)):
            with self.assertRaises(RuntimeError):
                gmail._search("q", "tok", 1)
        self.assertNotIn("category:primary", gmail.DEFAULT_QUERY)

    def on_account(self, email):
        patcher = mock.patch("todolib.integrations.phone_form.session_account", lambda: email)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_phone_form_per_account(self):
        row = lambda: next(r for r in run("integrations", "--json")[1] if r["name"] == "phone-form")
        forms = lambda: json.loads(Path(".todo.json").read_text())["integrations"]["phone-form"]["forms"]
        Path("in").mkdir()
        Path("in/a1.json").write_text(json.dumps({"title": "Fine"}))
        self.on_account("me@example.com")
        self.assertIn("no form for me@example.com", run("connect", "phone-form")[2])
        self.assertEqual(run("connect", "phone-form", "--set", "account=corp@example.com")[0], 1)
        self.assertEqual(run("connect", "phone-form", "--set", "url=https://claude.ai/artifact/me")[0], 0)
        self.assertEqual(row()["session_form"]["url"], "https://claude.ai/artifact/me")
        # another account sees no form, can't ingest, and connecting its own leaves the first alone
        self.on_account("corp@example.com")
        self.assertIsNone(row()["session_form"])
        self.assertIn("| Phone form | built-in | yes | connector | me@example.com |", run("integrations")[1])
        self.assertIn("corp@example.com has no form", run("ingest", "phone-form", "in")[2])
        self.assertEqual(self.items(), [])
        run("connect", "phone-form", "--set", "url=https://claude.ai/artifact/corp")
        self.assertEqual(row()["session_form"]["url"], "https://claude.ai/artifact/corp")
        self.assertEqual(forms()["me@example.com"]["url"], "https://claude.ai/artifact/me")
        # each is switched off on its own, and back on without the link
        run("disconnect", "phone-form")
        self.assertIsNone(row()["session_form"])
        self.assertTrue(row()["enabled"] and forms()["me@example.com"]["enabled"])
        self.assertIn("corp@example.com has no form", run("ingest", "phone-form", "in")[2])
        run("connect", "phone-form")
        self.assertTrue(forms()["corp@example.com"]["enabled"])
        run("disconnect", "phone-form", "--account", "ME@example.com")
        run("disconnect", "phone-form")
        self.assertFalse(row()["enabled"])
        self.assertIn("no form here", run("disconnect", "phone-form", "--account", "x@example.com")[2])
        # unknown account: nothing is read
        run("connect", "phone-form")
        self.on_account(None)
        self.assertIsNone(row()["session_form"])
        self.assertIn("can't tell", run("ingest", "phone-form", "in")[2])
        self.assertEqual(self.items(), [])

    def test_session_account(self):
        from todolib.integrations import phone_form
        reply = lambda text: mock.patch.object(phone_form.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=text))
        with reply('{"loggedIn": true, "email": "Me@Example.com"}'):
            self.assertEqual(phone_form.session_account(), "me@example.com")
        for text in ('{"loggedIn": false, "email": "me@example.com"}', "not json", "{}"):
            with reply(text):
                self.assertIsNone(phone_form.session_account())

    def test_phone_form(self):
        code, _, err = run("ingest", "phone-form", ".")
        self.assertIn("isn't enabled", err)
        self.on_account("me@example.com")
        run("connect", "Phone form", "--set", "url=https://claude.ai/artifact/x")
        self.assertIn("| Phone form | built-in | yes | connector | me@example.com (this session) |", run("integrations")[1])
        entries = Path("in/entries")
        entries.mkdir(parents=True)
        (entries / "b2.json").write_text(json.dumps({"title": " Buy\n  milk ", "priority": "urgent", "due": "soon",
                                                     "submitted_at": "2026-11-25T12:00:00.000Z"}))
        (entries / "a1.json").write_text(json.dumps({
            "title": "Call **the** dentist", "priority": "high", "due": "2026-12-01",
            "notes": "555-0100\n\n- [ ] #1 **not an item**\n## Open",
            "submitted_at": "2026-11-25T03:00:00.000Z", "tz_offset_min": -360}))
        self.assertEqual(len(run("ingest", "phone-form", "in")[1]["added"]), 2)
        by_source = {i["source"]: i for i in self.items()}
        a, b = by_source["phone-form:a1"], by_source["phone-form:b2"]
        self.assertLess(int(a["id"]), int(b["id"]))  # oldest first
        self.assertEqual((a["title"], a["priority"], a["due"]), ("Call **the** dentist", "high", "2026-12-01"))
        self.assertEqual(a["details"], ["[Phone form · 11-24]", "555-0100", "· - [ ] #1 **not an item**", "## Open"])
        self.assertEqual((b["title"], b["priority"], b["due"]), ("Buy milk", None, None))
        # not cleared from the form yet -> a second run adds nothing
        self.assertEqual(run("ingest", "phone-form", "in")[1]["added"], [])
        # one unreadable entry stops the whole run, so it can't be deleted from the form unseen
        (entries / "c3.json").write_text(json.dumps({"title": "Fine"}))
        (entries / "d4.json").write_text(json.dumps({"title": "  "}))
        code, _, err = run("ingest", "phone-form", "in")
        self.assertEqual(code, 1)
        self.assertIn("d4.json", err)
        self.assertEqual(len(self.items()), 2)
        self.assertIn("not a folder", run("connect", "slack") and run("ingest", "slack", "in")[2])

    def test_gmail_through_the_connector(self):
        # no credential file: connect works, runs in agent mode, sync skips it, candidates refuses
        code, data, _ = run("connect", "gmail", "--set", "query=in:inbox")
        self.assertEqual(code, 0)
        self.assertIsNone(data["test"])
        row = next(r for r in run("integrations", "--json")[1] if r["name"] == "gmail")
        self.assertEqual((row["mode"], row["credentials"], row["enabled"]), ("agent", "connector", True))
        skipped = run("sync")[1]["skipped"]
        self.assertIn({"integration": "gmail", "why": "agent mode: the skill collects and runs ingest"}, skipped)
        code, _, err = run("candidates", "gmail")
        self.assertEqual(code, 1)
        self.assertIn("connector", err)
        Path("in.json").write_text(json.dumps([{"id": "t1", "title": "Send the form", "due": None, "done": False,
                                                "priority": None, "details": [], "url": None}]))
        self.assertEqual(run("ingest", "gmail", "in.json")[1]["added"], ["1"])
        self.assertEqual(self.items()[0]["source"], "gmail:t1")

    def test_gmail_with_a_credential_file_stays_assisted(self):
        code, _, err = run("connect", "gmail", "--credentials", "gmail.env")
        self.assertEqual(code, 1)
        self.assertIn("credentials missing", err)
        row = next(r for r in run("integrations", "--json")[1] if r["name"] == "gmail")
        self.assertEqual((row["mode"], row["credentials"]), ("assisted", "missing"))

    def test_unsupported_and_unbuilt_integrations(self):
        self.assertEqual(run("connect", "jira")[0], 1)
        integ.REGISTRY["ghost"] = integ.Spec("ghost", "mirror", "script", "unbuilt")
        try:
            code, _, err = run("connect", "ghost")
            self.assertEqual(code, 1)
            self.assertIn("not built yet", err)
        finally:
            integ.REGISTRY.pop("ghost")
        rows = run("integrations", "--json")[1]
        self.assertEqual({r["name"] for r in rows}, set(integ.REGISTRY))
        self.assertTrue({"trello", "gmail", "linear", "slack", "phone-form"} <= set(integ.REGISTRY))


CUSTOM = '''
SPEC = {"label": "Team Board", "description": "an internal tool", "kind": "mirror", "mode": "script",
        "credential_keys": ["BOARD_KEY"], "settings": {"owner": "whose items"}, "done_drift_default": False}
import json, pathlib
def account(creds): return "me@team.example"
def test(cfg, creds): return {"ok": True, "owner": cfg.get("owner")}
def fetch(cfg, creds, state): return json.loads(pathlib.Path("board-items.json").read_text())
'''


class CustomIntegrationTest(CliTest):
    """A project's own integration, loaded from a module in the project."""

    def setUp(self):
        super().setUp()
        Path("integrations").mkdir()
        Path("integrations/board.py").write_text(CUSTOM)
        Path("board.env").write_text("BOARD_KEY=secret\n")

    def tearDown(self):
        for name in ("board", "trello-x"):
            integ.REGISTRY.pop(name, None)
            integ._CUSTOM_MODULES.pop(name, None)
        super().tearDown()

    def test_connect_list_and_sync(self):
        code, d, _ = run("connect", "board", "--custom", "integrations/board.py",
                         "--credentials", "board.env", "--set", "owner=me")
        self.assertEqual((code, d["test"]), (0, {"ok": True, "owner": "me"}))
        cfg = json.loads(Path(".todo.json").read_text())["integrations"]["board"]
        self.assertEqual((cfg["custom"], cfg["enabled"]), ("integrations/board.py", True))
        self.assertIn("| Team Board | custom | yes | ok | me@team.example |", run("integrations")[1])
        self.assertEqual(integ.resolve("team board"), "board")
        Path("board-items.json").write_text(json.dumps([{"id": "7", "title": "From the board", "due": None, "done": False}]))
        res = run("sync")[1]["synced"][0]
        self.assertEqual((res["integration"], len(res["added"])), ("board", 1))
        self.assertIn("Team Board", run("list")[1])

    def test_custom_cannot_shadow_builtin_or_be_broken(self):
        code, _, err = run("connect", "trello", "--custom", "integrations/board.py")
        self.assertEqual(code, 1)
        self.assertIn("built-in", err)
        Path("integrations/bad.py").write_text("x = 1\n")
        code, _, err = run("connect", "trello-x", "--custom", "integrations/bad.py")
        self.assertEqual(code, 1)
        self.assertIn("no SPEC", err)

    def test_missing_module_warns_and_others_still_work(self):
        run("connect", "board", "--custom", "integrations/board.py", "--credentials", "board.env")
        integ.REGISTRY.pop("board"); integ._CUSTOM_MODULES.pop("board")
        Path("integrations/board.py").unlink()
        code, out_, err = run("integrations")
        self.assertEqual(code, 0)
        self.assertIn("not found", err)
        self.assertNotIn("Team Board", out_)


class FakeAdapterTest(CliTest):
    """A fake mirror integration exercises connect, credentials and sync."""

    def setUp(self):
        super().setUp()
        self.external = []
        mod = types.ModuleType("todolib.integrations.fake")
        mod.test = lambda cfg, creds: {"ok": True, "boards": cfg.get("boards")}
        mod.fetch = lambda cfg, creds, st: (st.__setitem__("last_checked", "123"), self.external)[1]
        sys.modules["todolib.integrations.fake"] = mod
        integ.REGISTRY["fake"] = integ.Spec("fake", "mirror", "script", "test", ["FAKE_KEY"], implemented=True)
        integ.REGISTRY["cap"] = integ.Spec("cap", "capture", "agent", "test", [], implemented=True)

    def tearDown(self):
        integ.REGISTRY.pop("fake", None)
        integ.REGISTRY.pop("cap", None)
        sys.modules.pop("todolib.integrations.fake", None)
        super().tearDown()

    def test_connect_needs_credentials(self):
        code, _, err = run("connect", "fake", "--credentials", "fake.env")
        self.assertEqual(code, 1)
        self.assertIn("FAKE_KEY", err)
        Path("fake.env").write_text("FAKE_KEY=secret\n")
        code, d, _ = run("connect", "fake", "--credentials", "fake.env", "--set", 'boards=["b1"]')
        self.assertEqual(code, 0)
        self.assertEqual(d["test"], {"ok": True, "boards": ["b1"]})
        run("disconnect", "fake")
        self.assertFalse(json.loads(Path(".todo.json").read_text())["integrations"]["fake"]["enabled"])
        self.assertEqual(run("sync")[1]["synced"], [])

    def test_status_shows_account(self):
        import urllib.error
        mod = sys.modules["todolib.integrations.fake"]
        row = lambda: next(l for l in run("integrations")[1].splitlines() if l.startswith("| fake "))
        mod.account = lambda creds: "me@example.com"
        self.assertIn("| Integration | Type | Enabled | Credentials | Account |", run("integrations")[1])
        self.assertEqual(row(), "| fake | built-in | no | missing |  |")
        Path("fake.env").write_text("FAKE_KEY=secret\n")
        run("connect", "fake", "--credentials", "fake.env")
        self.assertEqual(row(), "| fake | built-in | yes | ok | me@example.com |")

        def refused(creds):
            raise urllib.error.HTTPError("https://x?token=secret", 401, "no", {}, None)
        mod.account = refused
        self.assertEqual(row(), "| fake | built-in | yes | rejected |  |")

        def offline(creds):
            raise OSError("https://x?token=secret")
        mod.account = offline
        self.assertEqual(row(), "| fake | built-in | yes | ok | couldn't check (OSError) |")
        run("disconnect", "fake")
        self.assertEqual(row(), "| fake | built-in | no | ok |  |")

    def test_mirror_sync(self):
        Path("fake.env").write_text("FAKE_KEY=secret\n")
        run("connect", "fake", "--credentials", "fake.env")
        self.external = [
            {"id": "c1", "title": "Card one", "due": "2026-12-01", "done": False, "url": "https://t/c1"},
            {"id": "c2", "title": "Already done", "done": True},
        ]
        r = run("sync")[1]["synced"][0]
        self.assertEqual(len(r["added"]), 1)
        it = self.items()[0]
        self.assertEqual((it["source"], it["due"], it["details"]), ("fake:c1", "2026-12-01", ["https://t/c1"]))
        self.assertEqual(json.loads(Path(".todo-state.json").read_text()), {"fake": {"last_checked": "123"}})
        # due date moves, then the card closes
        self.external = [{"id": "c1", "title": "Card one", "due": "2026-12-05", "done": False}]
        self.assertEqual(run("sync")[1]["synced"][0]["updated"], [it["id"]])
        self.external = [{"id": "c1", "title": "Card one", "done": True}]
        self.assertEqual(run("sync")[1]["synced"][0]["closed"], [it["id"]])
        self.assertEqual(self.items(), [])
        # reopened in source while done here -> drift, not touched
        self.external = [{"id": "c1", "title": "Card one", "done": False}]
        self.assertEqual(run("sync")[1]["synced"][0]["drift"][0]["id"], it["id"])
        # drift for done-here items can be switched off per integration
        cfg = json.loads(Path(".todo.json").read_text())
        cfg["integrations"]["fake"]["report_done_drift"] = False
        Path(".todo.json").write_text(json.dumps(cfg))
        self.assertEqual(run("sync")[1]["synced"][0]["drift"], [])
        # gone from source -> drift
        run("reopen", it["id"])
        self.external = []
        self.assertIn("not in source", run("sync")[1]["synced"][0]["drift"][0]["why"])

    def test_mirror_refreshes_title_and_tag(self):
        Path("fake.env").write_text("FAKE_KEY=secret\n")
        run("connect", "fake", "--credentials", "fake.env")
        self.external = [{"id": "c1", "title": "Card one", "due": None, "done": False,
                          "details": ["[Fake · Board · To do]"], "url": "https://t/c1"}]
        run("sync")
        it = self.items()[0]
        run("set", it["id"], "--detail", "a note of mine")
        # card renamed and moved to another board and list
        self.external[0].update(title="Card one, renamed", details=["[Fake · New board · Doing]"])
        self.assertEqual(run("sync")[1]["synced"][0]["updated"], [it["id"]])
        it = self.items()[0]
        self.assertEqual(it["title"], "Card one, renamed")
        self.assertEqual(it["details"], ["[Fake · New board · Doing]", "https://t/c1", "a note of mine"])
        # nothing new -> nothing updated
        self.assertEqual(run("sync")[1]["synced"][0]["updated"], [])

    def test_capture_ingest_never_closes(self):
        cfg = json.loads(Path(".todo.json").read_text())
        cfg["integrations"]["cap"] = {"enabled": True}
        Path(".todo.json").write_text(json.dumps(cfg))
        Path("in.json").write_text(json.dumps([{"id": "m1", "title": "Ask from Sam", "due": None, "done": False}]))
        self.assertEqual(len(run("ingest", "cap", "in.json")[1]["added"]), 1)
        Path("in.json").write_text(json.dumps([{"id": "m1", "title": "Ask from Sam", "due": "2026-12-01", "done": True}]))
        r = run("ingest", "cap", "in.json")[1]
        self.assertEqual((r["added"], r["updated"], r["closed"]), ([], [], []))
        self.assertEqual(self.items()[0]["status"], "open")
        self.assertIn("agent mode", run("sync")[1]["skipped"][0]["why"])


class RefreshAssistedTest(CliTest):
    """refresh fetches an assisted integration's candidates and leaves them in a file."""

    def setUp(self):
        super().setUp()
        mod = types.ModuleType("todolib.integrations.mail")
        mod.test = lambda cfg, creds: {"ok": True}
        mod.fetch = lambda cfg, creds, st: [
            {"id": "t1", "title": "Send the form", "due": None, "done": False, "details": [], "url": None, "ts": 5},
            {"id": "t2", "title": "Already here", "due": None, "done": False, "details": [], "url": None, "ts": 9}]
        sys.modules["todolib.integrations.mail"] = mod
        integ.REGISTRY["mail"] = integ.Spec("mail", "capture", "assisted", "test", ["MAIL_KEY"], implemented=True)
        Path("mail.env").write_text("MAIL_KEY=secret\n")

    def tearDown(self):
        integ.REGISTRY.pop("mail", None)
        sys.modules.pop("todolib.integrations.mail", None)
        super().tearDown()

    def test_candidates_file(self):
        run("connect", "mail", "--credentials", "mail.env")
        run("add", "--title", "Already here", "--source", "mail:t2")
        res = run("refresh", "--json")[1]
        c = res["collect"][0]
        self.assertEqual((c["integration"], c["count"], c["newest"]), ("mail", 1, 9))
        saved = json.loads(Path(c["file"]).read_text())
        self.assertEqual([i["id"] for i in saved["candidates"]], ["t1"])
        self.assertNotIn(str(Path.cwd()), c["file"])  # outside the project
        self.assertIn("mail: 1 to judge → ", run("refresh")[1])



class MultiAccountTest(CliTest):
    """A built-in integration with more than one account: one .todo.json entry per account."""

    def setUp(self):
        super().setUp()
        Path("client.env").write_text("ZOHO_CLIENT_ID=id\nZOHO_CLIENT_SECRET=secret\nZOHO_REFRESH_TOKEN=shared\n")
        Path("sales.env").write_text("ZOHO_REFRESH_TOKEN=sales-token\n")
        self.seen = []
        from todolib.integrations import zoho as mod
        self.patches = [mock.patch.object(mod, "test", lambda cfg, creds: (self.seen.append(creds), {"ok": True})[1]),
                        mock.patch.object(mod, "account", lambda creds: "sales@example.com"),
                        mock.patch.object(mod, "fetch", lambda cfg, creds, st: [
                            {"id": "m1", "title": "Sign the form", "due": None, "done": False,
                             "details": ["[Zoho · Sam · 11-24]", ""], "url": None, "ts": 7}])]
        for pt in self.patches:
            pt.start()

    def tearDown(self):
        for pt in self.patches:
            pt.stop()
        for name in ("zoho-sales", "form-2"):
            integ.REGISTRY.pop(name, None)
        super().tearDown()

    def test_second_account_with_merged_credentials(self):
        code, d, err = run("connect", "zoho-sales", "--type", "zoho", "--credentials", "client.env",
                           "--credentials", "sales.env")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.seen[0]["ZOHO_REFRESH_TOKEN"], "sales-token")  # later file wins
        self.assertEqual(self.seen[0]["ZOHO_CLIENT_ID"], "id")
        cfg = json.loads(Path(".todo.json").read_text())["integrations"]["zoho-sales"]
        self.assertEqual((cfg["type"], cfg["credentials"]), ("zoho", ["client.env", "sales.env"]))
        integ.REGISTRY.pop("zoho-sales")  # a fresh run loads it back from .todo.json
        self.assertIn("| Zoho (sales) | zoho account | yes | ok | sales@example.com |", run("integrations")[1])
        res = run("refresh", "--json")[1]
        self.assertEqual([(c["integration"], c["count"]) for c in res["collect"]], [("zoho-sales", 1)])
        f = Path(res["collect"][0]["file"])
        self.assertTrue(f.name.startswith("zoho-sales"))
        code, d, _ = run("ingest", "zoho-sales", self._items(f))
        self.assertEqual(code, 0)
        self.assertEqual(self.items()[0]["source"], "zoho-sales:m1")
        self.assertIn("Zoho (sales)", run("list")[1])

    def _items(self, f):
        out = f.with_name("ingest.json")
        out.write_text(json.dumps(json.loads(f.read_text())["candidates"]))
        return str(out)

    def test_bad_accounts(self):
        code, _, err = run("connect", "gmail", "--type", "zoho")
        self.assertEqual(code, 1)
        self.assertIn("built-in", err)
        code, _, err = run("connect", "form-2", "--type", "phone-form")
        self.assertEqual(code, 1)
        self.assertIn("more than one account", err)


class FakeIMAP:
    """Just enough of imaplib.IMAP4_SSL for icloud.fetch."""

    def __init__(self, messages):
        self.messages = messages  # uid -> (internaldate, raw headers, raw full)
        self.readonly = None

    def login(self, user, password):
        self.user = user

    def select(self, box, readonly=False):
        self.readonly = readonly
        return "OK", [str(len(self.messages)).encode()]

    def uid(self, cmd, *args):
        if cmd == "SEARCH":
            return "OK", [b" ".join(self.messages)]
        uid, what = args
        assert "PEEK" in what, "must never mark anything read"
        date, head, full = self.messages[uid]
        if "BODY.PEEK[]" in what:
            return "OK", [(b"1 (BODY[] {1}", full), b")"]
        meta = f'1 (UID {uid.decode()} RFC822.SIZE {len(full)} INTERNALDATE "{date}" BODY[HEADER] {{1}}'.encode()
        return "OK", [(meta, head), b")"]

    def logout(self):
        pass


class EmailInboxTest(unittest.TestCase):
    def test_icloud_reads_new_mail_once_per_thread_and_skips_own(self):
        from todolib.integrations import icloud
        mk = lambda frm, subj, mid, refs="": (f"From: {frm}\r\nSubject: {subj}\r\nMessage-ID: {mid}\r\n"
                                            + (f"References: {refs}\r\n" if refs else "") + "\r\n").encode()
        full = lambda head: head + b"Please send the signed lease by Friday."
        msgs = {
            b"1": ("01-Jan-2020 10:00:00 +0000", mk("Old <old@example.com>", "Old", "<o@x>"), b""),
            b"2": ("24-Nov-2026 10:00:00 +0000", mk("Sam Lee <sam@example.com>", "Lease", "<a@x>"), None),
            b"3": ("24-Nov-2026 11:00:00 +0000", mk("Me <me@icloud.example>", "Re: Lease", "<b@x>", "<a@x>"), None),
            b"4": ("24-Nov-2026 12:00:00 +0000", mk("Sam Lee <sam@example.com>", "Re: Lease", "<c@x>", "<a@x>"), None),
        }
        msgs = {k: (d, h, full(h) if f is None else f) for k, (d, h, f) in msgs.items()}
        fake = FakeIMAP(msgs)
        creds = {"ICLOUD_ADDRESS": "me@icloud.example", "ICLOUD_APP_PASSWORD": "pw"}
        since = int(__import__("calendar").timegm((2026, 11, 23, 0, 0, 0)))
        with mock.patch.object(icloud.imaplib, "IMAP4_SSL", lambda *a, **k: fake):
            items = icloud.fetch({}, creds, {"last_checked": since})
        self.assertTrue(fake.readonly)
        self.assertEqual([i["id"] for i in items], ["a@x"])  # newest reply wins, one per thread
        self.assertEqual(items[0]["title"], "Re: Lease")
        self.assertTrue(items[0]["details"][0].startswith("[iCloud · Sam Lee · "))
        self.assertIn("signed lease", items[0]["details"][1])
        with mock.patch.object(icloud.imaplib, "IMAP4_SSL", lambda *a, **k: fake):
            with self.assertRaises(RuntimeError):
                icloud.fetch({"max": 2}, creds, {"last_checked": since})

    def zoho_client(self, pages):
        from todolib.integrations import zoho
        c = mock.Mock(aid="1", address="me@zoho.example")
        c.inbox_id.return_value = "inbox"
        c.get.side_effect = [{"data": p} for p in pages]
        return mock.patch.object(zoho, "_Client", lambda creds: c), c

    def test_zoho_pages_until_it_reaches_last_checked(self):
        from todolib.integrations import zoho
        msg = lambda i, ts, frm="sam@example.com", thread=None: {
            "messageId": f"m{i}", "threadId": thread, "receivedTime": str(ts * 1000), "sender": "Sam",
            "fromAddress": frm, "subject": "Invoice &amp; form", "summary": "Pay by <b>Friday</b>"}
        page1 = [msg(i, 1000 - i) for i in range(zoho.PAGE)]
        page2 = [msg("x", 500, thread="m1"), msg("y", 400, frm="Me &lt;me@zoho.example&gt;"), msg("z", 10)]
        patch, c = self.zoho_client([page1, page2])
        with patch:
            items = zoho.fetch({}, {}, {"last_checked": 100})
        self.assertEqual(c.get.call_count, 2)  # stopped once a page reached back past last_checked
        ids = [i["id"] for i in items]
        self.assertEqual(len(ids), zoho.PAGE)  # m1's thread counted once, own mail and old mail left out
        self.assertNotIn("my", ids)  # own mail (an html-escaped "Me <…>" address)
        self.assertEqual(items[0]["title"], "Invoice & form")
        self.assertEqual(items[0]["details"][1], "Pay by Friday")
        patch, _ = self.zoho_client([page1, page2])
        with patch, self.assertRaises(RuntimeError):
            zoho.fetch({"max": 50}, {}, {"last_checked": 100})

    def test_zoho_region_and_token_cache(self):
        from todolib.integrations import zoho
        self.assertEqual(zoho._mail_api({}), "https://mail.zoho.com/api")
        self.assertEqual(zoho._mail_api({"ZOHO_ACCOUNTS_SERVER": "https://accounts.zoho.eu"}), "https://mail.zoho.eu/api")
        creds = {"ZOHO_CLIENT_ID": "id", "ZOHO_CLIENT_SECRET": "s", "ZOHO_REFRESH_TOKEN": f"test-{os.getpid()}"}
        zoho._cache_path(creds).unlink(missing_ok=True)
        calls = []
        fake = lambda *a, **k: (calls.append(a), {"access_token": "tok", "expires_in": 3600})[1]
        try:
            with mock.patch.object(zoho, "_http", fake):
                self.assertEqual((zoho._token(creds), zoho._token(creds)), ("tok", "tok"))
            self.assertEqual(len(calls), 1)  # the second run reused the cached token
            self.assertEqual(oct(zoho._cache_path(creds).stat().st_mode & 0o777), "0o600")
        finally:
            zoho._cache_path(creds).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
