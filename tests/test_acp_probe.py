"""SDK capability spike using a real local stdio subprocess."""
import asyncio
import sys
import os
import subprocess
from pathlib import Path
from importlib.metadata import version

from acp import PROTOCOL_VERSION, Client, spawn_agent_process
from acp.schema import AgentMessageChunk, DeniedOutcome, RequestPermissionResponse, TextContentBlock


class ProbeClient(Client):
    def __init__(self):
        self.chunks = []

    async def request_permission(self, session_id, tool_call, options, **kwargs):
        return RequestPermissionResponse(outcome=DeniedOutcome())

    async def session_update(self, session_id, update, **kwargs):
        if isinstance(update, AgentMessageChunk) and isinstance(update.content, TextContentBlock):
            self.chunks.append((session_id, update.content.text))


def test_sdk_stdio_probe(tmp_path):
    assert version("agent-client-protocol") == "1.1.0"

    # Run the fixture with the same interpreter and explicit source path.
    # Capture startup errors independently of the SDK transport.
    env = dict(os.environ)
    source = str(Path(__file__).resolve().parents[1] / "src")
    env["PYTHONPATH"] = source + os.pathsep + env.get("PYTHONPATH", "")
    startup = subprocess.run([sys.executable, "-m", "orvexa.acp_mock"], input="",
                             capture_output=True, text=True, env=env, timeout=10)
    assert startup.returncode == 0, startup.stderr

    async def probe():
        client = ProbeClient()
        async with spawn_agent_process(client, sys.executable, "-m", "orvexa.acp_mock", env=env) as (conn, process):
            init = await conn.initialize(protocol_version=PROTOCOL_VERSION)
            assert init.protocol_version == PROTOCOL_VERSION
            session = await conn.new_session(cwd=str(tmp_path), mcp_servers=[])
            exact = "  Hola — λ\n日本語  "
            response = await conn.prompt(session_id=session.session_id, prompt=[TextContentBlock(text=exact)])
            assert response.stop_reason == "end_turn"
            assert client.chunks == [(session.session_id, "[mock] "), (session.session_id, exact)]

    asyncio.run(asyncio.wait_for(probe(), timeout=15))
