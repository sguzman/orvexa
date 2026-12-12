"""Direct callback trust-boundary regression for the fixed mock adapter."""
import asyncio

import pytest
from acp.schema import AgentMessageChunk, TextContentBlock
from orvexa.acp_adapter import MockClient


def test_mock_client_rejects_foreign_and_oversized_updates():
    async def exercise():
        seen = []
        async def observe(kind, text):
            seen.append((kind, text))
        client = MockClient(observe)
        client.session_id = "ours"
        client.active = True
        def update(text):
            return AgentMessageChunk(content=TextContentBlock(text=text))
        await client.session_update("ours", update("exact"))
        await client.session_update("foreign", update("private"))
        await client.session_update("ours", update("after invalid"))
        assert client.invalid
        assert seen == [("chunk", "exact")]
        client = MockClient(observe)
        client.session_id = "ours"
        client.active = True
        await client.session_update("ours", update("λ" * (512 * 1024 + 1)))
        assert client.invalid
        assert seen == [("chunk", "exact")]
        for name in ("read_text_file", "write_text_file", "create_terminal", "terminal_output",
                     "release_terminal", "wait_for_terminal_exit", "kill_terminal"):
            with pytest.raises(PermissionError):
                await getattr(client, name)()
    asyncio.run(exercise())
