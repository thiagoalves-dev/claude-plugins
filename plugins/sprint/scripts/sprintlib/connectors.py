"""The tools a project can take its sprint work from.

Each connector says what the tool calls a work item (Jira: ticket, Linear: issue), which session
connector reads it, which settings it needs and how to build an item's link. Fetching is done by
the agent through the session's connector, following references/connectors/<name>.md.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass(frozen=True)
class Connector:
    name: str
    label: str
    noun: str
    plural: str
    sprint_word: str
    session_connector: str
    settings: Dict[str, str] = field(default_factory=dict)
    required: tuple = ()
    url_template: str = ""
    id_pattern: str = r"^[A-Z][A-Z0-9]+-\d+$"
    priorities: tuple = ()  # the tool's priority names, highest first

    def url(self, settings: dict, item_id: str) -> Optional[str]:
        try:
            return self.url_template.format(id=item_id, **settings)
        except (KeyError, IndexError):
            return None

    def valid_id(self, item_id: str) -> bool:
        return re.match(self.id_pattern, item_id) is not None

    def describe(self) -> dict:
        return {
            "name": self.name, "label": self.label, "noun": self.noun, "plural": self.plural,
            "sprint_word": self.sprint_word, "session_connector": self.session_connector,
            "settings": dict(self.settings), "required": list(self.required),
            "priorities": list(self.priorities),
        }


REGISTRY: Dict[str, Connector] = {
    "jira": Connector(
        name="jira", label="Jira", noun="ticket", plural="tickets", sprint_word="sprint",
        session_connector="Atlassian",
        settings={
            "site": "Atlassian site host, e.g. acme.atlassian.net",
            "project": "Project key, e.g. PROJ",
            "board": "Board id whose active sprint is the current one, e.g. 12",
            "filter": "Optional JQL for 'my tickets' (default: assignee = currentUser())",
        },
        required=("site", "project", "board"),
        url_template="https://{site}/browse/{id}",
        priorities=("Highest", "High", "Medium", "Low", "Lowest"),
    ),
    "linear": Connector(
        name="linear", label="Linear", noun="issue", plural="issues", sprint_word="cycle",
        session_connector="Linear",
        settings={
            "workspace": "Workspace url key, e.g. acme (linear.app/acme)",
            "team": "Team key, e.g. ENG",
            "filter": "Optional: whose issues count as mine (default: assigned to me)",
        },
        required=("workspace", "team"),
        url_template="https://linear.app/{workspace}/issue/{id}",
        priorities=("Urgent", "High", "Medium", "Low"),
    ),
}


def get(name: str) -> Connector:
    try:
        return REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown connector {name!r}; supported: {', '.join(sorted(REGISTRY))}")
