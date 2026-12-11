"""Disposable demonstration; no live provider or private state."""
import argparse
import json
from pathlib import Path
from orvexa.import_preview import preview_chatarium, preview_syntrava
from tempfile import TemporaryDirectory
from uuid import uuid4

from orvexa.journal import Journal, mock_turn


def main() -> None:
    parser = argparse.ArgumentParser(description="Orvexa local workstation")
    parser.add_argument("--preview", choices=["chatarium", "syntrava"])
    parser.add_argument("source", nargs="?", type=Path)
    args = parser.parse_args()
    if args.preview:
        if args.source is None:
            parser.error("--preview requires a source path")
        try:
            if args.preview == "chatarium":
                with args.source.open("rb") as stream:
                    result = preview_chatarium(stream.read(32 * 1024 * 1024 + 1))
                summary = {k: result[k] for k in ("format", "sha256", "delivery", "assistant_completion")}
                summary["message_count"] = len(result["messages"])
            else:
                result = preview_syntrava(args.source)
                summary = {"format": result["format"], "project_count": len(result["projects"]),
                           "session_count": len(result["sessions"]), "transcript_available": False}
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        except Exception as exc:
            parser.exit(1, "Preview failed: " + type(exc).__name__ + "\n")
        return
    if args.source is not None:
        parser.error("source requires --preview")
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
