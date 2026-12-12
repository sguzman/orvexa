"""Durable turn observations, sharing the existing private event database."""
import sqlite3
from contextlib import closing
from uuid import UUID, uuid4

from orvexa.turns import TurnEvent, project_turn
from orvexa.journal import Event, Journal


class TurnStore:
    def __init__(self, catalog):
        self.catalog = catalog
        self.path = catalog.path.with_name("events.sqlite")

    def connect(self):
        # Initialize the existing v1 conversation table without changing its format.
        Journal(self.path).close()
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute("""CREATE TABLE IF NOT EXISTS turn_events (
                    seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
                    session TEXT NOT NULL, turn TEXT NOT NULL, payload TEXT NOT NULL)""")
                db.execute("CREATE INDEX IF NOT EXISTS turn_session_seq ON turn_events(session,turn,seq)")
                db.execute("CREATE INDEX IF NOT EXISTS turn_identity ON turn_events(turn,seq)")
            return db
        except Exception:
            db.close()
            raise

    def _events(self, db, turn):
        rows = db.execute("SELECT id,session,payload FROM turn_events WHERE turn=? ORDER BY seq",
                          (str(turn),)).fetchall()
        events = [TurnEvent.model_validate_json(row[2]) for row in rows]
        if any(str(e.id) != row[0] or str(e.session) != row[1] or str(e.turn) != str(turn)
               for e, row in zip(events, rows)):
            raise ValueError("turn index mismatch")
        return events

    def append_turn(self, project, session, event):
        self.catalog.require_session(project, session)
        event = TurnEvent.model_validate(event.model_dump())
        if str(event.session) != session:
            raise ValueError("foreign session")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT owner,payload FROM events WHERE id=?", (str(event.authored),)).fetchone()
            if row is None or row[0] != session:
                raise ValueError("authored event missing or foreign")
            authored = Event.model_validate_json(row[1])
            if authored.id != event.authored or authored.conversation != event.session or authored.kind != "authored":
                raise ValueError("invalid authored event")
            previous = self._events(db, event.turn)
            duplicate = db.execute("SELECT session,turn,payload FROM turn_events WHERE id=?", (str(event.id),)).fetchone()
            payload = event.model_dump_json()
            if duplicate is not None:
                if duplicate != (session, str(event.turn), payload):
                    raise ValueError("turn event identity conflict")
                return project_turn(previous)
            if event.kind == "intent" and not previous:
                for (other,) in db.execute("SELECT DISTINCT turn FROM turn_events WHERE session=?", (session,)):
                    existing = project_turn(self._events(db, other))
                    if existing.state in ("intent", "dispatch", "chunk"):
                        raise ValueError("session already has an active turn")
                    if existing.authored == event.authored:
                        raise ValueError("authored message already has a turn")
            view = project_turn(previous + [event])
            db.execute("INSERT INTO turn_events(id,session,turn,payload) VALUES(?,?,?,?)",
                       (str(event.id), session, str(event.turn), payload))
            return view

    def turn_view(self, project, session, turn):
        self.catalog.require_session(project, session)
        with closing(self.connect()) as db:
            events = self._events(db, UUID(str(turn)))
            if not events or str(events[0].session) != session:
                raise ValueError("unknown or foreign turn")
            return project_turn(events)

    def recover_turns(self):
        """Startup only: close interrupted observations without ever dispatching."""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            turns = db.execute("SELECT DISTINCT turn FROM turn_events").fetchall()
            for (turn,) in turns:
                events = self._events(db, turn)
                view = project_turn(events)
                if view.state not in ("intent", "dispatch", "chunk"):
                    continue
                event = TurnEvent(id=uuid4(), session=view.session, turn=view.turn,
                                  authored=view.authored,
                                  kind="failed" if view.state == "intent" else "unknown")
                project_turn(events + [event])
                db.execute("INSERT INTO turn_events(id,session,turn,payload) VALUES(?,?,?,?)",
                           (str(event.id), str(event.session), turn, event.model_dump_json()))

    def list_turns(self, project, session):
        self.catalog.require_session(project, session)
        with closing(self.connect()) as db:
            turns = db.execute("SELECT turn FROM turn_events WHERE session=? GROUP BY turn ORDER BY MIN(seq)", (session,)).fetchall()
            views = []
            for (turn,) in turns:
                view = project_turn(self._events(db, turn))
                if str(view.session) != session:
                    raise ValueError("foreign turn")
                views.append(view)
            return tuple(views)
