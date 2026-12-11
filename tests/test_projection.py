from uuid import uuid4

import pytest

from orvexa.journal import Event, Journal
from orvexa.projection import project


def test_rebuild_projection(tmp_path):
    path = tmp_path / "journal.sqlite"
    a, b = uuid4(), uuid4()
    exact = "  Hola — λ\n日本語  "
    events = [
        Event(conversation=a, kind="authored", text=exact),
        Event(conversation=a, kind="mock_response", text="local answer"),
        Event(conversation=a, kind="authored", text=""),
    ]
    j = Journal(path)
    try:
        j.append_many([events[0], Event(conversation=b, kind="authored", text="foreign"), *events[1:]])
        before = project(a, j.history(a))
        assert [m.text for m in before] == [exact, "local answer", ""]
        assert [m.role for m in before] == ["user", "assistant", "user"]
        assert [m.local_mock for m in before] == [False, True, False]
        assert [m.id for m in before] == [e.id for e in events]
    finally:
        j.close()
    j = Journal(path)
    try:
        assert project(a, j.history(a)) == before
        assert project(uuid4(), []) == ()
    finally:
        j.close()


def test_reject_foreign_or_duplicate_events():
    a = uuid4()
    e = Event(conversation=a, kind="authored", text="x")
    with pytest.raises(ValueError, match="foreign"):
        project(uuid4(), [e])
    with pytest.raises(ValueError, match="duplicate"):
        project(a, [e, e])
