from uuid import uuid4

import pytest

from orvexa.worker import WorkspaceWorker


def test_scoped_authoring_and_restart(tmp_path):
    path = tmp_path / "catalog.sqlite"
    w = WorkspaceWorker(path)
    def call(operation, *args):
        return w.submit(operation, *args).result(timeout=5)
    exact = "  Hola — λ\n日本語  "
    identity = str(uuid4())
    try:
        projects, _, a = call("seed")
        p = projects[0][0]
        q = call("create_project", "Other")
        b = call("create_session", q, "Other session")
        messages = call("author", p, a, identity, exact)
        assert len(messages) == 1
        assert messages[0].text == exact
        assert str(messages[0].id) == identity
        assert call("author", p, a, identity, exact) == messages
        with pytest.raises(ValueError, match="identity conflict"):
            call("author", p, a, identity, "changed")
        with pytest.raises(ValueError, match="wrong project"):
            call("history", q, a)
        with pytest.raises(ValueError, match="wrong project"):
            call("author", p, b, str(uuid4()), "foreign")
        with pytest.raises(ValueError, match="invalid authored"):
            call("author", p, a, str(uuid4()), " ")
        assert call("history", q, b) == ()
        assert call("history", p, a) == messages
    finally:
        w.close()
    w = WorkspaceWorker(path)
    try:
        assert call("history", p, a) == messages
        assert call("history", q, b) == ()
    finally:
        w.close()
