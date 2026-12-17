import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import weekly_planning as wp  # noqa: E402

TZ = "America/Chicago"   # -06:00 in December


def ev(summary, start, end, calendar="Main", **kw):
    return {"summary": summary, "calendar": calendar, "start": start, "end": end, **kw}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.env = mock.patch.dict(os.environ, {"WEEKLY_PLANNING_TODAY": "2026-12-03"})  # a Thursday
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def run_cli(self, *args, ok=True):
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                wp.main(["-C", str(self.root), *args])
                code = 0
            except SystemExit as e:
                code = e.code
        data = json.loads(buf.getvalue())
        if ok:
            self.assertEqual(code, 0, data)
        return data

    def write(self, name, obj):
        p = self.root / name
        p.write_text(json.dumps(obj))
        return str(p)

    def configure(self, **settings):
        self.run_cli("config")
        self.run_cli("set", "timezone", TZ)
        for k, v in settings.items():
            self.run_cli("set", k, json.dumps(v))


class ConfigTest(Base):
    def test_first_run_creates_defaults_and_borrows_trello(self):
        (self.root / ".todo.json").write_text(json.dumps(
            {"integrations": {"trello": {"credentials": "creds.env", "boards": ["b1", "b2"]}}}))
        r = self.run_cli("config")
        self.assertTrue(r["created"])
        self.assertEqual(r["settings"]["work_hours_per_day"], 8)
        self.assertEqual(r["settings"]["trello"], {"credentials": "creds.env", "boards": ["b1", "b2"]})
        self.assertFalse(self.run_cli("config")["created"])

    def test_no_config_is_an_error(self):
        self.assertIn("no .weekly-planning.json", self.run_cli("week", ok=False)["error"])

    def test_set_and_validation(self):
        self.configure()
        self.run_cli("set", "work_hours_per_day", "6")
        self.assertEqual(self.run_cli("config", "--show")["settings"]["work_hours_per_day"], 6)
        self.run_cli("set", "work_calendar", "Work blocks")
        self.assertEqual(self.run_cli("config", "--show")["settings"]["work_calendar"], "Work blocks")
        self.assertIn("unknown setting", self.run_cli("set", "nope", "1", ok=False)["error"])
        self.assertIn("workdays", self.run_cli("set", "workdays", '["funday"]', ok=False)["error"])

    def test_instructions(self):
        self.configure()
        self.run_cli("instructions", "add", "Read notes/schedule.md and follow its rules")
        r = self.run_cli("instructions", "add", "List patterns from the journal")
        self.assertEqual([i["n"] for i in r["instructions"]], [1, 2])
        r = self.run_cli("instructions", "remove", "1")
        self.assertEqual(r["instructions"], [{"n": 1, "text": "List patterns from the journal"}])
        self.assertIn("no instruction", self.run_cli("instructions", "remove", "9", ok=False)["error"])


class WeekTest(Base):
    def test_monday_also_offers_this_week(self):
        self.configure()
        with mock.patch.dict(os.environ, {"WEEKLY_PLANNING_TODAY": "2026-12-07"}):   # a Monday
            w = self.run_cli("weeks", "--count", "2")["weeks"]
        self.assertEqual([(x["start"], x["label"]) for x in w],
                         [("2026-12-14", "next week"), ("2026-12-21", "in 2 weeks"), ("2026-12-07", "this week")])

    def test_weeks_start_next_monday(self):
        self.configure()
        w = self.run_cli("weeks", "--count", "3")["weeks"]
        self.assertEqual([x["start"] for x in w], ["2026-12-07", "2026-12-14", "2026-12-21"])
        self.assertEqual(w[0]["label"], "next week")

    def test_week_windows_and_future_pick(self):
        self.configure(day_window={"start": "10:00", "end": "20:00"},
                       day_windows={"fri": {"start": "10:00", "end": "19:00"}})
        w = self.run_cli("week")
        self.assertTrue(w["is_next_week"])
        self.assertEqual(w["days"][4]["window"], {"start": "10:00", "end": "19:00"})
        self.assertNotIn("window", w["days"][5])
        later = self.run_cli("week", "--start", "2026-12-23")          # any day -> its Monday
        self.assertEqual((later["start"], later["is_next_week"]), ("2026-12-21", False))
        self.assertIn("past", self.run_cli("week", "--start", "2026-11-20", ok=False)["error"])


