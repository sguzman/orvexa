"""Read-only predecessor previews. No destination writes or dispatch."""
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr
from typing import Literal


class SourceMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    role: Literal["user", "assistant", "mcp_tool", "agent_activity"]
    event_sequence: StrictInt
    text: StrictStr


class ChatariumExport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema: Literal["chatarium-native-visible-transcript"]
    version: Literal[1]
    conversation_id: StrictStr
    title: StrictStr
    coverage: Literal["visible_user_assistant_and_verified_mcp_and_siwc_activity"]
    remote_delivery_not_proven: Literal[True]
    assistant_stream_may_be_partial: Literal[True]
    message_count: StrictInt
    messages: tuple[SourceMessage, ...]


def preview_chatarium(raw: bytes):
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("preview exceeds size limit")
    source = ChatariumExport.model_validate_json(raw)
    sequences = [m.event_sequence for m in source.messages]
    if source.message_count != len(sequences) or any(n < 1 for n in sequences) or len(set(sequences)) != len(sequences):
        raise ValueError("invalid source message count or identity")
    return {
        "format": "chatarium-native-visible-transcript",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "conversation_id": source.conversation_id,
        "title": source.title,
        "messages": [m.model_dump() for m in source.messages],
        "delivery": "unknown",
        "assistant_completion": "unknown",
    }


def preview_syntrava(path: Path):
    """Read schema v1 metadata only, in a consistent read-only transaction."""
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if db.execute("PRAGMA user_version").fetchone()[0] != 1:
            raise ValueError("unsupported Syntrava schema")
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("invalid source ownership")
        projects = db.execute("SELECT id,name FROM project ORDER BY id").fetchall()
        sessions = db.execute("SELECT id,project_id,title,draft FROM session ORDER BY id").fetchall()
        selection = db.execute("SELECT project_id,session_id FROM selection WHERE singleton=1").fetchall()
        if len(selection) != 1:
            raise ValueError("invalid source selection")
        owners = {p[0] for p in projects}
        if any(row[1] not in owners for row in sessions):
            raise ValueError("invalid source ownership")
        p, s = selection[0]
        if (p is not None and p not in owners) or (s is not None and not any(row[0] == s and row[1] == p for row in sessions)):
            raise ValueError("invalid source selection")
        return {
            "format": "syntrava-workspace-v1",
            "projects": projects,
            "sessions": sessions,
            "selection": selection[0],
            "transcript_available": False,
        }
