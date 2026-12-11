"""Pure deterministic projection of versioned journal events."""
from dataclasses import dataclass
from uuid import UUID

from orvexa.journal import Event


@dataclass(frozen=True)
class Message:
    id: UUID
    role: str
    text: str
    local_mock: bool = False


def project(conversation: UUID, events: list[Event]) -> tuple[Message, ...]:
    messages = []
    seen = set()
    for event in events:
        if event.conversation != conversation:
            raise ValueError("foreign conversation event")
        if event.id in seen:
            raise ValueError("duplicate projected identity")
        seen.add(event.id)
        if event.kind == "authored":
            messages.append(Message(event.id, "user", event.text))
        elif event.kind == "mock_response":
            messages.append(Message(event.id, "assistant", event.text, True))
        else:
            raise ValueError("unsupported event kind")
    return tuple(messages)
