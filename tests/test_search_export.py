from uuid import uuid4

import pytest

from orvexa.journal import Event
from orvexa.worker import WorkspaceWorker


def test_scoped_unicode_search_and_lossless_export(tmp_path):
    w = WorkspaceWorker(tmp_path / "catalog.sqlite")
    def call(op, *args):
        return w.submit(op, *args).result(timeout=5)
    try:
        projects, _, a = call("seed")
        p = projects[0][0]
        q = call("create_project", "Other")
        b = call("create_session", q, "Other")
        exact = "  Straße — λ\n日本語  "
        identity = str(uuid4())
        call("author", p, a, identity, exact)
        call("author", p, a, str(uuid4()), "unrelated")
        call("author", q, b, str(uuid4()), "STRASSE private")
        assert [m.text for m in call("search", p, a, "STRASSE")] == [exact]
        assert [m.text for m in call("search", p, a, "日本語")] == [exact]
        assert call("search", p, a, "%") == ()
        with pytest.raises(ValueError):
            call("search", p, a, " ")
        with pytest.raises(ValueError, match="wrong project"):
            call("search", q, a, "STRASSE")
        with pytest.raises(ValueError, match="wrong project"):
            call("export_history", q, a)
        exported = call("export_history", p, a)
        events = [Event.model_validate_json(line) for line in exported.splitlines()]
        assert [e.text for e in events] == [exact, "unrelated"]
        assert str(events[0].id) == identity
        assert all(str(e.conversation) == a and e.version == 1 for e in events)
        assert "private" not in exported
    finally:
        w.close()
