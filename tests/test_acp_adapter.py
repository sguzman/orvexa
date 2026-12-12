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


def test_cancel_during_durable_dispatch(tmp_path):
    """Cancellation during commit acknowledgement must use durable state, not a flag."""
    import threading
    import pytest

    worker = WorkspaceWorker(tmp_path / "catalog.sqlite")
    original = worker.submit
    entered = threading.Event()
    release = threading.Event()
    turn_ids = []

    def submit(op, *args):
        future = original(op, *args)
        if op == "append_turn" and args[-1].kind == "dispatch":
            from concurrent.futures import Future
            delayed = Future()
            turn_ids.append(args[-1].turn)
            def committed(f):
                try:
                    value = f.result()
                    entered.set()
                    if not release.wait(5):
                        raise TimeoutError("test release missing")
                    delayed.set_result(value)
                except Exception as exc:
                    delayed.set_exception(exc)
            # Independent thread avoids blocking the asyncio caller if already done.
            future.add_done_callback(lambda f: threading.Thread(target=committed, args=(f,), daemon=True).start())
            return delayed
        return future

    try:
        projects, _, session = original("seed").result(timeout=5)
        project = projects[0][0]
        authored = uuid4()
        original("author", project, session, str(authored), "prompt").result(timeout=5)
        worker.submit = submit

        async def exercise():
            task = asyncio.create_task(run_mock(worker, project, session, authored))
            assert await asyncio.to_thread(entered.wait, 10)
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            await asyncio.sleep(0)
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, 10)

        asyncio.run(exercise())
        view = original("turn_view", project, session, turn_ids[0]).result(timeout=5)
        assert view.state == "unknown"
        assert view.text == ""
    finally:
        release.set()
        worker.close()
