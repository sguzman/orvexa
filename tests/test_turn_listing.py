from uuid import UUID, uuid4

from orvexa.worker import WorkspaceWorker
from orvexa.turns import TurnEvent


def test_scoped_turn_listing(tmp_path):
    worker = WorkspaceWorker(tmp_path / "catalog.sqlite")
    def call(op, *args):
        return worker.submit(op, *args).result(timeout=5)
    try:
        projects, _, session = call("seed")
        p = projects[0][0]
        other = call("create_session", p, "Other")
        expected = []
        for owner in (session, other, session):
            authored, turn = uuid4(), uuid4()
            call("author", p, owner, str(authored), "prompt")
            for kind in ("intent", "dispatch", "chunk", "completed"):
                view = call("append_turn", p, owner, TurnEvent(id=uuid4(), session=UUID(owner),
                            turn=turn, authored=authored, kind=kind,
                            text="exact" if kind == "chunk" else ""))
            if owner == session:
                expected.append(view)
        assert call("list_turns", p, session) == tuple(expected)
        assert len(call("list_turns", p, other)) == 1
    finally:
        worker.close()
