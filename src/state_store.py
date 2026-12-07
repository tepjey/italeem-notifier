"""State persistence backends (local JSON file or private GitHub Gist)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import requests


@dataclass
class NotifierState:
    initialized: bool = False
    seen: dict[str, str] = field(default_factory=dict)
    last_checked: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "NotifierState":
        return cls(
            initialized=bool(data.get("initialized", False)),
            seen={str(k): str(v) for k, v in (data.get("seen") or {}).items()},
            last_checked=str(data.get("last_checked", "")),
        )

    def to_dict(self) -> dict:
        return {
            "initialized": self.initialized,
            "last_checked": datetime.now(timezone.utc).isoformat(),
            "seen": self.seen,
        }


class StateStore(Protocol):
    def load(self) -> NotifierState: ...
    def save(self, state: NotifierState) -> None: ...


class LocalJsonStateStore:
    """Stores seen activity IDs in a local JSON file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> NotifierState:
        if not self.path.exists():
            return NotifierState()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return NotifierState.from_dict(data)
        except (json.JSONDecodeError, OSError):
            return NotifierState()

    def save(self, state: NotifierState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(state.to_dict(), indent=2, sort_keys=True),
            encoding="utf-8",
        )


class GistStateStore:
    """Stores seen activity IDs in a private GitHub Gist for cloud runs."""

    API_URL = "https://api.github.com/gists"

    def __init__(self, gist_id: str, token: str, filename: str = "italeem_state.json") -> None:
        self.gist_id = gist_id
        self.token = token
        self.filename = filename
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        )

    def load(self) -> NotifierState:
        resp = self.session.get(f"{self.API_URL}/{self.gist_id}", timeout=20)
        resp.raise_for_status()
        files = resp.json().get("files", {})
        file_entry = files.get(self.filename)
        if not file_entry or not file_entry.get("content"):
            return NotifierState()
        try:
            data = json.loads(file_entry["content"])
            return NotifierState.from_dict(data)
        except json.JSONDecodeError:
            return NotifierState()

    def save(self, state: NotifierState) -> None:
        payload = {
            "files": {
                self.filename: {
                    "content": json.dumps(state.to_dict(), indent=2, sort_keys=True)
                }
            }
        }
        resp = self.session.patch(f"{self.API_URL}/{self.gist_id}", json=payload, timeout=20)
        resp.raise_for_status()


def create_state_store(state_file: str, gist_id: str | None, gist_token: str | None) -> StateStore:
    if gist_id and gist_token:
        return GistStateStore(gist_id=gist_id, token=gist_token)
    return LocalJsonStateStore(state_file)