class PlanTest(Base):
    def test_blocks_fill_gaps_and_meetings_count(self):
        self.configure(day_window={"start": "10:00", "end": "20:00"},
                       work_event_calendars=["Job"], min_block_minutes=30)
        events = self.write("events.json", [
            ev("Standup", "2026-12-07T10:00:00-06:00", "2026-12-07T10:30:00-06:00", "Job"),
            ev("Lunch", "2026-12-07T13:00:00-06:00", "2026-12-07T14:00:00-06:00", "Routine"),
            ev("Holiday", "2026-12-08", "2026-12-09", all_day=True),
            ev("Free slot", "2026-12-08T10:00:00-06:00", "2026-12-08T12:00:00-06:00", transparent=True),
            ev("UTC meeting", "2026-12-09T16:00:00Z", "2026-12-09T17:00:00Z", "Job"),   # 10:00-11:00 local
        ])
        p = self.run_cli("plan", events, "--hours", "7", "--workdays", "mon,tue,wed")
        mon, tue, wed = p["days"]
        self.assertEqual(mon["work_from_events_h"], 0.5)
        self.assertEqual(mon["blocks"], [
            {"start": "2026-12-07T10:30-06:00", "end": "2026-12-07T13:00-06:00", "title": "Work"},
            {"start": "2026-12-07T14:00-06:00", "end": "2026-12-07T18:00-06:00", "title": "Work"}])
        self.assertEqual((mon["planned_h"], mon["short_h"]), (7.0, 0))
        # all-day and transparent events don't block time
        self.assertEqual(tue["blocks"], [{"start": "2026-12-08T10:00-06:00", "end": "2026-12-08T17:00-06:00",
                                          "title": "Work"}])
        # a UTC event is converted before it counts
        self.assertEqual(wed["work_from_events_h"], 1.0)
        self.assertEqual(wed["blocks"][0]["start"], "2026-12-09T11:00-06:00")

    def test_short_day_and_small_gaps(self):
        self.configure(day_window={"start": "10:00", "end": "13:00"}, min_block_minutes=30)
        events = self.write("events.json", [
            ev("A", "2026-12-07T10:20:00-06:00", "2026-12-07T11:00:00-06:00"),   # leaves a 20-min gap
        ])
        mon = self.run_cli("plan", events, "--workdays", "mon")["days"][0]
        self.assertEqual(mon["blocks"], [{"start": "2026-12-07T11:00-06:00", "end": "2026-12-07T13:00-06:00",
                                          "title": "Work"}])
        self.assertEqual(mon["short_h"], 6.0)        # 8h by default, only 2h of room

    def test_default_is_eight_hours_and_day_hours_override(self):
        self.configure(day_window={"start": "08:00", "end": "20:00"})
        p = self.run_cli("plan", self.write("e.json", []), "--workdays", "mon,tue", "--day-hours", "tue=6")
        self.assertEqual(p["hours_per_day"], 8)
        self.assertEqual([(d["hours"], d["planned_h"]) for d in p["days"]], [(8, 8.0), (6, 6.0)])
        self.assertIn("day-hours", self.run_cli("plan", self.write("e.json", []), "--day-hours", "xyz=3",
                                                ok=False)["error"])

    def test_hours_from_config(self):
        self.configure(work_hours_per_day=2)
        p = self.run_cli("plan", self.write("e.json", []), "--workdays", "mon")
        self.assertEqual(p["hours_per_day"], 2)
        self.assertEqual(p["days"][0]["planned_h"], 2.0)

    def test_check_overlaps(self):
        self.configure()
        events = self.write("events.json", [ev("Call", "2026-12-07T11:00:00-06:00", "2026-12-07T12:00:00-06:00")])
        clash = self.write("b1.json", [{"start": "2026-12-07T11:30-06:00", "end": "2026-12-07T12:30-06:00", "title": "Work"}])
        fine = self.write("b2.json", [{"start": "2026-12-07T12:00-06:00", "end": "2026-12-07T13:00-06:00", "title": "Work"}])
        self.assertEqual(self.run_cli("check", clash, events)["overlaps"][0]["event"], "Call")
        self.assertEqual(self.run_cli("check", fine, events)["overlaps"], [])


