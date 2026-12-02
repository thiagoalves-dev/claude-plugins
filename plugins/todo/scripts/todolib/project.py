"""Per-project settings (.todo.json) and sync state (.todo-state.json).

.todo.json lives at the project root:

    {
      "file": "todo.md",                 # the list, relative to the project root
      "rules": ["Shipping items go right after overdue ones"],
      "integrations": {
        "trello": {"enabled": true, "credentials": "integrations/trello.env", ...}
      }
    }
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
from typing import Optional

from .model import TodoList, parse, render

CONFIG_NAME = ".todo.json"
STATE_NAME = ".todo-state.json"


class NoProject(RuntimeError):
    pass


def today() -> dt.date:
    override = os.environ.get("TODO_TODAY")
    return dt.date.fromisoformat(override) if override else dt.date.today()


def find_root(start: Optional[str] = None) -> Path:
    p = Path(start or os.getcwd()).resolve()
    for d in [p] + list(p.parents):
        if (d / CONFIG_NAME).is_file():
            return d
    raise NoProject(f"no {CONFIG_NAME} found from {p} upward — run /todo:connect to set this project up")


class Project:
    def __init__(self, root: Path):
        self.root = root
        self.config_path = root / CONFIG_NAME
        self.state_path = root / STATE_NAME
        self.config = json.loads(self.config_path.read_text())
        self.config.setdefault("file", "todo.md")
        self.config.setdefault("rules", [])
        self.config.setdefault("integrations", {})

    @classmethod
    def load(cls, start: Optional[str] = None) -> "Project":
        return cls(find_root(start))

    @classmethod
    def init(cls, root: Path, file: str) -> "Project":
        cfg = root / CONFIG_NAME
        if not cfg.exists():
            cfg.write_text(json.dumps({"file": file,
                                       "rules": [], "integrations": {}}, indent=2) + "\n")
        proj = cls(root)
        if not proj.list_path.exists():
            proj.list_path.parent.mkdir(parents=True, exist_ok=True)
            proj.save_list(parse(""))
        return proj

    @property
    def list_path(self) -> Path:
        return self.root / self.config["file"]

    def load_list(self) -> TodoList:
        return parse(self.list_path.read_text() if self.list_path.exists() else "")

    def save_list(self, todo: TodoList) -> None:
        self.list_path.write_text(render(todo))

    def save_config(self) -> None:
        self.config_path.write_text(json.dumps(self.config, indent=2, ensure_ascii=False) + "\n")

    def state(self) -> dict:
        return json.loads(self.state_path.read_text()) if self.state_path.exists() else {}

    def save_state(self, state: dict) -> None:
        self.state_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")

    def integration(self, name: str) -> dict:
        return self.config["integrations"].get(name, {})
