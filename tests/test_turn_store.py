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
