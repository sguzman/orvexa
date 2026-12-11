"""Real abrupt process termination at committed local-author boundaries."""
import subprocess
import sys
from uuid import uuid4

import pytest

from orvexa.catalog import Catalog
from orvexa.conversations import Conversations

CHILD = """
import os, signal, sys
from pathlib import Path
from orvexa.catalog import Catalog
from orvexa.conversations import Conversations
path, project, session, event, text, boundary = sys.argv[1:]
c = Catalog(Path(path))
c.stage_author(project, session, event, text)
if boundary == 'appended':
    Conversations(c).author(project, session, event, text)
os.kill(os.getpid(), signal.SIGKILL)
"""

@pytest.mark.parametrize("boundary", ["staged", "appended"])
def test_process_kill_recovery(tmp_path, boundary):
    path = tmp_path / "catalog.sqlite"
    c = Catalog(path)
    projects, _, session = c.seed()
    p = projects[0][0]
    event = str(uuid4())
    text = "  λ\n日本語  "
    c.save_draft(p, session, text)
    child = subprocess.run([sys.executable, "-c", CHILD, str(path), p, session, event, text, boundary], timeout=15)
    assert child.returncode == -9
    service = Conversations(Catalog(path))
    service.recover_authors()
    service.recover_authors()
    messages = service.history(p, session)
    assert len(messages) == 1
    assert str(messages[0].id) == event
    assert messages[0].text == text
    assert c.sessions(p)[0][2] == ""
    assert c.pending_authors() == []
