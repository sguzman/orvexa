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

    def submit_draft(self, project_id, session_id, event_id, text):
        """Local-only intent protocol; safe to resume after process termination."""
        if not isinstance(text, str) or not text.strip() or "\x00" in text:
            raise ValueError("invalid authored text")
        UUID(event_id)
        self.catalog.stage_author(project_id, session_id, event_id, text)
        messages = self.author(project_id, session_id, event_id, text)
        self.catalog.finish_author(project_id, session_id, event_id, text)
        return messages

    def recover_authors(self):
        """Replay only previously staged LOCAL intents; never dispatch a provider."""
        for project_id, session_id, event_id, text in self.catalog.pending_authors():
            self.author(project_id, session_id, event_id, text)
            self.catalog.finish_author(project_id, session_id, event_id, text)

    def search(self, project_id, session_id, query):
        """Literal Unicode casefolded substring search, scoped to one conversation."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("empty search query")
        needle = query.casefold()
        return tuple(m for m in self.history(project_id, session_id) if needle in m.text.casefold())

    def export_history(self, project_id, session_id):
        """Versioned JSONL of authoritative events, not a lossy rendered transcript."""
        self.catalog.require_session(project_id, session_id)
        journal = Journal(self.path)
        try:
            return "".join(e.model_dump_json() + "\n" for e in journal.history(UUID(session_id)))
        finally:
            journal.close()
