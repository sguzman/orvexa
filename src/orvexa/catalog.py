"""Versioned local workspace catalog; conversation history stays in the journal."""
import sqlite3
from pathlib import Path
from uuid import uuid4
from contextlib import closing


class Catalog:
    def __init__(self, path: Path):
        self.path = path
        with closing(self.connect()) as db, db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                db.executescript("""
                BEGIN;
                CREATE TABLE projects(id TEXT PRIMARY KEY, name TEXT NOT NULL);
                CREATE TABLE sessions(id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id), name TEXT NOT NULL, draft TEXT NOT NULL DEFAULT '');
                CREATE TABLE selection(slot INTEGER PRIMARY KEY CHECK(slot=1), session TEXT REFERENCES sessions(id));
                INSERT INTO selection VALUES(1,NULL);
                PRAGMA user_version=1;
                COMMIT;
                """)
            elif version not in (1, 2):
                raise ValueError("unsupported catalog version")
            if version in (0, 1):
                db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS pending_authors(
                    session TEXT PRIMARY KEY REFERENCES sessions(id),
                    event_id TEXT UNIQUE NOT NULL,
                    text TEXT NOT NULL
                );
                PRAGMA user_version=2;
                COMMIT;
                """)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @staticmethod
    def name(value):
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise ValueError("invalid name")
        return value

    def create_project(self, name):
        key = str(uuid4())
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO projects VALUES(?,?)", (key, self.name(name)))
        return key

    def create_session(self, project, name):
        key = str(uuid4())
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO sessions(id,project,name) VALUES(?,?,?)", (key, project, self.name(name)))
            db.execute("UPDATE selection SET session=? WHERE slot=1", (key,))
        return key

    def projects(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT id,name FROM projects ORDER BY rowid").fetchall()

    def sessions(self, project):
        with closing(self.connect()) as db:
            return db.execute("SELECT id,name,draft FROM sessions WHERE project=? ORDER BY rowid", (project,)).fetchall()

    def select(self, session):
        with closing(self.connect()) as db, db:
            db.execute("UPDATE selection SET session=? WHERE slot=1", (session,))

    def selected(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT session FROM selection WHERE slot=1").fetchone()[0]

    def save_draft(self, project, session, text):
        if not isinstance(text, str) or "\x00" in text:
            raise ValueError("invalid draft")
        with closing(self.connect()) as db, db:
            result = db.execute("UPDATE sessions SET draft=? WHERE id=? AND project=?", (text, session, project))
            if result.rowcount != 1:
                raise ValueError("unknown session or wrong project")

    def rename_project(self, project, name):
        with closing(self.connect()) as db, db:
            if db.execute("UPDATE projects SET name=? WHERE id=?", (self.name(name), project)).rowcount != 1:
                raise ValueError("unknown project")

    def rename_session(self, project, session, name):
        with closing(self.connect()) as db, db:
            if db.execute("UPDATE sessions SET name=? WHERE id=? AND project=?", (self.name(name), session, project)).rowcount != 1:
                raise ValueError("unknown session or wrong project")

    def snapshot(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            projects = db.execute("SELECT id,name FROM projects ORDER BY rowid").fetchall()
            sessions = db.execute("SELECT id,project,name,draft FROM sessions ORDER BY rowid").fetchall()
            selected = db.execute("SELECT session FROM selection WHERE slot=1").fetchone()[0]
            return projects, sessions, selected

    def seed(self):
        """Create one empty workspace atomically, only when no projects exist."""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM projects LIMIT 1").fetchone() is None:
                project, session = str(uuid4()), str(uuid4())
                db.execute("INSERT INTO projects VALUES(?,?)", (project, "My project"))
                db.execute("INSERT INTO sessions(id,project,name) VALUES(?,?,?)", (session, project, "Conversation"))
                db.execute("UPDATE selection SET session=? WHERE slot=1", (session,))
        return self.snapshot()

    def require_session(self, project, session):
        with closing(self.connect()) as db:
            if db.execute("SELECT 1 FROM sessions WHERE project=? AND id=?", (project, session)).fetchone() is None:
                raise ValueError("unknown session or wrong project")

    def stage_author(self, project, session, event_id, text):
        """Persist intent and exact draft before touching the separate journal."""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT draft FROM sessions WHERE id=? AND project=?", (session, project)).fetchone()
            if row is None:
                raise ValueError("unknown session or wrong project")
            pending = db.execute("SELECT event_id,text FROM pending_authors WHERE session=?", (session,)).fetchone()
            if pending is not None:
                if pending != (event_id, text):
                    raise ValueError("unresolved local author intent")
                return
            if row[0] != text:
                raise ValueError("draft changed before submission")
            db.execute("INSERT INTO pending_authors VALUES(?,?,?)", (session, event_id, text))

    def pending_authors(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT s.project,p.session,p.event_id,p.text FROM pending_authors p JOIN sessions s ON s.id=p.session ORDER BY p.rowid").fetchall()

    def finish_author(self, project, session, event_id, text):
        """Clear only the submitted draft, in the same transaction as intent removal."""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT p.event_id,p.text FROM pending_authors p JOIN sessions s ON s.id=p.session WHERE p.session=? AND s.project=?", (session, project)).fetchone()
            if row != (event_id, text):
                raise ValueError("local author intent mismatch")
            db.execute("UPDATE sessions SET draft='' WHERE id=? AND project=? AND draft=?", (session, project, text))
            db.execute("DELETE FROM pending_authors WHERE session=?", (session,))
