from uuid import uuid4, UUID

import pytest

from orvexa.catalog import Catalog
from orvexa.conversations import Conversations
from orvexa.turn_store import TurnStore
from orvexa.turns import TurnEvent


def test_durable_turns(tmp_path):
    c = Catalog(tmp_path / "catalog.sqlite")
    projects, _, session = c.seed()
    p = projects[0][0]
    foreign = c.create_session(p, "Other")
    authored = uuid4()
    service = Conversations(c)
    service.author(p, session, str(authored), "exact prompt")
    ids = dict(session=UUID(session), turn=uuid4(), authored=authored)
    def event(kind, text=""):
        return TurnEvent(id=uuid4(), kind=kind, text=text, **ids)
    store = TurnStore(c)
    intent = event("intent")
    with pytest.raises(ValueError, match="authored"):
        store.append_turn(p, session, intent.model_copy(update={"authored": uuid4()}))
    assert store.append_turn(p, session, intent).state == "intent"
    store.append_turn(p, session, event("dispatch"))
    chunk = event("chunk", "  λ\n日本語  ")
    store.append_turn(p, session, chunk)
    assert store.append_turn(p, session, chunk).text == chunk.text
    with pytest.raises(ValueError, match="identity conflict"):
        store.append_turn(p, session, chunk.model_copy(update={"text": "changed"}))
    with pytest.raises(ValueError, match="foreign"):
        store.turn_view(p, foreign, ids["turn"])
    reopened = TurnStore(Catalog(c.path))
    reopened.recover_turns()
    reopened.recover_turns()
    view = reopened.turn_view(p, session, ids["turn"])
    assert view.state == "unknown"
    assert view.text == chunk.text
    with pytest.raises(ValueError, match="transition"):
        reopened.append_turn(p, session, event("dispatch"))
    assert service.history(p, session)[0].text == "exact prompt"


def test_intent_only_recovery(tmp_path):
    c = Catalog(tmp_path / "catalog.sqlite")
    projects, _, session = c.seed()
    p = projects[0][0]
    authored = uuid4()
    Conversations(c).author(p, session, str(authored), "prompt")
    event = TurnEvent(id=uuid4(), session=UUID(session), turn=uuid4(), authored=authored, kind="intent")
    store = TurnStore(c)
    store.append_turn(p, session, event)
    store.recover_turns()
    assert store.turn_view(p, session, event.turn).state == "failed"


def test_single_active_turn_and_no_implicit_retry(tmp_path):
    c = Catalog(tmp_path / "catalog.sqlite")
    projects, _, session = c.seed()
    p = projects[0][0]
    other = c.create_session(p, "Other")
    service = Conversations(c)
    store = TurnStore(c)

    def intent(owner):
        authored = uuid4()
        service.author(p, owner, str(authored), "prompt")
        return TurnEvent(id=uuid4(), session=UUID(owner), turn=uuid4(),
                         authored=authored, kind="intent")

    first, second, independent = intent(session), intent(session), intent(other)
    store.append_turn(p, session, first)
    with pytest.raises(ValueError, match="active turn"):
        store.append_turn(p, session, second)
    store.append_turn(p, other, independent)
    store.append_turn(p, session, first.model_copy(update={"id": uuid4(), "kind": "dispatch"}))
    store.recover_turns()
    retry = first.model_copy(update={"id": uuid4(), "turn": uuid4()})
    with pytest.raises(ValueError, match="already has a turn"):
        store.append_turn(p, session, retry)
    assert store.append_turn(p, session, second).state == "intent"
    assert store.turn_view(p, session, first.turn).state == "unknown"
    assert store.turn_view(p, other, independent.turn).state == "failed"


def test_turn_recovery_after_real_process_kill(tmp_path):
    import subprocess
    import sys

    c = Catalog(tmp_path / "catalog.sqlite")
    projects, _, session = c.seed()
    p = projects[0][0]
    authored = uuid4()
    Conversations(c).author(p, session, str(authored), "exact prompt")
    turn = uuid4()
    child = """
import os, signal, sys
from pathlib import Path
from uuid import UUID, uuid4
from orvexa.catalog import Catalog
from orvexa.turn_store import TurnStore
from orvexa.turns import TurnEvent
path, project, session, turn, authored = sys.argv[1:]
store = TurnStore(Catalog(Path(path)))
for kind, body in [('intent', ''), ('dispatch', ''), ('chunk', '  λ\\n日本語  ')]:
    store.append_turn(project, session, TurnEvent(id=uuid4(), session=UUID(session),
        turn=UUID(turn), authored=UUID(authored), kind=kind, text=body))
os.kill(os.getpid(), signal.SIGKILL)
"""
    result = subprocess.run([sys.executable, "-c", child, str(c.path), p, session,
                             str(turn), str(authored)], timeout=15)
    assert result.returncode == -9
    from orvexa.worker import WorkspaceWorker
    worker = WorkspaceWorker(c.path)
    try:
        view = worker.submit("turn_view", p, session, turn).result(timeout=5)
        assert view.state == "unknown"
        assert view.text == "  λ\n日本語  "
    finally:
        worker.close()
