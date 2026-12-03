import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import meeting_notes as mn  # noqa: E402

NOTE = {
    "title": "Weekly sync", "date": "2026-12-02", "time": "10:00", "attendees": ["Sam", "Alex"],
    "source": "drive:doc1", "url": "https://docs.example.com/doc1",
    "summary": "Agreed the release plan. Sam owns the draft.",
    "decisions": ["Ship on Friday"], "action_items": ["Sam: send the draft", "Alex: book the room"],
    "transcript": "https://docs.example.com/doc1-transcript",
}


class MeetingNotesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.env = mock.patch.dict(os.environ, {"MEETING_NOTES_TODAY": "2026-12-03"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def run_cli(self, *args):
        o, e = io.StringIO(), io.StringIO()
        with redirect_stdout(o), redirect_stderr(e):
            code = mn.main(["-C", str(self.root), *args])
        return code, (json.loads(o.getvalue()) if o.getvalue() else None), e.getvalue()

    def add(self, note):
        p = self.root / "in.json"
        p.write_text(json.dumps(note))
        code, data, err = self.run_cli("add", str(p))
        self.assertEqual(code, 0, err)
        return data

    def test_config_defaults_and_since(self):
        code, cfg, _ = self.run_cli("config")
        self.assertTrue(cfg["created"])
        self.assertEqual((cfg["dir"], cfg["lookback_days"]), ("meeting-notes", 7))
        self.assertTrue((self.root / ".meeting-notes.json").exists())
        self.assertEqual(self.run_cli("since", "gmail")[1], {"since": "2026-11-26", "first_run": True})
        self.run_cli("state", "gmail", "last_checked", "2026-12-02")
        self.assertEqual(self.run_cli("since", "gmail")[1], {"since": "2026-12-02", "first_run": False})

    def test_add_writes_the_note_and_the_index(self):
        r = self.add(NOTE)
        self.assertEqual(r["action"], "created")
        self.assertEqual(r["action_items"], ["Sam: send the draft", "Alex: book the room"])
        path = self.root / "meeting-notes/2026-12-02-weekly-sync.md"
        text = path.read_text()
        self.assertTrue(text.startswith('---\ntitle: "Weekly sync"\ndate: "2026-12-02"\n'))
        self.assertIn('attendees: ["Sam", "Alex"]', text)
        self.assertIn("- [ ] Sam: send the draft", text)
        meta, sections = mn.parse(text)
        self.assertEqual(meta["sources"], [{"id": "drive:doc1", "url": "https://docs.example.com/doc1"}])
        self.assertEqual(sections["Decisions"], "- Ship on Friday")
        self.assertEqual(sections["Notes"], "")
        index = (self.root / "meeting-notes/INDEX.md").read_text()
        self.assertIn("| 2026-12-02 10:00 | [Weekly sync](2026-12-02-weekly-sync.md) | Sam, Alex | "
                      "Agreed the release plan. |", index)

    def test_rerun_adds_nothing(self):
        self.add(NOTE)
        r = self.add(NOTE)
        self.assertEqual((r["action"], r["why"]), ("skipped", "already imported"))
        self.assertTrue(self.run_cli("seen", "drive:doc1")[1]["seen"])
        self.assertFalse(self.run_cli("seen", "gmail:t9")[1]["seen"])
        self.assertEqual(len(list((self.root / "meeting-notes").glob("*.md"))), 2)  # note + INDEX

    def test_two_sources_of_one_meeting_merge(self):
        self.add(NOTE)
        email = {"title": "Notes: Weekly sync", "date": "2026-12-02", "attendees": ["Alex", "Kim"],
                 "source": "gmail:t1", "url": "https://mail.example.com/t1",
                 "summary": "Recap.", "action_items": ["Sam: send the draft", "Kim: update the board"]}
        r = self.add(email)
        self.assertEqual(r["action"], "merged")
        meta, sections = mn.parse((self.root / "meeting-notes/2026-12-02-weekly-sync.md").read_text())
        self.assertEqual([s["id"] for s in meta["sources"]], ["drive:doc1", "gmail:t1"])
        self.assertEqual(meta["attendees"], ["Sam", "Alex", "Kim"])
        self.assertEqual(sections["Summary"], NOTE["summary"])  # the first summary stays
        self.assertEqual(mn.bullet_texts(sections["Action items"]),
                         ["Sam: send the draft", "Alex: book the room", "Kim: update the board"])
        self.assertTrue(self.run_cli("seen", "gmail:t1")[1]["seen"])

    def test_different_meetings_stay_apart(self):
        self.add(NOTE)
        self.assertEqual(self.add({**NOTE, "source": "drive:doc2", "time": "16:00"})["action"], "created")
        self.assertTrue((self.root / "meeting-notes/2026-12-02-weekly-sync-2.md").exists())
        self.assertEqual(self.add({**NOTE, "title": "Weekly review", "source": "drive:doc3"})["action"], "created")
        self.assertEqual(self.add({**NOTE, "date": "2026-12-03", "source": "drive:doc4"})["action"], "created")
        index = (self.root / "meeting-notes/INDEX.md").read_text().splitlines()
        rows = [l for l in index if l.startswith("| 2026")]
        self.assertTrue(rows[0].startswith("| 2026-12-03"))  # newest first
        self.assertTrue(rows[1].startswith("| 2026-12-02 16:00"))

    def test_ignore_sources_off_and_bad_input(self):
        (self.root / ".meeting-notes.json").write_text(json.dumps(
            {"ignore": ["1:1"], "sources": {"slack": False}}))
        self.assertEqual(self.add({**NOTE, "title": "Sam / Alex 1:1"})["why"], "ignored ('1:1')")
        p = self.root / "in.json"
        p.write_text(json.dumps({**NOTE, "source": "slack:123.456"}))
        code, _, err = self.run_cli("add", str(p))
        self.assertEqual(code, 1)
        self.assertIn("off", err)
        p.write_text(json.dumps({**NOTE, "date": "12/02/2026"}))
        self.assertIn("YYYY-MM-DD", self.run_cli("add", str(p))[2])

    def test_links_to_a_matching_meeting_file(self):
        (self.root / "meetings").mkdir()
        (self.root / "meetings/2026-12-02-weekly-sync.md").write_text("# Weekly sync\n")
        (self.root / ".meeting-notes.json").write_text(json.dumps({"meetings_dir": "meetings"}))
        r = self.add(NOTE)
        self.assertEqual(r["meeting"], "../meetings/2026-12-02-weekly-sync.md")
        self.assertIn('meeting: "../meetings/2026-12-02-weekly-sync.md"',
                      (self.root / "meeting-notes/2026-12-02-weekly-sync.md").read_text())
        self.assertIsNone(self.add({**NOTE, "title": "Budget review", "source": "gmail:t2"})["meeting"])

    def test_similar_titles(self):
        self.assertTrue(mn.similar("Notes by Gemini: Weekly sync", "Weekly sync"))
        self.assertFalse(mn.similar("Weekly sync", "Weekly review"))
        self.assertTrue(mn.similar("Design review - checkout flow", "Checkout flow design review"))


if __name__ == "__main__":
    unittest.main()