class MapTest(Base):
    def test_free_time_after_blocks(self):
        self.configure(day_window={"start": "10:00", "end": "18:00"}, work_hours_per_day=6,
                       work_event_calendars=["Job"],
                       map_windows={"mon": {"start": "10:00", "end": "20:00"},
                                    "tue": {"start": "10:00", "end": "20:00"},
                                    "sat": {"start": "10:00", "end": "14:00"}})
        events = self.write("events.json", [
            ev("Standup", "2026-12-07T10:00:00-06:00", "2026-12-07T10:30:00-06:00", "Job"),
            ev("Lunch", "2026-12-07T13:00:00-06:00", "2026-12-07T14:00:00-06:00"),
            ev("Dinner out", "2026-12-07T19:00:00-06:00", "2026-12-07T19:50:00-06:00"),
            ev("Hold", "2026-12-08T12:00:00-06:00", "2026-12-08T13:00:00-06:00", "Job"),
            ev("Dentist", "2026-12-08T12:00:00-06:00", "2026-12-08T13:00:00-06:00"),
            ev("Groceries", "2026-12-12T11:00:00-06:00", "2026-12-12T12:00:00-06:00"),
            ev("Holiday", "2026-12-08", "2026-12-09", all_day=True),
        ])
        m = self.run_cli("map", events, "--workdays", "mon,tue")
        mon, tue, sat = m["days"][0], m["days"][1], m["days"][5]
        # Mon: standup 0.5h counts; blocks 10:30-13:00 + 14:00-17:00 make it 6h
        self.assertEqual((mon["work_h"], mon["work_target_h"], mon["short_h"]), (6.0, 6, 0))
        self.assertEqual(mon["free"], [{"start": "17:00", "end": "19:00", "h": 2.0}])   # 10-min gap left out
        # Tue: the hold inside the dentist is out of office, so the blocks make up all 6h
        self.assertEqual(tue["work_h"], 6.0)
        self.assertEqual(tue["all_day"], ["Holiday"])
        self.assertEqual(tue["free"], [{"start": "17:00", "end": "20:00", "h": 3.0}])
        # Sat has a window but no work
        self.assertEqual(sat["free_h"], 3.0)
        self.assertNotIn("work_h", sat)
        self.assertNotIn("free", m["days"][6])                                           # Sun: no window
        self.assertEqual((m["free_h"], m["work_h"]), (8.0, 12.0))

    def test_given_blocks_and_short_day(self):
        self.configure(day_window={"start": "10:00", "end": "14:00"})
        events = self.write("events.json", [])
        blocks = self.write("blocks.json", [
            {"start": "2026-12-07T10:00-06:00", "end": "2026-12-07T12:00-06:00", "title": "Work"}])
        mon = self.run_cli("map", events, "--blocks", blocks, "--workdays", "mon")["days"][0]
        self.assertEqual((mon["work_h"], mon["short_h"]), (2.0, 6.0))                   # 8h target
        self.assertEqual(mon["free"], [{"start": "12:00", "end": "14:00", "h": 2.0}])

    def test_map_windows_validated(self):
        self.configure()
        self.assertIn("map_windows", self.run_cli("set", "map_windows", '{"mon": {"start": "10:00"}}',
                                                  ok=False)["error"])


