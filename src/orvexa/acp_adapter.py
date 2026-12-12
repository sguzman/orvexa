"""Bounded local ACP mock adapter. No external executable or provider configuration."""
import asyncio
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from acp import PROTOCOL_VERSION, Client, spawn_agent_process
from acp.schema import AgentMessageChunk, DeniedOutcome, RequestPermissionResponse, TextContentBlock

from orvexa.turns import TurnEvent


class MockClient(Client):
    def __init__(self, observe):
        self.observe = observe
        self.session_id = None
        self.active = False
        self.invalid = False
        self.size = 0
        self.lock = asyncio.Lock()

    async def request_permission(self, session_id, tool_call, options, **kwargs):
        return RequestPermissionResponse(outcome=DeniedOutcome())

    async def read_text_file(self, *args, **kwargs):
        raise PermissionError("file access denied")

    async def write_text_file(self, *args, **kwargs):
        raise PermissionError("file access denied")

    async def create_terminal(self, *args, **kwargs):
        raise PermissionError("terminal access denied")

    async def terminal_output(self, *args, **kwargs):
        raise PermissionError("terminal access denied")

    async def release_terminal(self, *args, **kwargs):
        raise PermissionError("terminal access denied")

    async def wait_for_terminal_exit(self, *args, **kwargs):
        raise PermissionError("terminal access denied")

    async def kill_terminal(self, *args, **kwargs):
        raise PermissionError("terminal access denied")

    async def session_update(self, session_id, update, **kwargs):
        async with self.lock:
            await self._update(session_id, update)

    async def _update(self, session_id, update):
        if not self.active or session_id != self.session_id:
            self.invalid = True
            return
        if not isinstance(update, AgentMessageChunk) or not isinstance(update.content, TextContentBlock):
            self.invalid = True
            return
        if self.invalid:
            return
        self.size += len(update.content.text.encode("utf-8"))
        if self.size > 1024 * 1024:
            self.invalid = True
            return
        try:
            await self.observe("chunk", update.content.text)
        except Exception:
            self.invalid = True
            raise


async def run_mock(worker, project, session, authored, *, timeout=15):
    """Execute only the built-in fixture; commit each observation before returning."""
    async def call(operation, *args):
        return await asyncio.wrap_future(worker.submit(operation, *args))

    messages = await call("history", project, session)
    authored = UUID(str(authored))
    message = next((m for m in messages if m.id == authored and m.role == "user"), None)
    if message is None:
        raise ValueError("authored message missing or foreign")
    if len(message.text.encode("utf-8")) > 256 * 1024:
        raise ValueError("mock prompt exceeds size limit")
    turn = uuid4()

    async def observe(kind, text=""):
        event = TurnEvent(id=uuid4(), session=UUID(session), turn=turn,
                          authored=authored, kind=kind, text=text)
        return await call("append_turn", project, session, event)

    # Shield journal writes from task cancellation and drain before classifying.
    pending = []
    original_observe = observe

    async def observe(kind, text=""):
        task = asyncio.create_task(original_observe(kind, text))
        pending.append(task)
        try:
            return await asyncio.shield(task)
        finally:
            if task.done() and not task.cancelled() and task.exception() is None:
                pending.remove(task)

    client = MockClient(observe)
    # Only package source and interpreter paths; no provider credentials inherited.
    env = {"PATH": os.defpath, "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
           "PYTHONIOENCODING": "utf-8"}
    async def settle():
        for task in tuple(pending):
            await asyncio.shield(task)
        view = await call("turn_view", project, session, turn)
        return view

    async def classify_interrupted(cancelled=False):
        view = await settle()
        if view.state in ("dispatch", "chunk"):
            return await observe("unknown")
        if view.state == "intent":
            return await observe("cancelled" if cancelled else "failed")
        return view

    async def finish_interrupted(cancelled=False):
        # Repeated cancellation must not interrupt durable finalization.
        task = asyncio.create_task(classify_interrupted(cancelled))
        interrupted = False
        while True:
            try:
                result = await asyncio.shield(task)
                break
            except asyncio.CancelledError:
                if task.cancelled():
                    raise
                interrupted = True
        if interrupted:
            raise asyncio.CancelledError
        return result

    # Reject a reused authored message before entering transport error handling.
    try:
        await observe("intent")
    except asyncio.CancelledError:
        await finish_interrupted(cancelled=True)
        raise
    process = None
    try:
        with TemporaryDirectory(prefix="orvexa-acp-") as cwd:
            env["HOME"] = cwd
            async with asyncio.timeout(timeout):
                async with spawn_agent_process(client, sys.executable, "-m", "orvexa.acp_mock",
                                               env=env) as (conn, process):
                    init = await conn.initialize(protocol_version=PROTOCOL_VERSION)
                    if init.protocol_version != PROTOCOL_VERSION:
                        raise ValueError("protocol mismatch")
                    remote = await conn.new_session(cwd=cwd, mcp_servers=[])
                    client.session_id = remote.session_id
                    await observe("dispatch")
                    client.active = True
                    response = await conn.prompt(session_id=remote.session_id,
                                                 prompt=[TextContentBlock(text=message.text)])
                    async with client.lock:
                        client.active = False
                        if client.invalid or response.stop_reason != "end_turn":
                            raise ValueError("unexpected mock observation")
        return await observe("completed")
    except asyncio.CancelledError:
        client.active = False
        await finish_interrupted(cancelled=True)
        raise
    except Exception:
        client.active = False
        return await finish_interrupted()
    finally:
        # The SDK owns normal cleanup; enforce child reaping on exceptional paths.
        if process is not None and process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            reap = asyncio.create_task(process.wait())
            while True:
                try:
                    await asyncio.shield(reap)
                    break
                except asyncio.CancelledError:
                    if reap.cancelled():
                        raise
