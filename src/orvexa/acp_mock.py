"""Deterministic ACP v1 fixture; never connects to a provider."""
import asyncio
from uuid import uuid4

from acp import PROTOCOL_VERSION, Agent, InitializeResponse, NewSessionResponse, PromptResponse, run_agent
from acp.schema import AgentMessageChunk, TextContentBlock


class EchoAgent(Agent):
    def on_connect(self, conn):
        self.conn = conn

    async def initialize(self, protocol_version, **kwargs):
        return InitializeResponse(protocol_version=PROTOCOL_VERSION)

    async def new_session(self, cwd, **kwargs):
        return NewSessionResponse(session_id=uuid4().hex)

    async def prompt(self, session_id, prompt, **kwargs):
        for block in prompt:
            if isinstance(block, TextContentBlock):
                for part in ("[mock] ", block.text):
                    await self.conn.session_update(
                        session_id=session_id,
                        update=AgentMessageChunk(content=TextContentBlock(text=part)),
                    )
        return PromptResponse(stop_reason="end_turn")


if __name__ == "__main__":
    asyncio.run(run_agent(EchoAgent()))
