import base64
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import plugin_requests as pr  # noqa: E402


class FakeGitHub:
    """A tiny stand-in for `gh api` over one repo's folder."""

    def __init__(self, repo, folder, files):
        self.repo, self.folder, self.files, self.puts = repo, folder, dict(files), []

    def __call__(self, args, stdin=None):
        base = f"repos/{self.repo}/contents/{self.folder}"
        if args[:2] == ["-X", "PUT"]:
            body = json.loads(stdin)
            name = args[2].rsplit("/", 1)[-1]
            self.files[name] = base64.b64decode(body["content"]).decode()
            self.puts.append((name, body["message"]))
            return "{}"
        path = args[0]
        if path == base:
            return json.dumps([{"name": n, "type": "file"} for n in self.files])
        name = path.rsplit("/", 1)[-1]
        if name not in self.files:
            return None
        if "Accept: application/vnd.github.raw" in args:
            return self.files[name]
        return json.dumps({"sha": "abc"})


class RequestsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.env = mock.patch.dict(os.environ, {"PLUGIN_WATCH_TODAY": "2026-12-02"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def run_cli(self, project, *args, api=pr.gh):
        o, e = io.StringIO(), io.StringIO()
        with redirect_stdout(o), redirect_stderr(e):
            code = pr.main(["-C", str(project), *args], api=api)
        return code, o.getvalue(), e.getvalue()

    def test_new_writes_a_request_file(self):
        code, out, _ = self.run_cli(self.root, "new", "--plugin", "todo", "--title", "Dedupe Gmail threads",
                                    "--installed", "0.8.0", "--problem", "Same thread added twice.",
                                    "--public", "A thread can be added twice.")
        self.assertEqual(code, 0)
        path = Path(json.loads(out)["file"])
        self.assertEqual(path, self.root / "plugin-requests/2026-12-02-dedupe-gmail-threads.md")
        r = pr.parse(path.read_text())
        self.assertEqual(r["fields"]["Status"], "open")
        self.assertEqual(r["fields"]["Installed"], "0.8.0")
        self.assertEqual(r["sections"]["Public summary"], "A thread can be added twice.")
        self.assertEqual(r["sections"]["Expected"], "—")
        # same title the same day: a second file, not an overwrite
        self.run_cli(self.root, "new", "--plugin", "todo", "--title", "Dedupe Gmail threads")
        self.assertTrue((self.root / "plugin-requests/2026-12-02-dedupe-gmail-threads-2.md").exists())

    def test_list_and_done_over_github(self):
        user = self.root / "user"
        user.mkdir()
        self.run_cli(user, "new", "--plugin", "todo", "--title", "Dedupe Gmail threads")
        name = "2026-12-02-dedupe-gmail-threads.md"
        fake = FakeGitHub("acme/assistant", "plugin-requests",
                          {name: (user / "plugin-requests" / name).read_text()})
        dev = self.root / "dev"
        dev.mkdir()
        (dev / ".plugin-watch.json").write_text(json.dumps(
            {"request_sources": ["acme/assistant:plugin-requests"]}))

        rows = json.loads(self.run_cli(dev, "list", "--json", api=fake)[1])
        self.assertEqual([(r["id"], r["plugin"], r["status"]) for r in rows],
                         [("assistant/2026-12-02-dedupe-gmail-threads", "todo", "open")])
        self.assertIn("`assistant/2026-12-02-dedupe-gmail-threads` Dedupe Gmail threads",
                      self.run_cli(dev, "list", api=fake)[1])

        code, _, err = self.run_cli(dev, "done", "2026-12-02-dedupe-gmail-threads", "--version", "todo 0.9.0",
                                    api=fake)
        self.assertEqual(code, 0, err)
        r = pr.parse(fake.files[name])
        self.assertEqual((r["fields"]["Status"], r["fields"]["Done in"], r["fields"]["Closed"]),
                         ("done", "todo 0.9.0", "2026-12-02"))
        self.assertIn("done in todo 0.9.0", fake.puts[0][1])
        self.assertEqual(json.loads(self.run_cli(dev, "list", "--json", api=fake)[1]), [])
        self.assertEqual(len(json.loads(self.run_cli(dev, "list", "--all", "--json", api=fake)[1])), 1)

    def test_local_folder_source_and_unknown_id(self):
        other = self.root / "other"
        other.mkdir()
        self.run_cli(other, "new", "--plugin", "sprint", "--title", "Carry keeps order")
        dev = self.root / "dev"
        dev.mkdir()
        (dev / ".plugin-watch.json").write_text(json.dumps(
            {"request_sources": [{"name": "other", "dir": str(other / "plugin-requests")}]}))
        self.assertEqual(self.run_cli(dev, "done", "other/2026-12-02-carry-keeps-order")[0], 0)
        self.assertIn("| Status | done |", (other / "plugin-requests/2026-12-02-carry-keeps-order.md").read_text())
        code, _, err = self.run_cli(dev, "done", "nope")
        self.assertEqual(code, 1)
        self.assertIn("no request", err)

    def test_hook_only_on_the_dev_side_and_never_fails(self):
        self.run_cli(self.root, "new", "--plugin", "todo", "--title", "Something")
        self.assertIsNone(pr.hook_output(pr.Project(self.root)))  # no request_sources: silent
        (self.root / ".plugin-watch.json").write_text(json.dumps(
            {"request_sources": ["acme/assistant:plugin-requests"]}))
        broken = lambda args, stdin=None: None  # noqa: E731 — gh unavailable
        code, out, _ = self.run_cli(self.root, "hook", api=broken)  # unreachable source: the rest still show
        self.assertEqual(code, 0)
        self.assertIn("1 from here", out)
        with mock.patch.object(pr.Project, "requests", side_effect=ValueError("boom")):
            self.assertEqual(self.run_cli(self.root, "hook")[:2], (0, ""))  # any error: silent
        fake = FakeGitHub("acme/assistant", "plugin-requests", {})
        o = pr.hook_output(pr.Project(self.root, fake))
        self.assertIn("Open plugin requests (1 from here): todo: Something", o["systemMessage"])
        self.assertEqual(o["hookSpecificOutput"]["hookEventName"], "SessionStart")


if __name__ == "__main__":
    unittest.main()
