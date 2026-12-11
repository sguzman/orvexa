"""Versioned local turn observations; independent of transport and rendering."""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictStr


class TurnEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version: Literal[1] = 1
    id: UUID
    session: UUID
    turn: UUID
    authored: UUID
    kind: Literal["intent", "dispatch", "chunk", "completed", "cancelled", "unknown", "failed"]
    text: StrictStr = ""


class TurnView(BaseModel):
    model_config = ConfigDict(frozen=True)
    turn: UUID
    session: UUID
    authored: UUID
    state: Literal["intent", "dispatch", "chunk", "completed", "cancelled", "unknown", "failed"]
    text: str


def project_turn(events: list[TurnEvent]) -> TurnView:
    if not events or events[0].kind != "intent":
        raise ValueError("turn requires initial intent")
    first = events[0]
    state = "intent"
    chunks = []
    seen = set()
    allowed = {
        "intent": {"dispatch", "failed", "cancelled"},
        "dispatch": {"chunk", "completed", "cancelled", "unknown"},
        "chunk": {"chunk", "completed", "cancelled", "unknown"},
    }
    for index, event in enumerate(events):
        if (event.session, event.turn, event.authored) != (first.session, first.turn, first.authored):
            raise ValueError("foreign turn identity")
        if event.id in seen:
            raise ValueError("duplicate event identity")
        seen.add(event.id)
        if event.kind != "chunk" and event.text:
            raise ValueError("unexpected observation text")
        if index == 0:
            continue
        if event.kind not in allowed.get(state, set()):
            raise ValueError("invalid turn transition")
        state = event.kind
        if state == "chunk":
            chunks.append(event.text)
    return TurnView(turn=first.turn, session=first.session, authored=first.authored,
                    state=state, text="".join(chunks))
