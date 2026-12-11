from uuid import uuid4
import sqlite3

import pytest

from orvexa.journal import Event, Journal


def test_atomic_batch_conflict(tmp_path):
    path = tmp_path / "journal.sqlite"
    a = uuid4()
    original = Event(conversation=a, kind="authored", text="original")
    extra = Event(conversation=a, kind="mock_response", text="  λ\n  ")
    j = Journal(path)
    try:
        j.append(original)
        with pytest.raises(ValueError, match="identity conflict"):
            j.append_many([extra, original.model_copy(update={"text": "conflict"})])
        assert j.history(a) == [original]
        j.append_many([original, extra, extra])
        assert j.history(a) == [original, extra]
    finally:
        j.close()
    j = Journal(path)
    try:
        assert j.history(a) == [original, extra]
    finally:
        j.close()


def test_legacy_schema_and_identity_corruption(tmp_path):
    path = tmp_path / "journal.sqlite"
    e = Event(conversation=uuid4(), kind="authored", text="legacy")
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, owner TEXT NOT NULL, payload TEXT NOT NULL)")
        db.execute("INSERT INTO events(id,owner,payload) VALUES(?,?,?)", (str(e.id), str(e.conversation), e.model_dump_json()))
    j = Journal(path)
    try:
        assert j.history(e.conversation) == [e]
        with sqlite3.connect(path) as db:
            db.execute("UPDATE events SET id=?", (str(uuid4()),))
        with pytest.raises(ValueError, match="ownership mismatch"):
            j.history(e.conversation)
    finally:
        j.close()