class SourcesTest(Base):
    def test_todo_groups(self):
        self.configure()
        (self.root / ".todo.json").write_text("{}")
        fake = self.root / "todo.py"
        items = {"items": [
            {"id": "1", "title": "Late", "status": "open", "due": "2026-12-01", "children": []},
            {"id": "2", "title": "Due Wed", "status": "open", "due": "2026-12-09", "children": [
                {"id": "2.1", "title": "Sub due Fri", "status": "open", "due": "2026-12-11", "children": []}]},
            {"id": "3", "title": "Big, no date", "status": "open", "priority": "high", "due": None, "children": []},
            {"id": "4", "title": "Later", "status": "open", "due": "2027-01-10", "children": []},
            {"id": "5", "title": "Waiting", "status": "waiting", "due": "2026-12-08", "children": []},
            {"id": "6", "title": "Done", "status": "done", "due": "2026-12-08", "children": []},
        ]}
        fake.write_text("import json\nprint(json.dumps(%r))\n" % items)
        with mock.patch.dict(os.environ, {"WEEKLY_PLANNING_TODO": str(fake)}):
            r = self.run_cli("todo")
        self.assertEqual([i["title"] for i in r["overdue"]], ["Late"])
        self.assertEqual([i["title"] for i in r["this_week"]], ["Due Wed", "Sub due Fri"])
        self.assertEqual(r["this_week"][1]["parent"], "Due Wed")
        self.assertEqual([i["title"] for i in r["high_no_date"]], ["Big, no date"])
        self.assertEqual([i["title"] for i in r["waiting_this_week"]], ["Waiting"])

    def test_todo_missing(self):
        self.configure()
        self.assertFalse(self.run_cli("todo")["available"])

    def test_trello_filters_by_week(self):
        self.configure(trello={"credentials": "t.env", "boards": ["b1"]})
        (self.root / "t.env").write_text("TRELLO_API_KEY=k\nTRELLO_TOKEN=t\n")
        cfg = wp.merged(wp.load(self.root))

        def fetch(path, creds):
            if path.startswith("boards/b1?"):
                return {"name": "Board"}
            if "/lists" in path:
                return [{"id": "l1", "name": "Backlog"}]
            return [
                {"name": "Old", "due": "2026-11-30T12:00:00Z", "dueComplete": False, "idList": "l1", "shortUrl": "u1"},
                {"name": "This week", "due": "2026-12-10T12:00:00Z", "dueComplete": False, "idList": "l1", "shortUrl": "u2"},
                {"name": "Done", "due": "2026-12-10T12:00:00Z", "dueComplete": True, "idList": "l1"},
                {"name": "Next month", "due": "2027-01-10T12:00:00Z", "dueComplete": False, "idList": "l1"},
                {"name": "No date", "due": None, "idList": "l1"},
            ]
        r = wp.trello_week(self.root, cfg, wp.parse_start(None), fetch=fetch)
        self.assertEqual([(c["title"], c["overdue"], c["list"]) for c in r["cards"]],
                         [("Old", True, "Backlog"), ("This week", False, "Backlog")])

    def test_trello_not_configured(self):
        self.configure()
        self.assertFalse(self.run_cli("trello")["available"])


