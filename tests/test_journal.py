from uuid import uuid4

import pytest
from pydantic import ValidationError

from orvexa.journal import Event, Journal, mock_turn


def test_restart_and_isolation(tmp_path):
    path = tmp_path / "events.sqlite"
    a, b = uuid4(), uuid4()
    text = "  Hola — λ\n日本語  "
    j = Journal(path)
    try:
        mock_turn(j, a, text)
        mock_turn(j, b, "private to B")
    finally:
        j.close()
    j = Journal(path)
    try:
        assert [e.text for e in j.history(a)] == [text, f"[local mock] {text}"]
        assert [e.kind for e in j.history(a)] == ["authored", "mock_response"]
        assert len(j.history(b)) == 2
        assert j.history(uuid4()) == []
    finally:
        j.close()


def test_duplicate_and_conflict(tmp_path):
    j = Journal(tmp_path / "events.sqlite")
    e = Event(conversation=uuid4(), kind="authored", text="exact")
    try:
        j.append(e)
        j.append(e)
        with pytest.raises(ValueError, match="identity conflict"):
            j.append(e.model_copy(update={"text": "different"}))
        assert j.history(e.conversation) == [e]
    finally:
        j.close()


def test_invalid_kind():
    with pytest.raises(ValidationError):
        Event(conversation=uuid4(), kind="remote_success", text="x")
