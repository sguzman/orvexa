"""Catalog-scoped conversation operations. No provider dispatch."""
from uuid import UUID

from orvexa.catalog import Catalog
from orvexa.journal import Event, Journal
from orvexa.projection import project


class Conversations:
    def __init__(self, catalog: Catalog):
        self.catalog = catalog
        self.path = catalog.path.with_name("events.sqlite")

    def history(self, project_id: str, session_id: str):
        self.catalog.require_session(project_id, session_id)
        conversation = UUID(session_id)
        journal = Journal(self.path)
        try:
            return project(conversation, journal.history(conversation))
        finally:
            journal.close()

    def author(self, project_id: str, session_id: str, event_id: str, text: str):
        self.catalog.require_session(project_id, session_id)
        if not isinstance(text, str) or not text.strip() or "\x00" in text:
            raise ValueError("invalid authored text")
        conversation = UUID(session_id)
        event = Event(id=UUID(event_id), conversation=conversation, kind="authored", text=text)
        journal = Journal(self.path)
        try:
            journal.append(event)
            return project(conversation, journal.history(conversation))
        finally:
            journal.close()
