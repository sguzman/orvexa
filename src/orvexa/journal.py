"""Minimal synthetic event journal. No external dispatch capability."""
from pathlib import Path
import sqlite3
from typing import Literal, Iterable
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class Event(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version: Literal[1] = 1
    id: UUID = Field(default_factory=uuid4)
    conversation: UUID
    kind: Literal["authored", "mock_response"]
    text: str


class Journal:
    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, "
            "id TEXT UNIQUE NOT NULL, owner TEXT NOT NULL, payload TEXT NOT NULL)"
        )
        self._db.execute("CREATE INDEX IF NOT EXISTS events_owner_seq ON events(owner, seq)")
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    def append(self, event: Event) -> None:
        self.append_many([event])

    def append_many(self, events: Iterable[Event]) -> None:
        """Commit a local batch atomically; exact duplicate identities are no-ops."""
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            for event in events:
                self._append_one(Event.model_validate(event.model_dump()))

    def _append_one(self, event: Event) -> None:
        payload = event.model_dump_json()
        row = self._db.execute(
            "SELECT payload FROM events WHERE id = ?", (str(event.id),)
        ).fetchone()
        if row is not None:
            if row[0] != payload:
                raise ValueError("event identity conflict")
            return
        self._db.execute(
            "INSERT INTO events (id, owner, payload) VALUES (?, ?, ?)",
            (str(event.id), str(event.conversation), payload),
        )

    def history(self, conversation: UUID) -> list[Event]:
        rows = self._db.execute(
            "SELECT id, payload FROM events WHERE owner = ? ORDER BY seq",
            (str(conversation),),
        )
        records = rows.fetchall()
        events = [Event.model_validate_json(row[1]) for row in records]
        if any(event.conversation != conversation or str(event.id) != row[0]
               for event, row in zip(events, records)):
            raise ValueError("journal ownership mismatch")
        return events


def mock_turn(journal: Journal, conversation: UUID, text: str) -> None:
    journal.append(Event(conversation=conversation, kind="authored", text=text))
    journal.append(Event(conversation=conversation, kind="mock_response",
                         text=f"[local mock] {text}"))