class BacklogTest(Base):
    def setup_trello(self, enabled=True):
        (self.root / ".todo.json").write_text(json.dumps(
            {"integrations": {"trello": {"enabled": enabled, "credentials": "t.env", "boards": ["b1"]}}}))
        (self.root / "t.env").write_text("TRELLO_API_KEY=k\nTRELLO_TOKEN=t\n")
        self.configure()
        return wp.merged(wp.load(self.root))

    @staticmethod
    def fetch(path, creds):
        if path.startswith("members/me/boards"):
            return [{"id": "b1", "name": "Home", "lists": [{"id": "l1", "name": "Backlog"}, {"id": "l2", "name": "To do"}]},
                    {"id": "b2", "name": "Reading", "lists": [{"id": "l3", "name": "To read"}]},
                    {"id": "b3", "name": "Side", "lists": [{"id": "l4", "name": " backlog "}]}]
        if path.startswith("lists/l1/"):
            return [{"id": "c1", "name": "Fix the fence", "dateLastActivity": "2026-03-01T10:00:00Z"},
                    {"id": "c2", "name": "Buy a desk", "dateLastActivity": "2026-01-01T10:00:00Z"},
                    {"id": "c3", "name": "Recent", "dateLastActivity": "2026-12-01T10:00:00Z"}]
        if path.startswith("lists/l4/"):
            return [{"id": "c4", "name": "Old idea", "dateLastActivity": "2026-02-01T10:00:00Z"}]
        raise AssertionError(path)

    def test_oldest_first_across_boards_with_backlog(self):
        cfg = self.setup_trello()
        cfg["backlog_review"] = 3
        r = wp.backlog_review(self.root, cfg, fetch=self.fetch)
        self.assertEqual([c["title"] for c in r["review"]], ["Buy a desk", "Old idea", "Fix the fence"])
        self.assertEqual(r["boards_without_backlog"], ["Reading"])
        home = next(b for b in r["boards"] if b["board"] == "Home")
        self.assertEqual((home["backlog"], home["untouched_90d"]), (3, 2))

    def test_parked_cards_skipped_until_their_date(self):
        cfg = self.setup_trello()
        wp.save_backlog_state(self.root, {"parked": {
            "c2": {"until": "2027-03-01", "reason": "saving money first"},
            "c4": {"until": "2026-12-01", "reason": "after the move"}}})
        r = wp.backlog_review(self.root, cfg, fetch=self.fetch)
        titles = [c["title"] for c in r["review"]]
        self.assertNotIn("Buy a desk", titles)
        old = next(c for c in r["review"] if c["title"] == "Old idea")
        self.assertEqual(old["park_ended"]["reason"], "after the move")
        self.assertEqual(next(b for b in r["boards"] if b["board"] == "Home")["parked"], 1)

    def test_needs_trello_as_todo_source(self):
        cfg = self.setup_trello(enabled=False)
        self.assertFalse(wp.backlog_review(self.root, cfg, fetch=self.fetch)["available"])
        (self.root / ".todo.json").unlink()
        self.assertFalse(wp.backlog_review(self.root, cfg, fetch=self.fetch)["available"])

    def test_off_when_zero(self):
        cfg = self.setup_trello()
        cfg["backlog_review"] = 0
        self.assertFalse(wp.backlog_review(self.root, cfg, fetch=self.fetch)["available"])

    def test_park_requires_reason_and_saves_state(self):
        cfg = self.setup_trello()
        sent = []
        send = lambda m, path, params, creds: sent.append((m, path, params)) or {}
        with self.assertRaises(SystemExit):
            with redirect_stdout(io.StringIO()):
                wp.backlog_act(self.root, cfg, "c2", "park", reason="  ", send=send)
        self.assertEqual(sent, [])
        r = wp.backlog_act(self.root, cfg, "c2", "park", reason="saving money first", send=send)
        self.assertEqual(r["until"], "2027-03-03")          # 90 days after 2026-12-03
        self.assertIn("saving money first", sent[0][2]["text"])
        self.assertEqual(wp.load_backlog_state(self.root)["parked"]["c2"]["reason"], "saving money first")

    def test_park_indefinitely(self):
        cfg = self.setup_trello()
        sent = []
        send = lambda m, path, params, creds: sent.append((m, path, params)) or {}
        r = wp.backlog_act(self.root, cfg, "c2", "park", reason="not now", until="never", send=send)
        self.assertIsNone(r["until"])
        self.assertIn("until further notice", sent[0][2]["text"])
        with mock.patch.dict(os.environ, {"WEEKLY_PLANNING_TODAY": "2030-01-01"}):
            titles = [c["title"] for c in wp.backlog_review(self.root, cfg, fetch=self.fetch)["review"]]
        self.assertNotIn("Buy a desk", titles)

    def test_do_keep_archive(self):
        cfg = self.setup_trello()
        wp.save_backlog_state(self.root, {"parked": {"c1": {"until": "2026-12-01", "reason": "x"}}})
        sent = []
        send = lambda m, path, params, creds: sent.append((m, path, params)) or {}
        fetch = lambda path, creds: {"name": "Home", "lists": [{"id": "l1", "name": "Backlog"}, {"id": "l2", "name": "To do"}]}
        self.assertEqual(wp.backlog_act(self.root, cfg, "c1", "do", fetch=fetch, send=send)["moved_to"], "To do")
        self.assertEqual(sent[-1], ("PUT", "cards/c1", {"idList": "l2", "pos": "bottom"}))
        self.assertNotIn("c1", wp.load_backlog_state(self.root)["parked"])
        wp.backlog_act(self.root, cfg, "c3", "do", due="2026-12-20", send=send)
        self.assertEqual(sent[-1][2], {"due": "2026-12-20T12:00:00.000Z"})
        wp.backlog_act(self.root, cfg, "c3", "keep", send=send)
        self.assertEqual(sent[-1][1], "cards/c3/actions/comments")
        wp.backlog_act(self.root, cfg, "c3", "archive", send=send)
        self.assertEqual(sent[-1], ("PUT", "cards/c3", {"closed": "true"}))

    def test_backlog_review_setting_validated(self):
        self.configure()
        self.run_cli("set", "backlog_review", "3")
        self.assertIn("error", self.run_cli("set", "backlog_review", "-1", ok=False))
        self.assertIn("error", self.run_cli("set", "backlog_review", "\"five\"", ok=False))
        self.assertEqual(wp.load(self.root)["backlog_review"], 3)


if __name__ == "__main__":
    unittest.main()
