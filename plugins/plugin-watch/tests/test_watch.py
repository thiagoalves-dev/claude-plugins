import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import watch  # noqa: E402


def write(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj))


class WatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.cfg = root / "cfg"
        self.market = root / "market"
        write(self.market / ".claude-plugin/marketplace.json", {"name": "me", "plugins": [
            {"name": "todo", "source": "./plugins/todo", "version": "0.7.0"},
            {"name": "watch", "source": "./plugins/watch"},
        ]})
        write(self.market / "plugins/watch/.claude-plugin/plugin.json", {"name": "watch", "version": "0.2.0"})
        write(self.cfg / "plugins/known_marketplaces.json", {
            "me": {"source": {"source": "directory", "path": str(self.market)}},
            "gh": {"source": {"source": "github", "repo": "someone/plugins"}},
        })
        write(self.cfg / "plugins/installed_plugins.json", {"version": 2, "plugins": {
            "todo@me": [{"scope": "user", "version": "0.6.0"}],
            "watch@me": [{"scope": "user", "version": "0.2.0"}],
        }})

    def tearDown(self):
        self.tmp.cleanup()

    def test_versions(self):
        self.assertTrue(watch.is_newer("0.10.0", "0.9.1"))
        self.assertFalse(watch.is_newer("0.7.0", "0.7.0"))
        self.assertFalse(watch.is_newer(None, "0.7.0"))
        self.assertTrue(watch.is_newer("1.0.0", "1.0.0-beta"))
        self.assertFalse(watch.is_newer("1.0.0-beta", "1.0.0"))
        self.assertTrue(watch.is_newer("2.1.0", "4174ba8e4f2b"))  # sha install, now versioned

    def test_directory_marketplace_report(self):
        report = {r["plugin"]: r for r in watch.check(self.cfg)}
        self.assertEqual((report["todo@me"]["latest"], report["todo@me"]["behind"]), ("0.7.0", True))
        self.assertEqual((report["watch@me"]["latest"], report["watch@me"]["behind"]), ("0.2.0", False))

    def test_hook_output_only_when_behind(self):
        out = watch.hook_output(watch.check(self.cfg))
        self.assertIn("todo@me 0.6.0 → 0.7.0", out["systemMessage"])
        self.assertIn("/plugin marketplace update me · /plugin update todo@me", out["systemMessage"])
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "SessionStart")
        write(self.cfg / "plugins/installed_plugins.json", {"plugins": {"todo@me": [{"version": "0.7.0"}]}})
        self.assertIsNone(watch.hook_output(watch.check(self.cfg)))

    def test_remote_lookups_are_cached_for_a_day(self):
        write(self.cfg / "plugins/installed_plugins.json", {"plugins": {"x@gh": [{"version": "1.0.0"}]}})
        calls = []

        def fake_reader(market):
            def read(path):
                calls.append(path)
                return json.dumps({"plugins": [{"name": "x", "version": "1.1.0"}]})
            return read, True

        r = watch.check(self.cfg, now=1000, reader=fake_reader)
        self.assertTrue(r[0]["behind"])
        watch.check(self.cfg, now=1000 + 3600, reader=fake_reader)  # cached
        self.assertEqual(len(calls), 1)
        watch.check(self.cfg, now=1000 + watch.CACHE_TTL + 1, reader=fake_reader)  # expired
        self.assertEqual(len(calls), 2)
        watch.check(self.cfg, now=1000 + watch.CACHE_TTL + 2, force=True, reader=fake_reader)
        self.assertEqual(len(calls), 3)

    def test_broken_files_are_silent(self):
        (self.cfg / "plugins/installed_plugins.json").write_text("{not json")
        self.assertEqual(watch.check(self.cfg), [])
        import os
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.cfg)
        try:
            self.assertEqual(watch.main([]), 0)
        finally:
            del os.environ["CLAUDE_CONFIG_DIR"]

    def test_unreadable_marketplace_means_unknown(self):
        write(self.cfg / "plugins/installed_plugins.json", {"plugins": {"y@nowhere": [{"version": "1.0.0"}]}})
        r = watch.check(self.cfg)
        self.assertEqual((r[0]["latest"], r[0]["behind"]), (None, False))


if __name__ == "__main__":
    unittest.main()
