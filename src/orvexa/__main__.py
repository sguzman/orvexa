"""Disposable demonstration; no live provider or private state."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from orvexa.journal import Journal, mock_turn


def main() -> None:
    with TemporaryDirectory(prefix="orvexa-demo-") as tmp:
        path = Path(tmp) / "events.sqlite3"
        conversation = uuid4()
        journal = Journal(path)
        try:
            mock_turn(journal, conversation, "Hello, Orvexa.")
        finally:
            journal.close()
        journal = Journal(path)
        try:
            for event in journal.history(conversation):
                print(f"{event.kind}: {event.text}")
        finally:
            journal.close()


if __name__ == "__main__":
    main()
