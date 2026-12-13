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
        self.assertEqual(r["settings"]["work_hours_per_day"], 7)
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
        self.assertEqual(mon["short_h"], 5.0)        # 7h configured, only 2h of room

    def test_hours_preselected_from_config(self):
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


class GridTest(Base):
    def test_rows_follow_real_times_one_item_per_cell(self):
        self.configure(block_title="Office", work_event_calendars=["Job"],
                       grid_hide=["Hold"], grid_totals=["Office", "Client project"],
                       grid_groups=[{"titles": ["Go to gym", "Gym"], "label": "Gym"},
                                    {"titles": ["Breakfast", "Reading"], "label": "Breakfast · Reading"}])
        events = self.write("events.json", [
            ev("Go to gym", "2026-12-07T07:00:00-06:00", "2026-12-07T07:15:00-06:00"),
            ev("Gym", "2026-12-07T07:15:00-06:00", "2026-12-07T08:30:00-06:00"),
            ev("Breakfast", "2026-12-07T08:45:00-06:00", "2026-12-07T09:00:00-06:00"),
            ev("Reading", "2026-12-07T09:00:00-06:00", "2026-12-07T09:15:00-06:00"),
            ev("Standup", "2026-12-07T10:45:00-06:00", "2026-12-07T11:00:00-06:00", "Job"),
            ev("Hold", "2026-12-08T12:00:00-06:00", "2026-12-08T13:00:00-06:00", "Job"),
            ev("Dentist", "2026-12-08T12:00:00-06:00", "2026-12-08T13:00:00-06:00"),
            ev("Client project", "2026-12-12T10:00:00-06:00", "2026-12-12T12:00:00-06:00"),
            ev("Holiday", "2026-12-09", "2026-12-10", all_day=True),
        ])
        blocks = self.write("blocks.json", [
            {"start": "2026-12-07T10:00-06:00", "end": "2026-12-07T12:00-06:00", "title": "Office"}])
        g = self.run_cli("grid", events, "--blocks", blocks)
        lines = g["markdown"].splitlines()
        self.assertEqual(lines[0], "| Time | Mon 7 | Tue 8 | Wed 9 | Thu 10 | Fri 11 | Sat 12 | Sun 13 |")
        self.assertEqual(lines[2], "| 07:00–08:30 | Gym | — | — | — | — | — | — |")              # pieces joined
        self.assertEqual(lines[3], "| 08:45–09:15 | Breakfast · Reading | — | — | — | — | — | — |")  # gap 08:30–08:45 left out
        self.assertEqual(lines[4], "| 10:00–10:45 | **Office** | — | — | — | — | Client project | — |")
        self.assertEqual(lines[5], "| 10:45–11:00 | ⚠️ **Office** + Standup | — | — | — | — | Client project | — |")
        self.assertEqual(lines[6], "| 11:00–12:00 | **Office** | — | — | — | — | Client project | — |")
        self.assertEqual(lines[7], "| 12:00–13:00 | — | Dentist | — | — | — | — | — |")         # hold hidden
        self.assertTrue(lines[-1].startswith("| **Total** | Office 2 |"))                          # standup inside: once
        self.assertEqual(g["totals"][5], {"date": "2026-12-12", "Client project": 2.0})
        self.assertEqual(g["totals"][1], {"date": "2026-12-08"})                                   # hold inside Dentist: out of office

    def test_hidden_work_events_count_in_total(self):
        self.configure(block_title="Office", work_event_calendars=["Job"], grid_hide=["Busy"])
        events = self.write("events.json", [
            ev("Busy", "2026-12-07T13:00:00-06:00", "2026-12-07T14:00:00-06:00", "Job"),
            ev("Busy", "2026-12-08T12:00:00-06:00", "2026-12-08T13:00:00-06:00", "Job"),
            ev("English class", "2026-12-08T12:00:00-06:00", "2026-12-08T12:50:00-06:00"),
        ])
        blocks = self.write("blocks.json", [
            {"start": "2026-12-07T10:00-06:00", "end": "2026-12-07T12:00-06:00", "title": "Office"}])
        g = self.run_cli("grid", events, "--blocks", blocks)
        self.assertEqual(g["totals"][0], {"date": "2026-12-07", "Office": 3.0})   # hidden meeting counted
        self.assertEqual(g["totals"][1], {"date": "2026-12-08"})                  # out-of-office hold not counted
        self.assertNotIn("Busy", g["markdown"])
        plan = self.run_cli("plan", events, "--start", "2026-12-07", "--hours", "7", "--workdays", "mon,tue")
        self.assertEqual([d["work_from_events_h"] for d in plan["days"]], [1.0, 0])

    def test_identical_rows_merge(self):
        self.configure()
        events = self.write("events.json", [
            ev("Work", "2026-12-07T10:00:00-06:00", "2026-12-07T12:00:00-06:00"),
            ev("Work", "2026-12-08T10:00:00-06:00", "2026-12-08T12:00:00-06:00"),
            ev("Call", "2026-12-08T11:00:00-06:00", "2026-12-08T11:30:00-06:00"),
        ])
        lines = self.run_cli("grid", events)["markdown"].splitlines()
        self.assertEqual(lines[2], "| 10:00–11:00 | Work | Work | — | — | — | — | — |")
        self.assertEqual(lines[3], "| 11:00–11:30 | Work | ⚠️ Work + Call | — | — | — | — | — |")
        self.assertEqual(lines[4], "| 11:30–12:00 | Work | Work | — | — | — | — | — |")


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


if __name__ == "__main__":
    unittest.main()
