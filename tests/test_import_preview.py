import json
import sqlite3

import pytest

from orvexa.import_preview import preview_chatarium, preview_syntrava


def test_chatarium_preview():
    exact = "  Hola — λ\n日本語  "
    data = dict(schema="chatarium-native-visible-transcript", version=1,
                conversation_id="source-1", title="Example",
                coverage="visible_user_assistant_and_verified_mcp_and_siwc_activity",
                remote_delivery_not_proven=True, assistant_stream_may_be_partial=True,
                message_count=2, messages=[
                    dict(role="user", event_sequence=1, text=exact),
                    dict(role="assistant", event_sequence=4, text="partial")])
    raw = json.dumps(data).encode()
    p = preview_chatarium(raw)
    assert p["messages"][0]["text"] == exact
    assert p["messages"][1]["event_sequence"] == 4
    assert p["delivery"] == p["assistant_completion"] == "unknown"
    assert p == preview_chatarium(raw)
    data["message_count"] = 3
    with pytest.raises(ValueError):
        preview_chatarium(json.dumps(data).encode())


def test_syntrava_read_only(tmp_path):
    path = tmp_path / "source.sqlite"
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE project(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
    CREATE TABLE session(id INTEGER PRIMARY KEY, project_id INTEGER REFERENCES project(id), title TEXT NOT NULL, draft TEXT NOT NULL);
    CREATE TABLE selection(singleton INTEGER PRIMARY KEY, project_id INTEGER, session_id INTEGER);
    INSERT INTO project VALUES(1,'Research');
    INSERT INTO session VALUES(7,1,'Example','  λ  ');
    INSERT INTO selection VALUES(1,1,7);
    PRAGMA user_version=1;
    """)
    db.close()
    before = path.read_bytes()
    p = preview_syntrava(path)
    assert p["sessions"] == [(7,1,"Example","  λ  ")]
    assert p["selection"] == (1,7)
    assert p["transcript_available"] is False
    assert path.read_bytes() == before
    with pytest.raises(FileNotFoundError):
        preview_syntrava(tmp_path / "absent.sqlite")
