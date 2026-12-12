import asyncio
from uuid import uuid4

from orvexa.acp_adapter import run_mock
from orvexa.worker import WorkspaceWorker


def test_durable_mock_transport(tmp_path):
    worker = WorkspaceWorker(tmp_path / "catalog.sqlite")
    def call(op, *args):
        return worker.submit(op, *args).result(timeout=5)
    try:
        projects, _, session = call("seed")
        project = projects[0][0]
        authored = uuid4()
        exact = "  Hola — λ\n日本語  "
        call("author", project, session, str(authored), exact)
        view = asyncio.run(run_mock(worker, project, session, authored))
        assert view.state == "completed"
        assert view.text == "[mock] " + exact
        assert call("turn_view", project, session, view.turn) == view
    finally:
        worker.close()
    worker = WorkspaceWorker(tmp_path / "catalog.sqlite")
    try:
        assert call("turn_view", project, session, view.turn) == view
    finally:
        worker.close()
