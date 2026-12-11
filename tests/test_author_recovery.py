from uuid import uuid4

import pytest

from orvexa.catalog import Catalog
from orvexa.conversations import Conversations
from orvexa.worker import WorkspaceWorker


@pytest.mark.parametrize("boundary", ["staged", "appended", "finished"])
def test_local_author_recovery(tmp_path, boundary):
    path = tmp_path / "catalog.sqlite"
    c = Catalog(path)
    projects, _, session = c.seed()
    p = projects[0][0]
    text = "  Hola — λ\n日本語  "
    event = str(uuid4())
    c.save_draft(p, session, text)
    c.stage_author(p, session, event, text)
    if boundary in ("appended", "finished"):
        Conversations(c).author(p, session, event, text)
    if boundary == "finished":
        c.finish_author(p, session, event, text)
    w = WorkspaceWorker(path)
    try:
        _, sessions, _ = w.submit("seed").result(timeout=5)
        assert sessions[0][3] == ""
        messages = w.submit("history", p, session).result(timeout=5)
        assert len(messages) == 1
        assert messages[0].text == text
        assert str(messages[0].id) == event
        assert c.pending_authors() == []
        w.submit("seed").result(timeout=5)
        assert w.submit("history", p, session).result(timeout=5) == messages
    finally:
        w.close()


def test_submit_and_preserve_newer_draft(tmp_path):
    c = Catalog(tmp_path / "catalog.sqlite")
    projects, _, session = c.seed()
    p = projects[0][0]
    service = Conversations(c)
    c.save_draft(p, session, "first")
    assert service.submit_draft(p, session, str(uuid4()), "first")[0].text == "first"
    assert c.sessions(p)[0][2] == ""
    c.save_draft(p, session, "second")
    event = str(uuid4())
    c.stage_author(p, session, event, "second")
    with pytest.raises(ValueError, match="unresolved"):
        c.stage_author(p, session, str(uuid4()), "second")
    c.save_draft(p, session, "newer")
    service.recover_authors()
    assert c.sessions(p)[0][2] == "newer"
    assert [m.text for m in service.history(p, session)] == ["first", "second"]
