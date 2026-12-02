#!/usr/bin/env python3
"""plugin-watch — tell the person when an installed Claude Code plugin is behind its marketplace.

Run by the SessionStart hook (hooks/hooks.json) and by /plugin-watch:check.

  watch.py            hook mode: prints hook JSON only when something is behind (silent otherwise)
  watch.py --check    forces a fresh look and prints a JSON report of every installed plugin

Where it reads (the Claude Code config dir: $CLAUDE_CONFIG_DIR, else ~/.claude):
  plugins/installed_plugins.json   what's installed, and which version
  plugins/known_marketplaces.json  where each marketplace lives (github repo, git url, directory)

Latest versions come from each marketplace's .claude-plugin/marketplace.json (the entry's
"version", else the plugin's own .claude-plugin/plugin.json): a directory marketplace is read from
disk; a GitHub one from raw.githubusercontent.com, then `gh api` (private repos), then the local
copy Claude Code keeps. Remote lookups are cached for 24 hours per machine, so a session start
costs one network round per marketplace per day at most. Every failure is silent in hook mode:
this must never get in the way of starting a session.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

CACHE_TTL = 24 * 3600
TIMEOUT = 4


def config_dir() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser()


def cache_path(cfg: Path) -> Path:
    return cfg / "plugin-watch" / "cache.json"


def read_json(path: Path):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return None


SHA = re.compile(r"^[0-9a-f]{7,40}$")


def version_key(v: str) -> Tuple:
    """Semver-ish: numeric core, and a release sorts above its pre-releases (1.0.0 > 1.0.0-beta)."""
    core, _, pre = (v or "").partition("-")
    nums = tuple(int(n) for n in re.findall(r"\d+", core))
    pre_key = tuple((0, int(p)) if p.isdigit() else (-1, p) for p in re.findall(r"\d+|[A-Za-z]+", pre))
    return (nums, 1 if not pre else 0, pre_key)


def is_newer(latest: Optional[str], installed: Optional[str]) -> bool:
    if not latest or not installed or latest == installed:
        return False
    if SHA.match(installed):
        # Installed before the plugin had a version (Claude Code records the git sha then); the
        # marketplace now names a release, so updating brings it onto a versioned build.
        return not SHA.match(latest)
    return version_key(latest) > version_key(installed)


# ---- fetching ---------------------------------------------------------------------------------

def http_get(url: str) -> Optional[str]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "plugin-watch"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.read().decode("utf-8")
    except Exception:
        return None


def gh_get(repo: str, path: str) -> Optional[str]:
    try:
        r = subprocess.run(["gh", "api", f"repos/{repo}/contents/{path}", "-H",
                            "Accept: application/vnd.github.raw"],
                           capture_output=True, text=True, timeout=TIMEOUT * 2)
        return r.stdout if r.returncode == 0 else None
    except Exception:
        return None


def github_reader(repo: str, local: Optional[Path]) -> Callable[[str], Optional[str]]:
    def read(path: str) -> Optional[str]:
        text = http_get(f"https://raw.githubusercontent.com/{repo}/HEAD/{path}") or gh_get(repo, path)
        if text is None and local is not None:
            p = local / path
            text = p.read_text() if p.is_file() else None
        return text
    return read


def directory_reader(root: Path) -> Callable[[str], Optional[str]]:
    def read(path: str) -> Optional[str]:
        p = root / path
        return p.read_text() if p.is_file() else None
    return read


def reader_for(market: dict) -> Tuple[Optional[Callable[[str], Optional[str]]], bool]:
    """(reader, remote?) for a known_marketplaces entry."""
    src = market.get("source") or {}
    local = Path(market["installLocation"]) if market.get("installLocation") else None
    kind = src.get("source")
    if kind == "directory" and src.get("path"):
        return directory_reader(Path(src["path"])), False
    if kind == "github" and src.get("repo"):
        return github_reader(src["repo"], local), True
    m = re.match(r"(?:https://github\.com/|git@github\.com:)([^/]+/[^/.]+)", src.get("url") or "")
    if m:
        return github_reader(m.group(1), local), True
    if local is not None:  # other git hosts: the local copy is the best we have
        return directory_reader(local), False
    return None, False


def latest_versions(read: Callable[[str], Optional[str]]) -> Dict[str, str]:
    """{plugin name: latest version} from a marketplace."""
    try:
        market = json.loads(read(".claude-plugin/marketplace.json") or "null")
    except ValueError:
        return {}
    out = {}
    for entry in (market or {}).get("plugins", []):
        name, version = entry.get("name"), entry.get("version")
        src = entry.get("source")
        if not version and isinstance(src, str) and src.startswith("./"):
            try:
                version = json.loads(read(f"{src[2:].rstrip('/')}/.claude-plugin/plugin.json") or "null").get("version")
            except (ValueError, AttributeError):
                version = None
        if name and version:
            out[name] = version
    return out


# ---- the check ----------------------------------------------------------------------------------

def installed_plugins(cfg: Path) -> Dict[str, str]:
    """{"name@marketplace": installed version} (highest version when installed in several scopes)."""
    data = read_json(cfg / "plugins" / "installed_plugins.json") or {}
    plugins = data.get("plugins", data) if isinstance(data, dict) else {}
    out = {}
    for key, installs in plugins.items():
        if isinstance(installs, dict):
            installs = [installs]
        versions = [i.get("version") for i in installs or [] if isinstance(i, dict) and i.get("version")]
        if versions and "@" in key:
            out[key] = max(versions, key=version_key)
    return out


def check(cfg: Path, force: bool = False, now: Optional[float] = None,
          reader: Callable[[dict], Tuple] = reader_for) -> List[dict]:
    now = time.time() if now is None else now
    installed = installed_plugins(cfg)
    markets = read_json(cfg / "plugins" / "known_marketplaces.json") or {}
    cache = read_json(cache_path(cfg)) or {}
    dirty = False
    latest: Dict[str, Dict[str, str]] = {}
    for mkt in sorted({k.split("@", 1)[1] for k in installed}):
        entry = cache.get(mkt)
        if not force and entry and now - entry.get("at", 0) < CACHE_TTL:
            latest[mkt] = entry.get("versions", {})
            continue
        read, remote = reader(markets.get(mkt, {}))
        versions = latest_versions(read) if read else {}
        latest[mkt] = versions
        if remote and versions:
            cache[mkt] = {"at": now, "versions": versions}
            dirty = True
    if dirty:
        try:
            cache_path(cfg).parent.mkdir(parents=True, exist_ok=True)
            cache_path(cfg).write_text(json.dumps(cache, indent=2) + "\n")
        except OSError:
            pass
    report = []
    for key, version in sorted(installed.items()):
        name, mkt = key.split("@", 1)
        new = latest.get(mkt, {}).get(name)
        report.append({"plugin": key, "installed": version, "latest": new,
                       "behind": is_newer(new, version)})
    return report


def hook_output(report: List[dict]) -> Optional[dict]:
    behind = [r for r in report if r["behind"]]
    if not behind:
        return None
    lines = [f"{r['plugin']} {r['installed']} → {r['latest']}" for r in behind]
    markets = sorted({r["plugin"].split("@", 1)[1] for r in behind})
    cmds = [f"/plugin marketplace update {m}" for m in markets] + [f"/plugin update {r['plugin']}" for r in behind]
    msg = ("Plugin updates available: " + "; ".join(lines) + ". Run " + " · ".join(cmds)
           + ", then restart the session.")
    return {
        "systemMessage": msg,
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": (
                "plugin-watch: " + msg + " Tell the person in one line at the start of your first "
                "reply (before anything else), with the commands. Don't run them yourself."),
        },
    }


def main(argv: List[str]) -> int:
    cfg = config_dir()
    if "--check" in argv:
        print(json.dumps({"config_dir": str(cfg), "plugins": check(cfg, force=True)}, indent=2, ensure_ascii=False))
        return 0
    try:
        out = hook_output(check(cfg))
    except Exception:
        return 0  # never block a session start
    if out:
        print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
